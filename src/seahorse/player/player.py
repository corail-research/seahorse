from __future__ import annotations

import builtins
from abc import abstractmethod
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, ClassVar

from loguru import logger

from seahorse.game.action import Action
from seahorse.utils.custom_exceptions import MethodNotImplementedError
from seahorse.utils.serializer import Serializable

if TYPE_CHECKING:
    from seahorse.game.game_state import GameState


class Player(Serializable):
    """
    Base class representing a player in the game.

    This abstract class defines the minimal interface
    that must be implemented by any player agent.
    It is serializable and can be extended to implement players
    with specific features for many games.

    Attributes:
        id (int): Unique identifier for the player.
        name (str): Display name of the player.
        EXPORTED_STATE_FIELDS (frozenset[str]):
            Whitelist of instance attributes exported from the player
            process to the game master. Subclasses add their own fields
            by overriding this class attribute with a frozenset.

    Example:
        Create and print a [Player][] object.

        ``` python
        >>> class MyPlayer(Player):
        ...     def compute_action(self, current_state, **kwargs):
        ...         # Implement adversarial search logic here
        ...         pass
        >>> player = MyPlayer(name="Alice")
        >>> print(player)
        Player Alice(140735688043456)
        ```
    """

    _RECORD_ENVELOPE_FIELDS: ClassVar[frozenset[str]] = frozenset({
        "id",
        "name",
    })

    EXPORTED_STATE_FIELDS: ClassVar[frozenset[str]] = frozenset()

    def __init_subclass__(cls, **kwargs) -> None:
        super().__init_subclass__(**kwargs)
        cls._validate_exported_state_fields()

    def __init__(self, name: str = "bob", *,
                 id: int | None = None, **_) -> None:
        """
        Initializes a new instance of the Player class.

        Args:
            name (str): Name of the player. Defaults to "bob".
            id (int | None): Identifier to assign to the player (keyword-only).
                Useful for restoring distant game states.
                If None, a unique ID is automatically generated.
            **_ (dict[str, _]):
                Additional arguments (ignored for compatibility).

        Note:
            The ID is generated using Python's built-in `id()`
            function if not provided, ensuring uniqueness
            during the execution lifetime.
        """
        self.name = name
        if id is None:
            self.id = builtins.id(self)
        else:
            self.id = id

    @classmethod
    def _validate_exported_state_fields(cls) -> None:
        cls.exported_state_fields()

    @classmethod
    def exported_state_fields(cls) -> frozenset[str]:
        """Returns the union of exported state fields declared in the MRO."""
        fields: frozenset[str] = frozenset()

        for klass in reversed(cls.__mro__):
            declared = klass.__dict__.get(
                "EXPORTED_STATE_FIELDS", frozenset()
            )

            if not isinstance(declared, frozenset):
                msg = (
                    f"{klass.__name__}.EXPORTED_STATE_FIELDS must be a "
                    f"frozenset[str], not {type(declared).__name__}."
                )
                raise TypeError(msg)

            if not all(isinstance(field, str) for field in declared):
                msg = (
                    f"{klass.__name__}.EXPORTED_STATE_FIELDS must only "
                    "contain strings."
                )
                raise TypeError(msg)

            forbidden = declared & Player._RECORD_ENVELOPE_FIELDS
            if forbidden:
                msg = (
                    f"{klass.__name__}.EXPORTED_STATE_FIELDS contains "
                    f"reserved record fields: {sorted(forbidden)}. "
                    "These fields are already exported by id/name."
                )
                raise ValueError(msg)

            fields |= declared

        return fields

    def get_state_fields(self) -> frozenset[str]:
        """Returns the effective state whitelist for this instance."""
        return type(self).exported_state_fields()

    def get_state(self) -> dict[str, Any]:
        """Returns the raw whitelisted state values.

        The returned mapping is intended for transport between the player
        process and the game master. Missing declared fields are reported
        instead of being silently omitted.
        """
        state: dict[str, Any] = {}
        missing: list[str] = []

        for field in sorted(self.get_state_fields()):
            try:
                state[field] = getattr(self, field)
            except AttributeError:
                missing.append(field)

        if missing:
            msg = (
                f"{type(self).__name__}: exported state fields "
                f"{missing!r} are declared but not set on the instance."
            )
            raise AttributeError(msg)

        return state

    def set_state(self, state: dict[str, Any]) -> None:
        """Restores whitelisted state fields in place.

        Fields outside the whitelist are left untouched, which preserves
        caches and other non-exported attributes in the master process.
        """
        allowed = self.get_state_fields()

        for field, value in state.items():
            if field not in allowed or field == "id":
                continue

            try:
                setattr(self, field, value)
            except AttributeError as exc:
                # Exported computed/read-only properties are not restorable.
                logger.debug(
                    f"Field {field!r} is not restorable on "
                    f"{type(self).__name__}: {exc}"
                )

    def get_record_state(self) -> dict[str, Any]:
        """Returns a JSON-serializable projection of the whitelisted state."""
        return {
            field: self._to_record_value(value, field)
            for field, value in self.get_state().items()
        }

    @staticmethod
    def _to_record_value(value: Any, field: str) -> Any:
        if value is None or isinstance(value, (bool, int, float, str)):
            return value

        if isinstance(value, Serializable):
            return Player._to_record_value(value.to_json(), field)

        if isinstance(value, Mapping):
            return {
                str(key): Player._to_record_value(item, field)
                for key, item in value.items()
            }

        if isinstance(value, (list, tuple)):
            return [
                Player._to_record_value(item, field)
                for item in value
            ]

        if isinstance(value, (set, frozenset)):
            return [
                Player._to_record_value(item, field)
                for item in sorted(value, key=repr)
            ]

        msg = (
            f"Field {field!r} contains a {type(value).__name__} which is "
            "not JSON-serializable. Export a primitive value or override "
            "get_record_state()."
        )
        raise TypeError(msg)

    def to_record(self) -> dict[str, Any]:
        """Returns the player entry used in the ``done`` payload."""
        return {
            "id": self.get_id(),
            "name": self.get_name(),
            "state": self.get_record_state(),
        }

    @abstractmethod
    def compute_action(self, current_state: GameState, **kwargs) -> Action:
        """
        Computes the next action to play in the current game state.

        Abstract method to be implemented by subclasses.
        Should contain the adversarial search logic.

        Args:
            current_state (GameState):
                Current game state from which to compute the action.
            **kwargs (dict[str, _]):
                Additional arguments to customize the computation.
                May include:
                - `remaining_time`: Time limit for computation in seconds.
                - `depth`: Maximum search depth.
                - `heuristic`: Custom evaluation function.

        Returns:
            Action: The selected action to play.

        Raises:
            MethodNotImplementedError:
                If the method is not implemented in the derived class.
        """
        raise MethodNotImplementedError()

    def get_id(self) -> int:
        """
        Retrieves the unique identifier of the player.

        Returns:
            int: Unique numeric identifier of the player.

        Example:
            Identifiers are non-negative and unique.

            ``` python
            >>> player_1 = Player(name="Alice")
            >>> player_1.get_id() > 0
            True
            >>> player_2 = Player(name="Bob")
            >>> player_1.get_id() != player_2.get_id()
            True
            ```
        """
        return self.id

    def get_name(self) -> str:
        """
        Retrieves the name of the player.

        Returns:
            str: Display name of the player.
        """
        return self.name

    def __hash__(self) -> int:
        """
        Computes the hash of the player based on its identifier.

        Returns:
            int: Hash of the Player object.
        """
        return self.id

    def __eq__(self, value: object) -> bool:
        """
        Compares two players by identity.

        Args:
            value (object): Other object to compare with.

        Returns:
            bool: True if both elements are Player instances with the same
                identifier, False otherwise.

        Note:
            Comparing players of different concrete classes is supported:
            only the identifier determines identity.
        """
        if not isinstance(value, Player):
            return NotImplemented
        return self.get_id() == value.get_id()

    def __str__(self) -> str:
        """
        Human-readable representation of the player.

        Returns:
            str: Format "Player {name}({id})".

        Example:
            Rendered string format for an instance of [Player][].

            ``` python
            >>> player = Player(name="Charlie", id=123)
            >>> str(player)
            'Player Charlie(123)'
            ```
        """
        return f"Player {self.get_name()}({self.get_id()})"
