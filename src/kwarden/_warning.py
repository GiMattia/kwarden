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
from typing import TYPE_CHECKING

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


def warn_unused(keys: set[str], func: Callable[..., object]) -> None:
    """Warn about the keys that no function in a call read.

    Walks up the stack from here while the frames belong to the package,
    and hands their count to ``warnings.warn`` as the ``stacklevel``, so
    the warning points at the line that made the call.

    Parameters
    ----------
    keys : set[str]
        The keys that no function in the call read.
    func : Callable[..., object]
        The decorated function the call started from, named in the message.

    Warns
    -----
    UnusedKwargWarning
        Always, naming the keys, the function and its module.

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

    while frame is not None:
        caller: object = frame.f_globals.get("__name__")
        if not (
            isinstance(caller, str)
            and (caller == _PACKAGE or caller.startswith(f"{_PACKAGE}."))
        ):
            break
        frame = frame.f_back
        level += 1

    warnings.warn(
        f"Unused kwargs: {keys} in function {name} of {module}",
        UnusedKwargWarning,
        stacklevel=level,
    )
