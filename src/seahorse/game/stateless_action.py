from __future__ import annotations

import json
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

from seahorse.game.action import Action
from seahorse.game.stateful_action import StatefulAction
from seahorse.utils.custom_exceptions import NoGameStateProvidedError
from seahorse.utils.serializer import Serializable

if TYPE_CHECKING:
    from seahorse.game.game_state import GameState


class StatelessAction(Action):
    """
    Lightweight, serializable action representation
    without embedded game state.

    This class only contains transition data that can be applyed
    to [game state][...game_state.GameState] to compute another
    game state resulting from the action.

    Few benefits from a stateless implementation:
        - Enable reduced memory footprint compared to
        [StatefulAction][...stateful_action.StatefulAction]
        - Separation of action data from game state logic
        - Can be cached and reused across different game states

    Attributes:
        data (dict): Dictionary containing all action parameters in a
            JSON-serializable format.
    """

    def __init__(self, data: dict) -> None:
        """
        Initializes a StatelessAction with serializable data.

        Args:
            data (dict):
                JSON-serializable dictionary containing all action parameters.
                Must include everything needed to reconstruct the action
                in a game state context.

        Note:
            The data should be kept minimal to optimize serialization
            and transmission. Avoid storing computed or derived values.

        """
        self.data = data

    def get_stateful_action(self, game_state: GameState) -> StatefulAction:
        """
        Converts this stateless action to a
        [StatefulAction][....stateful_action.StatefulAction] by applying it
        to a specific game state.

        Args:
            game_state (GameState):
                The current game state to apply the action to.
                Must not be None.

        Returns:
            StatefulAction: A fully-contextualized action containing both
                source and resulting game states.

        Raises:
            NoGameStateProvidedError: If game_state is None.

        Note:
            This method delegates to
            [apply_action][....game_state.GameState.apply_action] to
            compute the resulting state.
            The [GameState][....game_state.GameState]
            subclass must implement this method
            to handle this specific action type.
        """
        if game_state is None:
            raise NoGameStateProvidedError()

        return StatefulAction(game_state, game_state.apply_action(self))

    @staticmethod
    def _freeze(value: Any) -> Any:
        """
        Converts nested action data into hashable, canonical values.

        Mappings become frozensets of ``(key, value)`` pairs, sequences
        become tuples, and sets become frozensets. Dictionary insertion
        order therefore has no effect on hashing or equality.
        """
        if isinstance(value, Mapping):
            return frozenset(
                (
                    StatelessAction._freeze(key),
                    StatelessAction._freeze(item),
                )
                for key, item in value.items()
            )
        if isinstance(value, (list, tuple)):
            return tuple(StatelessAction._freeze(item) for item in value)
        if isinstance(value, (set, frozenset)):
            return frozenset(StatelessAction._freeze(item) for item in value)
        return value

    def __hash__(self) -> int:
        """
        Computes an order-independent hash from the action's data.

        Returns:
            int: Hash value for use in dictionaries and sets.
        """
        return hash(self._freeze(self.data))

    def __eq__(self, value: object) -> bool:
        """
        Compares two StatelessActions structurally.

        Args:
            value (object): Other object to compare with.

        Returns:
            bool: True if both actions have the same canonical data,
                False otherwise.
        """
        if not isinstance(value, StatelessAction):
            return NotImplemented
        return self._freeze(self.data) == self._freeze(value.data)

    def __str__(self) -> str:
        """
        Human-readable string representation.

        Returns:
            str: String representation showing the action data.
        """
        return "StatelessAction: " + str(self.data)

    def to_json(self) -> dict:
        """
        Serializes the action to a JSON-compatible dictionary.

        Returns:
            dict: Dictionary containing all action data and the encoded
                concrete action class.
        """
        return {
            **self.__dict__,
            "__action_type__": Serializable.encode_type(type(self)),
        }

    @classmethod
    def from_json(cls, data: str | dict) -> StatelessAction:
        """Restores a stateless action, including its concrete subclass.

        Args:
            data (str | dict): JSON string or decoded payload produced by
                ``to_json()``.

        Returns:
            StatelessAction: Action reconstructed as its encoded concrete
                class, with all additional subclass attributes restored.
        """
        if isinstance(data, str):
            data = json.loads(data)

        action_type = Serializable.decode_type(data["__action_type__"])
        obj = action_type.__new__(action_type)

        for key, value in data.items():
            if key == "__action_type__":
                continue
            setattr(obj, key, value)

        return obj
