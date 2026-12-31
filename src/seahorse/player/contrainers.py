"""Deprecated compatibility alias for :mod:`seahorse.player.containers`."""

from __future__ import annotations

import warnings

from seahorse.player.containers import PlayerContainer

warnings.warn(
    "seahorse.player.contrainers is deprecated; "
    "import PlayerContainer from seahorse.player.containers instead.",
    DeprecationWarning,
    stacklevel=2,
)

__all__ = ["PlayerContainer"]
