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


def _find_tested_keys(node: ast.Compare) -> set[str]:
    """Find the keys that a comparison looks for in ``kwargs``.

    A comparison can be chained: ``name == "key" in kwargs`` compares
    ``name`` with ``"key"``, then ``"key"`` with ``kwargs``. Each pair is
    checked, and a key counts when it is a string literal tested with
    ``in`` or ``not in``.

    Parameters
    ----------
    node : ast.Compare
        The comparison to read.

    Returns
    -------
    set[str]
        Every key tested by a literal name.

    See Also
    --------
    _find_kwargs_keys_from_source : The scan that meets the comparison.

    Examples
    --------
    >>> tree = ast.parse("name == 'a' in kwargs", mode="eval")
    >>> _find_tested_keys(tree.body)
    {'a'}
    """
    keys: set[str] = set()
    key: str
    left: ast.expr
    op: ast.cmpop
    right: ast.expr
    for left, op, right in zip(
        [node.left, *node.comparators[:-1]],
        node.ops,
        node.comparators,
        strict=True,
    ):
        match left, op, right:
            case (
                ast.Constant(value=str(key)),
                ast.In() | ast.NotIn(),
                ast.Name(id="kwargs"),
            ):
                keys.add(key)
            case _:
                pass
    return keys


@functools.cache
def _find_kwargs_keys_from_source(source: str) -> frozenset[str]:
    """Find the keys that the source of a function reads from ``kwargs``.

    Every node of the parsed source is visited, and a key counts when it is
    a string literal in ``kwargs["key"]``, the first argument of
    ``kwargs.get``, ``kwargs.pop`` or ``kwargs.setdefault``, or tested with
    ``"key" in kwargs``. The result is cached on the source text, so two
    functions with identical text are read once.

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
    node: ast.AST
    key: str
    for node in ast.walk(ast.parse(source)):
        # In a pattern, str(key) matches a string and names it key
        match node:
            case ast.Subscript(
                value=ast.Name(id="kwargs"),
                slice=ast.Constant(value=str(key)),
            ):
                keys.add(key)
            case ast.Call(
                func=ast.Attribute(
                    value=ast.Name(id="kwargs"),
                    attr="get" | "pop" | "setdefault",
                ),
                args=[ast.Constant(value=str(key)), *_],
            ):
                keys.add(key)
            case ast.Compare():
                keys |= _find_tested_keys(node)
            case _:
                pass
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
