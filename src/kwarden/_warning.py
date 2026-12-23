# Copyright (c) 2026 Giancarlo Mattia
"""Raise the warning about unused keyword arguments at the user's line.

The warning points at the first line outside kwarden, and outside the
library that uses it when its name is given, however many decorated
functions the call went through, which a fixed ``stacklevel`` cannot do.
Frames are told apart by the name of their module, which works the same
on every Python version and wherever kwarden lives, even when it is
copied into another package.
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
    track_kwargs : The decorator that issues it.

    Examples
    --------
    >>> import warnings
    >>> from kwarden import track_kwargs
    >>> @track_kwargs
    ... def plot(**kwargs):
    ...     return kwargs["color"]
    >>> with warnings.catch_warnings():
    ...     warnings.simplefilter("ignore", UnusedKwargWarning)
    ...     plot(color="red", colour="blue")
    'red'
    """


def _in_packages(
    frame: FrameType | None, prefixes: tuple[str, ...]
) -> TypeGuard[FrameType]:
    """Tell whether a frame runs code of the packages to skip.

    A frame belongs to a package when the name of its module is the
    package's own or starts with it and a dot. No frame, past the end of
    the stack, belongs to nothing.

    Parameters
    ----------
    frame : FrameType | None
        The frame to test, or None past the end of the stack.
    prefixes : tuple[str, ...]
        The name of each package, followed by a dot.

    Returns
    -------
    TypeGuard[FrameType]
        True when the frame's module is one of the packages or inside one.

    See Also
    --------
    warn_unused : The function that walks the stack with it.

    Examples
    --------
    >>> _in_packages(None, ("kwarden.",))
    False
    """
    caller: object = None if frame is None else frame.f_globals.get("__name__")
    # The dots keep the module mylib2 out of the package mylib
    return isinstance(caller, str) and f"{caller}.".startswith(prefixes)


def warn_unused(
    keys: set[str],
    func: Callable[..., object],
    category: type[UnusedKwargWarning],
    package: str | None,
) -> None:
    """Warn about the keys that no function in a call read.

    Always issues a warning naming the keys, the function and its module.
    It walks up the stack from here while the frames belong to kwarden or
    to ``package``, and hands their count to ``warnings.warn`` as the
    ``stacklevel``, so the warning points at the line that made the call.

    Parameters
    ----------
    keys : set[str]
        The keys that no function in the call read.
    func : Callable[..., object]
        The decorated function the call started from, named in the message.
    category : type[UnusedKwargWarning]
        The class of the warning.
    package : str | None
        The name of the library whose lines are skipped too, or None to
        skip only those of kwarden.

    See Also
    --------
    UnusedKwargWarning : The class every category derives from.

    Examples
    --------
    >>> import warnings
    >>> class MylibWarning(UnusedKwargWarning):
    ...     pass
    >>> with warnings.catch_warnings(record=True) as caught:
    ...     warnings.simplefilter("always")
    ...     warn_unused({"colour"}, print, MylibWarning, "mylib")
    >>> print(caught[0].category.__name__)
    MylibWarning
    >>> print(caught[0].message)
    Unused kwargs: {'colour'} in function print of builtins
    """
    name: str = str(getattr(func, "__name__", repr(func)))
    module: str = str(getattr(func, "__module__", "<unknown>"))
    prefixes: tuple[str, ...] = (f"{_PACKAGE}.",)
    if package is not None:
        prefixes = (*prefixes, f"{package}.")
    level: int = 1
    frame: FrameType | None = inspect.currentframe()

    while _in_packages(frame, prefixes):
        frame = frame.f_back
        level += 1

    warnings.warn(
        f"Unused kwargs: {keys} in function {name} of {module}",
        category,
        stacklevel=level,
    )
