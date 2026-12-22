# Copyright (c) 2026 Giancarlo Mattia
"""Raise the warning about unused keyword arguments at the user's line.

The warning points at the first line outside kwarden, however many
decorated functions the call went through, which a fixed ``stacklevel``
cannot do. Frames are told apart by the name of their module, which works
the same on every Python version and wherever kwarden lives, even when it
is copied into another package.
"""

from __future__ import annotations

import inspect
import warnings
from typing import TYPE_CHECKING, TypeGuard

if TYPE_CHECKING:
    from collections.abc import Callable
    from types import FrameType

# The package these modules belong to, kwarden or the one it was copied into
_PACKAGE: str = __name__.rpartition(".")[0]


class UnusedKwargWarning(UserWarning):
    """Warning about keyword arguments that no function in a call read.

    Raised once per call, by the outermost decorated function, after every
    function the call went through has taken the keys it reads. A key left
    over is usually a typo, which Python would otherwise accept in silence.

    See Also
    --------
    warn_unused : The function that raises it.

    Examples
    --------
    >>> import warnings
    >>> with warnings.catch_warnings():
    ...     warnings.simplefilter("ignore", UnusedKwargWarning)
    ...     warn_unused({"colour"}, print)
    """


def _in_package(frame: FrameType | None) -> TypeGuard[FrameType]:
    """Tell whether a frame runs code of this package.

    A frame belongs to the package when the name of its module is the
    package's own or starts with it, as for every module of kwarden. No
    frame, past the end of the stack, belongs to nothing.

    Parameters
    ----------
    frame : FrameType | None
        The frame to test, or None past the end of the stack.

    Returns
    -------
    TypeGuard[FrameType]
        True when the frame's module is the package or one of its modules.

    See Also
    --------
    warn_unused : The function that walks the stack with it.

    Examples
    --------
    >>> _in_package(None)
    False
    """
    caller: object = None if frame is None else frame.f_globals.get("__name__")
    return isinstance(caller, str) and (
        caller == _PACKAGE or caller.startswith(f"{_PACKAGE}.")
    )


def warn_unused(keys: set[str], func: Callable[..., object]) -> None:
    """Warn about the keys that no function in a call read.

    Always issues an ``UnusedKwargWarning`` naming the keys, the function
    and its module. It walks up the stack from here while the frames belong
    to the package, and hands their count to ``warnings.warn`` as the
    ``stacklevel``, so the warning points at the line that made the call.

    Parameters
    ----------
    keys : set[str]
        The keys that no function in the call read.
    func : Callable[..., object]
        The decorated function the call started from, named in the message.

    See Also
    --------
    UnusedKwargWarning : The category of the warning.

    Examples
    --------
    >>> import warnings
    >>> with warnings.catch_warnings(record=True) as caught:
    ...     warnings.simplefilter("always")
    ...     warn_unused({"colour"}, print)
    >>> print(caught[0].message)
    Unused kwargs: {'colour'} in function print of builtins
    """
    name: str = str(getattr(func, "__name__", repr(func)))
    module: str = str(getattr(func, "__module__", "<unknown>"))
    level: int = 1
    frame: FrameType | None = inspect.currentframe()

    while _in_package(frame):
        frame = frame.f_back
        level += 1

    warnings.warn(
        f"Unused kwargs: {keys} in function {name} of {module}",
        UnusedKwargWarning,
        stacklevel=level,
    )
