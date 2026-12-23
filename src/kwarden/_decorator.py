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
from typing import TYPE_CHECKING, ParamSpec, TypeVar, overload

from ._scan import find_kwargs_keys
from ._warning import UnusedKwargWarning, warn_unused

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from collections.abc import Set as AbstractSet
    from contextvars import Token

P = ParamSpec("P")
R = TypeVar("R")

# The keys no call of the current chain has read yet, None outside a chain
_kwargs_remaining: ContextVar[set[str] | None] = ContextVar(
    "_kwargs_remaining", default=None
)


# Two tools clash on the overloads: numpydoc wants a docstring on each
# (GL08), ruff forbids it (D418), since the real function below has it.
# The ignore comments can go once numpydoc skips overloads (its issue 559)
@overload
def track_kwargs(  # numpydoc ignore=GL08
    func: Callable[P, R],
) -> Callable[P, R]: ...


@overload
def track_kwargs(  # numpydoc ignore=GL08
    *,
    extra_keys: AbstractSet[str] | None = None,
    switch_keys: Mapping[str, Callable[..., object]] | None = None,
    category: type[UnusedKwargWarning] = UnusedKwargWarning,
    package: str | None = None,
) -> Callable[[Callable[P, R]], Callable[P, R]]: ...


def track_kwargs(
    func: Callable[P, R] | None = None,
    *,
    extra_keys: AbstractSet[str] | None = None,
    switch_keys: Mapping[str, Callable[..., object]] | None = None,
    category: type[UnusedKwargWarning] = UnusedKwargWarning,
    package: str | None = None,
) -> Callable[P, R] | Callable[[Callable[P, R]], Callable[P, R]]:
    """Warn about the keyword arguments that no function in a call reads.

    The keys the function reads are found once, from its source, when it
    is decorated; a key that names a parameter never reaches ``**kwargs``,
    so the parameter names count as read too. When the first decorated
    call of a chain returns, the keys it was given that no call of the
    chain read are reported with an ``UnusedKwargWarning``, at the line
    that made the call.

    It is written bare, as ``@track_kwargs``, or called with options, as
    ``@track_kwargs(extra_keys={"color"})``.

    Parameters
    ----------
    func : Callable[P, R] | None, default=None
        The function to track. Its source must be available. None when the
        decorator is called with options.
    extra_keys : AbstractSet[str] | None, default=None
        Keys that always count as read, for those the source does not
        name: read through a variable, or passed on to another library.
    switch_keys : Mapping[str, Callable[..., object]] | None, default=None
        For each keyword, a function whose keys count as read when that
        keyword is given, even if the function is never called: the keys
        it reads and the names of its parameters.
    category : type[UnusedKwargWarning], default=UnusedKwargWarning
        The class of the warning. A library gives its own subclass, so its
        users can filter that one alone.
    package : str | None, default=None
        The name of the library that uses kwarden. The warning points at
        the first line outside it, which is its user's. None skips only
        the lines of kwarden.

    Returns
    -------
    Callable[P, R] | Callable[[Callable[P, R]], Callable[P, R]]
        The function wrapped, with the same signature, or the decorator
        that wraps it when called with options.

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

    A key read through a variable is named in ``extra_keys``:

    >>> @track_kwargs(extra_keys={"color"})
    ... def pick(name, **kwargs):
    ...     return kwargs[name]
    >>> pick("color", color="red")
    'red'

    The keys of ``legend`` count only when ``legpos`` is given:

    >>> def legend(size=1, **kwargs):
    ...     return size, kwargs["frame"]
    >>> @track_kwargs(switch_keys={"legpos": legend})
    ... def draw(**kwargs):
    ...     return kwargs["legpos"]
    >>> draw(legpos="top", size=2, frame=True)
    'top'

    A library gives its own warning, and its name:

    >>> class MylibWarning(UnusedKwargWarning):
    ...     pass
    >>> @track_kwargs(category=MylibWarning, package="mylib")
    ... def show(**kwargs):
    ...     return kwargs["color"]
    >>> with warnings.catch_warnings(record=True) as caught:
    ...     warnings.simplefilter("always")
    ...     show(color="red", colour="blue")
    'red'
    >>> print(caught[0].category.__name__)
    MylibWarning
    """
    # The keys that each switch keyword makes count as read
    switched: dict[str, frozenset[str]] = {}
    if switch_keys is not None:
        key: str
        method: Callable[..., object]
        for key, method in switch_keys.items():
            switched[key] = find_kwargs_keys(method) | frozenset(
                inspect.signature(method).parameters
            )

    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        """Wrap one function with the options given to ``track_kwargs``.

        The keys it reads and the names of its parameters are found here,
        once, and not at every call.

        Parameters
        ----------
        func : Callable[P, R]
            The function to track.

        Returns
        -------
        Callable[P, R]
            The function wrapped, with the same signature.

        See Also
        --------
        track_kwargs : The function that receives the options.

        Examples
        --------
        >>> decorator = track_kwargs(extra_keys={"color"})
        >>> @decorator
        ... def pick(name, **kwargs):
        ...     return kwargs[name]
        >>> pick("color", color="red")
        'red'
        """
        used_keys: frozenset[str] = find_kwargs_keys(func)
        if extra_keys is not None:
            used_keys = frozenset(used_keys | extra_keys)
        param_keys: frozenset[str] = frozenset(
            inspect.signature(func).parameters
        )

        @functools.wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            """Call the function, removing the keys it reads from the record.

            The first call of a chain starts the record from its own
            keywords and, once the function returns, issues an
            ``UnusedKwargWarning`` if some keys were left. A call inside a
            chain only removes the keys it reads. The keys of a switched
            function count as read when its keyword is in the call.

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
            read_keys: frozenset[str] = used_keys | param_keys
            key: str
            keys: frozenset[str]
            for key, keys in switched.items():
                if key in kwargs:
                    read_keys |= keys
            current: set[str] | None = _kwargs_remaining.get()
            if current is not None:
                current -= read_keys
                return func(*args, **kwargs)
            current = set(kwargs) - read_keys
            token: Token[set[str] | None] = _kwargs_remaining.set(current)
            try:
                result: R = func(*args, **kwargs)
            finally:
                # Also when the function raises, so the next call starts a chain
                _kwargs_remaining.reset(token)
            if bool(current):
                warn_unused(current, func, category, package)
            return result

        wrapper.__dict__["__tracked_keys__"] = used_keys
        return wrapper

    return decorator if func is None else decorator(func)
