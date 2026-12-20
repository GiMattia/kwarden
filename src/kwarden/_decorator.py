# Copyright (c) 2026 Giancarlo Mattia
"""Track the keyword arguments of a call chain and warn about unused ones.

The first decorated call of a chain records the keywords it was given,
every decorated call inside it removes the keys it reads, and once the
first call returns, the keys no call read are reported. The record lives
in a ContextVar, so chains running in different threads or async tasks
keep separate records.
"""

from __future__ import annotations

import functools
import inspect
from contextvars import ContextVar
from typing import TYPE_CHECKING, ParamSpec, TypeVar

from ._scan import find_kwargs_keys
from ._warning import warn_unused

if TYPE_CHECKING:
    from collections.abc import Callable
    from contextvars import Token

P = ParamSpec("P")
R = TypeVar("R")

# The keys no call of the current chain has read yet, None outside a chain
_kwargs_remaining: ContextVar[set[str] | None] = ContextVar(
    "_kwargs_remaining", default=None
)


def track_kwargs(func: Callable[P, R]) -> Callable[P, R]:
    """Warn about the keyword arguments that no function in a call reads.

    The keys the function reads are found once, from its source, when it
    is decorated; a key that names a parameter never reaches ``**kwargs``,
    so the parameter names count as read too. When the first decorated
    call of a chain returns, the keys it was given that no call of the
    chain read are reported with an ``UnusedKwargWarning``, at the line
    that made the call.

    Parameters
    ----------
    func : Callable[P, R]
        The function to track. Its source must be available.

    Returns
    -------
    Callable[P, R]
        The function wrapped, with the same signature.

    See Also
    --------
    find_kwargs_keys : How the keys a function reads are found.
    warn_unused : How the keys no call read are reported.

    Examples
    --------
    >>> import warnings
    >>> @track_kwargs
    ... def plot(**kwargs):
    ...     return kwargs["color"]
    >>> with warnings.catch_warnings(record=True) as caught:
    ...     warnings.simplefilter("always")
    ...     plot(color="red", colour="blue")
    'red'
    >>> print(caught[0].message)
    Unused kwargs: {'colour'} in function plot of kwarden._decorator
    """
    used_keys: frozenset[str] = find_kwargs_keys(func)
    param_keys: frozenset[str] = frozenset(inspect.signature(func).parameters)

    @functools.wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        """Call the function, removing the keys it reads from the record.

        The first call of a chain starts the record from its own keywords
        and, once the function returns, warns about the keys left. A call
        inside a chain only removes the keys it reads.

        Parameters
        ----------
        *args : P.args
            Passed to the function unchanged.
        **kwargs : P.kwargs
            Passed to the function unchanged.

        Returns
        -------
        R
            What the function returns.

        Warns
        -----
        UnusedKwargWarning
            From the first call of a chain, when some keys were not read.

        See Also
        --------
        track_kwargs : The decorator that makes this wrapper.

        Examples
        --------
        >>> @track_kwargs
        ... def plot(**kwargs):
        ...     return kwargs["color"]
        >>> plot(color="red")
        'red'
        """
        current: set[str] | None = _kwargs_remaining.get()
        if current is not None:
            current -= used_keys
            current -= param_keys
            return func(*args, **kwargs)
        current = set(kwargs) - used_keys - param_keys
        token: Token[set[str] | None] = _kwargs_remaining.set(current)
        try:
            result: R = func(*args, **kwargs)
        finally:
            # Also when the function raises, so the next call starts a chain
            _kwargs_remaining.reset(token)
        if bool(current):
            warn_unused(current, func)
        return result

    wrapper.__dict__["__tracked_keys__"] = used_keys
    return wrapper
