"""Utilities for issuing deprecation warnings to Seahorse game designers."""

from __future__ import annotations

import functools
import warnings as _warnings
from collections.abc import Callable
from typing import Any, ParamSpec, TypeVar

P = ParamSpec("P")
R = TypeVar("R")


class SeahorseDeprecationWarning(DeprecationWarning):
    """Warning for deprecated Seahorse APIs.

    It is a ``DeprecationWarning`` subclass, so it is hidden by default
    during normal gameplay. Game designers see it in tests or when running
    Python with deprecation warnings enabled.
    """


# Already warned keys
_WARNED: set[Any] = set()


def warn_deprecated(
    message: str,
    *,
    stacklevel: int = 2,
    key: Any | None = None,
) -> None:
    """Emits a Seahorse deprecation warning.

    Args:
        message (str): Message describing the deprecated API and migration.
        stacklevel (int): Stack level forwarded to ``warnings.warn``.
        key (Any | None): If provided, the warning is emitted only once for
            this key. Use a class, a function or a tuple such as
            ``(cls, "scores")``. If ``None``, the warning is emitted on
            every call.
    """
    if key is not None:
        if key in _WARNED:
            return
        _WARNED.add(key)

    _warnings.warn(
        message,
        SeahorseDeprecationWarning,
        stacklevel=stacklevel,
    )


def deprecated(
    message: str,
    *,
    since: str | None = None,
    removed_in: str | None = None,
    once: bool = True,
) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """Decorator for deprecated callables.

    Args:
        message (str): Main deprecation message.
        since (str | None): Version in which the API became deprecated.
        removed_in (str | None): Planned removal version.
        once (bool): If True, warn only once per decorated callable.

    Example:
        @deprecated(
            "GameState.get_scores() is deprecated",
            since="1.4.0",
            removed_in="2.0.0",
        )
        def get_scores(self):
            ...
    """
    details = []
    if since:
        details.append(f"deprecated since {since}")
    if removed_in:
        details.append(f"to be removed in {removed_in}")

    full_message = message
    if details:
        full_message = f"{message} ({', '.join(details)})"

    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        @functools.wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            warn_deprecated(
                full_message,
                stacklevel=2,
                key=func if once else None,
            )
            return func(*args, **kwargs)

        return wrapper

    return decorator
