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
from tokenize import TokenError
from types import CodeType
from typing import TYPE_CHECKING, ParamSpec, TypeVar, overload

from ._scan import ReadKeys, find_kwargs_keys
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


def tracked_keys(func: Callable[..., object]) -> ReadKeys:
    """Give the keys that count as read when a function is called.

    For a function under ``track_kwargs`` they include its ``extra_keys``.
    One that is not decorated is read in the same way. The names of the
    parameters are left out, since they never reach ``**kwargs``, and so
    are the keys of ``switch_keys``, which depend on the call.

    Parameters
    ----------
    func : Callable[..., object]
        The function to read. Its source must be available.

    Returns
    -------
    ReadKeys
        The names of the keys, and whether the function may read any key.

    See Also
    --------
    track_kwargs : The decorator that warns about the other keys.

    Examples
    --------
    >>> def plot(**kwargs):
    ...     return kwargs["color"]
    >>> tracked_keys(plot)
    ReadKeys(names=frozenset({'color'}), every=False)
    """
    keys: object = getattr(func, "_kwarden_keys", None)
    return keys if isinstance(keys, ReadKeys) else find_kwargs_keys(func)


def _find_counted_keys(
    func: Callable[..., object], extra_keys: AbstractSet[str] | None = None
) -> ReadKeys:
    """Find the keys that count as read, also when there is no source.

    Python cannot always give the source of a function: it may come from
    ``exec``, or be a lambda inside a dictionary, whose line does not parse
    alone. A ``functools.partial``, or a function written in C, has none at
    all. They work all the same, so they are not refused, and they count as
    reading every key.

    Parameters
    ----------
    func : Callable[..., object]
        The function to read. When it is tracked already, it keeps the keys
        it has.
    extra_keys : AbstractSet[str] | None, default=None
        The keys to add, as given to ``track_kwargs``. Without a source
        they change nothing, since the other keys are not known.

    Returns
    -------
    ReadKeys
        The names of the keys, and whether the function may read any key.

    See Also
    --------
    tracked_keys : The same keys, for a function whose source is available.

    Examples
    --------
    >>> def pick(name, **kwargs):
    ...     return kwargs[name]
    >>> _find_counted_keys(pick)
    ReadKeys(names=frozenset(), every=True)
    >>> _find_counted_keys(pick, extra_keys={"color"})
    ReadKeys(names=frozenset({'color'}), every=False)
    """
    keys: ReadKeys
    try:
        keys = tracked_keys(func)
    except (OSError, SyntaxError, TokenError, TypeError):
        # Its source cannot be read, so it may read any key
        return ReadKeys(frozenset(), every=True)
    if extra_keys is None:
        return keys
    # The author named the keys, so the others are not read
    return ReadKeys(frozenset(keys.names | extra_keys), every=False)


def _find_parameter_names(func: Callable[..., object]) -> frozenset[str]:
    """Find the parameters of a function that can be given by name.

    They come from the compiled function, which holds the names without
    their types: a type imported only for the type checkers does not exist
    when the code runs, and looking it up would fail. The parameters with
    ``*`` and ``**`` are left out, and so are those given only by position,
    since a keyword with their name goes to ``**kwargs``.

    Parameters
    ----------
    func : Callable[..., object]
        The function to read. For a class, its ``__init__`` is read.

    Returns
    -------
    frozenset[str]
        The names of the parameters. Empty when the function is not written
        in Python.

    See Also
    --------
    _find_counted_keys : The keys read from ``**kwargs``.

    Examples
    --------
    >>> def plot(data, /, size=1, **kwargs):
    ...     color = kwargs["color"]
    ...     return data, size, color
    >>> _find_parameter_names(plot)
    frozenset({'size'})
    """
    plain: object = inspect.unwrap(func)
    # A class is called through its __init__
    called: object = (
        getattr(plain, "__init__", None) if isinstance(plain, type) else plain
    )
    code: object = getattr(called, "__code__", None)
    if not isinstance(code, CodeType):
        return frozenset()
    # The parameters come first in co_varnames, before the local variables
    last: int = code.co_argcount + code.co_kwonlyargcount
    return frozenset(code.co_varnames[code.co_posonlyargcount : last])


def _find_switched_keys(
    switch_keys: Mapping[str, Callable[..., object]] | None,
) -> dict[str, ReadKeys]:
    """Find the keys that each switch keyword makes count as read.

    They are the keys that the function of the keyword reads, with its
    ``extra_keys`` when it is tracked, and the names of its parameters. The
    function is scanned here, once, and never called.

    Parameters
    ----------
    switch_keys : Mapping[str, Callable[..., object]] | None
        For each keyword, its function, as given to ``track_kwargs``.

    Returns
    -------
    dict[str, ReadKeys]
        For each keyword, the keys that count when it is given. Empty when
        there are no switch keywords.

    See Also
    --------
    track_kwargs : The decorator that receives the switch keywords.

    Examples
    --------
    >>> def legend(size=1):
    ...     return size
    >>> _find_switched_keys({"legpos": legend})
    {'legpos': ReadKeys(names=frozenset({'size'}), every=False)}
    """
    switched: dict[str, ReadKeys] = {}
    if switch_keys is not None:
        key: str
        method: Callable[..., object]
        names: frozenset[str]
        every: bool
        for key, method in switch_keys.items():
            names, every = _find_counted_keys(method)
            names |= _find_parameter_names(method)
            switched[key] = ReadKeys(names, every)
    return switched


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
    so the parameter names count as read too. A function that loops over
    all of its keywords, or reads one through a variable, reads every key
    it is given. When the first decorated call of a chain returns, the keys
    it was given that no call of the chain read are reported with an
    ``UnusedKwargWarning``, at the line that made the call.

    It is written bare, as ``@track_kwargs``, or called with options, as
    ``@track_kwargs(extra_keys={"color"})``.

    Parameters
    ----------
    func : Callable[P, R] | None, default=None
        The function to track. When its source cannot be read, it counts as
        reading every key. A class, a ``staticmethod`` or a ``classmethod``
        is given back as it is: the decorator goes on ``__init__``, or under
        ``@staticmethod``. None when the decorator is called with options.
    extra_keys : AbstractSet[str] | None, default=None
        Keys that always count as read, for those the source does not
        name: read through a variable, or passed on to another library.
        When given, no other key counts as read by a loop or a variable.
    switch_keys : Mapping[str, Callable[..., object]] | None, default=None
        For each keyword, a function whose keys count as read when that
        keyword is given, even if the function is never called: the keys
        it reads, its ``extra_keys`` and the names of its parameters.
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
    UnusedKwargWarning : The warning about the keys no call read.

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

    With the key named in ``extra_keys``, a typo is still reported when the
    function reads through a variable:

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
    switched: dict[str, ReadKeys] = _find_switched_keys(switch_keys)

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
            The function wrapped, with the same signature. A class, a
            ``staticmethod`` or a ``classmethod`` comes back as it is.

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
        plain: object = func
        # Wrapped in a function, these would no longer work as they are
        if isinstance(plain, (type, staticmethod, classmethod)):
            return func
        used_keys: frozenset[str]
        reads_every: bool
        used_keys, reads_every = _find_counted_keys(func, extra_keys)
        param_keys: frozenset[str] = _find_parameter_names(func)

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
            every: bool = reads_every
            key: str
            keys: ReadKeys
            for key, keys in switched.items():
                if key in kwargs:
                    read_keys |= keys.names
                    every = every or keys.every
            if every:
                read_keys = read_keys.union(kwargs)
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

        wrapper.__dict__["_kwarden_keys"] = ReadKeys(used_keys, reads_every)
        return wrapper

    return decorator if func is None else decorator(func)
