from __future__ import annotations

import json
from typing import TYPE_CHECKING

from seahorse.game.action import Action
from seahorse.utils.serializer import Serializable

if TYPE_CHECKING:
    from seahorse.game.game_state import GameState


class StatefulAction(Action):
    """
    Complete action representation with embedded
    [game state][...game_state.GameState] context.

    This class contains both source and destination game states and
    is the most straight forward representation of state transition.
    StatefulActions are also used to validate
    [players][....player.player.Player]
    computed action with game state
    [get_possible_stateful_actions]
    [...game_state.GameState.get_possible_stateful_actions] method.

    Attributes:
        current_game_state (GameState): The game state before the action.
        next_game_state (GameState): The game state after applying the action.
    """

    def __init__(self, current_game_state: GameState,
                 next_game_state: GameState) -> None:
        """
        Initializes a StatefulAction with source and destination game states.

        Args:
            current_game_state (GameState): The game state before the action.
            next_game_state (GameState): The resulting game state after
                the action.

        Note:
            The `next_game_state` should be the result of applying this
            specific action to the `current_game_state`.
        """
        self.current_game_state = current_game_state
        self.next_game_state = next_game_state

    def get_current_game_state(self) -> GameState:
        """
        Retrieves the source game state.

        Returns:
            GameState: The game state before the action was applied.
        """
        return self.current_game_state

    def get_next_game_state(self) -> GameState:
        """
        Retrieves the resulting game state.

        Returns:
            GameState: The game state after applying the action.
        """
        return self.next_game_state

    def get_stateful_action(self, *_, **_kwargs) -> StatefulAction:
        """
        Returns self since this action is already stateful.

        Args:
            *_ (tuple[_,...]):
                Ignored arguments (for compatibility with abstract method).

        Returns:
            StatefulAction: This same instance.

        Note:
            Since `StatefulAction` already contains game state information,
            this method simply returns `self` without creating a new object.
        """
        return self

    def __hash__(self) -> int:
        """
        Computes a hash based on both game states.

        Returns:
            int: Combined hash of current and next game states.
        """
        return hash((hash(self.get_next_game_state()),
                     hash(self.get_current_game_state())))

    def __eq__(self, value: object) -> bool:
        """
        Compares two StatefulActions structurally.

        Args:
            value (object): Other object to compare with.

        Returns:
            bool: True if both actions have structurally equal current and
                next game states.
        """
        if not isinstance(value, StatefulAction):
            return NotImplemented
        return (
            self.current_game_state == value.current_game_state
            and self.next_game_state == value.next_game_state
        )

    def __str__(self) -> str:
        """
        Detailed string representation showing state transition.

        Returns:
            str: Multiline string showing
                the transition between
                game states.
        """
        return "From:\n" + self.get_current_game_state().get_rep().__str__() \
            + "\nto:\n" + self.get_next_game_state().get_rep().__str__()

    def to_json(self) -> dict:
        """
        Serializes the action to a JSON-compatible dictionary.

        Returns:
            dict: Dictionary containing both game states, the encoded
                concrete action class and any additional subclass fields.
        """
        payload = {
            key: value
            for key, value in self.__dict__.items()
            if key not in ("current_game_state", "next_game_state")
        }
        payload.update({
            "current_game_state": self.current_game_state.to_json(),
            "next_game_state": self.next_game_state.to_json(),
            "__action_type__": Serializable.encode_type(type(self)),
            "__game_state_type__": Serializable.encode_type(
                type(self.next_game_state)
            ),
        })
        return payload

    @classmethod
    def from_json(cls, data: dict | str) -> StatefulAction:
        """
        Restores a stateful action, including its concrete subclass.

        Args:
            data (dict | str): JSON string or decoded payload produced by
                ``to_json()``.

        Returns:
            StatefulAction: Action reconstructed as its encoded concrete
                class, with both game states and additional subclass
                attributes restored.
        """
        if isinstance(data, str):
            data = json.loads(data)

        action_type = Serializable.decode_type(data["__action_type__"])
        game_state_type = Serializable.decode_type(data["__game_state_type__"])

        current_st = game_state_type.from_json(
            data["current_game_state"]
        )
        next_st = game_state_type.from_json(
            data["next_game_state"]
        )

        obj = action_type.__new__(action_type)
        for key, value in data.items():
            if key in (
                "current_game_state",
                "next_game_state",
                "__action_type__",
                "__game_state_type__",
            ):
                continue
            setattr(obj, key, value)

        obj.current_game_state = current_st
        obj.next_game_state = next_st
        return obj
