# Copyright (c) 2026 Giancarlo Mattia
"""Find the keyword arguments that a function reads, from its source.

The source is parsed, never executed, which is both why the scan is safe to
run on import and why only literal keys can be found: ``kwargs[name]`` has
no key to read until the function runs.
"""

from __future__ import annotations

import ast
import functools
import inspect
import textwrap
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable


@functools.cache
def _find_kwargs_keys_from_source(source: str) -> frozenset[str]:
    """Find the keys that the source of a function reads from ``kwargs``.

    Every node of the parsed source is visited, and a key counts when it is
    a string literal in ``kwargs["key"]``. The result is cached on the
    source text, so two functions with identical text are read once.

    Parameters
    ----------
    source : str
        The source of one function, already dedented.

    Returns
    -------
    frozenset[str]
        Every key read by a literal name. Frozen, since it is the cached
        object itself.

    See Also
    --------
    find_kwargs_keys : The same scan, starting from the function itself.

    Examples
    --------
    >>> _find_kwargs_keys_from_source("def f(**kwargs): return kwargs['a']")
    frozenset({'a'})
    """
    keys: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if (
            isinstance(node, ast.Subscript)
            and isinstance(node.value, ast.Name)
            and node.value.id == "kwargs"
            and isinstance(node.slice, ast.Constant)
            and isinstance(node.slice.value, str)
        ):
            keys.add(node.slice.value)
    return frozenset(keys)


def find_kwargs_keys(func: Callable[..., object]) -> frozenset[str]:
    """Find the keys that a function reads from ``kwargs``.

    Fetches the source of the function and removes the indentation it
    carries, then hands it to the cached scan.

    Parameters
    ----------
    func : Callable[..., object]
        The function to read. Its source must be available.

    Returns
    -------
    frozenset[str]
        Every key the function reads by a literal name.

    See Also
    --------
    _find_kwargs_keys_from_source : The cached scan of the source text.

    Examples
    --------
    >>> def plot(**kwargs):
    ...     return kwargs["color"]
    >>> find_kwargs_keys(plot)
    frozenset({'color'})
    """
    source: str = inspect.getsource(func)
    # A method arrives indented inside its class, which does not parse alone
    return _find_kwargs_keys_from_source(textwrap.dedent(source))
