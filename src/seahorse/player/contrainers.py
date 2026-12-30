"""Deprecated compatibility alias for `seahorse.player.containers`.

!!! warning "Deprecated since 1.3.0"
    Import ``PlayerContainer`` from :mod:`seahorse.player.containers`
    instead. This alias will be removed in 2.0.0.
"""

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
