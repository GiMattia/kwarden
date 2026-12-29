# Copyright (c) 2026 Giancarlo Mattia
"""Find the keyword arguments that a function reads, from its source.

The source is parsed, never executed, which is both why the scan is safe to
run on import and why only literal keys can be named: ``kwargs[name]`` has
no key to read until the function runs, so it counts as reading them all.
"""

from __future__ import annotations

import ast
import functools
import inspect
from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from collections.abc import Callable


# Two checks of numpydoc clash here: the documentation build wants the
# fields under Parameters (PR01), its lint wants none without an __init__
class ReadKeys(NamedTuple):  # numpydoc ignore=PR01
    """What a function reads from its keywords.

    A function that loops over all of its keywords, or that reads
    ``kwargs[name]``, may read any key it is given, and the source cannot
    name them. It may also read some by name, so the two are kept apart.

    Attributes
    ----------
    names : frozenset[str]
        The keys read by a literal name, or named in ``extra_keys``.
    every : bool
        Whether the function may read any key it is given.

    See Also
    --------
    tracked_keys : The function that gives them.

    Examples
    --------
    >>> ReadKeys(names=frozenset({"color"}), every=False)
    ReadKeys(names=frozenset({'color'}), every=False)
    """

    names: frozenset[str]
    every: bool


def _find_kwargs_parameter(tree: ast.Module) -> ast.arg:
    """Find the parameter that collects the keywords of a function.

    It is the one written with ``**``, whatever its name, in the first
    function of the source: the tracked one, since the functions inside it
    come later. A function without one may still receive the keywords as a
    plain dictionary, so there the name ``kwargs`` is looked for.

    Parameters
    ----------
    tree : ast.Module
        The parsed source of one function.

    Returns
    -------
    ast.arg
        The parameter, whose ``arg`` is its name.

    See Also
    --------
    _find_kwargs_keys_from_source : The scan that looks for this name.

    Examples
    --------
    >>> tree = ast.parse("def plot(**options): ...")
    >>> _find_kwargs_parameter(tree).arg
    'options'
    """
    param: ast.arg | None = next(
        (
            node.args.kwarg
            for node in ast.walk(tree)
            if isinstance(
                node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)
            )
        ),
        None,
    )
    return ast.arg(arg="kwargs") if param is None else param


def _find_tested_keys(node: ast.Compare, param: ast.arg) -> ReadKeys:
    """Find the keys that a comparison looks for in the keywords.

    A comparison can be chained: ``name == "key" in kwargs`` compares
    ``name`` with ``"key"``, then ``"key"`` with ``kwargs``. Each pair is
    checked, and a key counts when it is a string literal tested with
    ``in`` or ``not in``. With anything else, as in ``name in kwargs``, the
    key may be any of them.

    Parameters
    ----------
    node : ast.Compare
        The comparison to read.
    param : ast.arg
        The parameter that collects the keywords.

    Returns
    -------
    ReadKeys
        The keys tested by a literal name, and whether any key may be.

    See Also
    --------
    _find_kwargs_keys_from_source : The scan that meets the comparison.

    Examples
    --------
    >>> tree = ast.parse("name == 'a' in options", mode="eval")
    >>> _find_tested_keys(tree.body, ast.arg(arg="options"))
    ReadKeys(names=frozenset({'a'}), every=False)
    """
    keys: set[str] = set()
    every: bool = False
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
                ast.Name(id=param.arg),
            ):
                keys.add(key)
            case _, ast.In() | ast.NotIn(), ast.Name(id=param.arg):
                every = True
            case _:
                pass
    return ReadKeys(frozenset(keys), every)


@functools.cache
def _find_kwargs_keys_from_source(source: str) -> ReadKeys:
    """Find the keys that the source of a function reads from its keywords.

    Every node of the parsed source is visited, and a key counts when it is
    a string literal in ``kwargs["key"]``, the first argument of
    ``kwargs.get``, ``kwargs.pop`` or ``kwargs.setdefault``, or tested with
    ``"key" in kwargs``, where ``kwargs`` stands for the name of the
    function's own parameter. Every key is read by ``kwargs.items``,
    ``kwargs.keys``, ``kwargs.values`` or a loop over ``kwargs``. When the
    key is not a literal, as in ``kwargs[name]``, it may be any of them, so
    every key counts as read. ``del kwargs["key"]`` reads nothing, since it
    throws the value away. The result is cached on the source text, so two
    functions with identical text are read once.

    Parameters
    ----------
    source : str
        The source of one function, which must parse on its own.

    Returns
    -------
    ReadKeys
        The keys read by a literal name, and whether every key is read. It
        cannot be changed, since it is the cached object itself.

    See Also
    --------
    find_kwargs_keys : The same scan, starting from the function itself.

    Examples
    --------
    >>> _find_kwargs_keys_from_source("def f(**kwargs): return kwargs['a']")
    ReadKeys(names=frozenset({'a'}), every=False)
    >>> _find_kwargs_keys_from_source("def f(**kwargs): kwargs.items()")
    ReadKeys(names=frozenset(), every=True)
    """
    tree: ast.Module = ast.parse(source)
    param: ast.arg = _find_kwargs_parameter(tree)
    keys: set[str] = set()
    every: bool = False
    node: ast.AST
    key: str
    tested: ReadKeys
    for node in ast.walk(tree):
        # In a pattern, str(key) matches a string and names it key
        # A name with a dot, as param.arg, is compared and not assigned
        match node:
            case ast.Subscript(
                value=ast.Name(id=param.arg),
                slice=ast.Constant(value=str(key)),
                ctx=ast.Load() | ast.Store(),
            ):
                keys.add(key)
            case ast.Call(
                func=ast.Attribute(
                    value=ast.Name(id=param.arg),
                    attr="get" | "pop" | "setdefault",
                ),
                args=[ast.Constant(value=str(key)), *_],
            ):
                keys.add(key)
            case ast.Compare():
                tested = _find_tested_keys(node, param)
                keys |= tested.names
                every = every or tested.every
            # The literal keys are matched above, so here the key is computed
            case ast.Subscript(value=ast.Name(id=param.arg), ctx=ast.Load()):
                every = True
            case ast.Call(
                func=ast.Attribute(
                    value=ast.Name(id=param.arg),
                    attr="get"
                    | "items"
                    | "keys"
                    | "pop"
                    | "setdefault"
                    | "values",
                )
            ):
                every = True
            case (
                ast.For(iter=ast.Name(id=param.arg))
                | ast.comprehension(iter=ast.Name(id=param.arg))
            ):
                every = True
            case _:
                pass
    return ReadKeys(frozenset(keys), every)


def find_kwargs_keys(func: Callable[..., object]) -> ReadKeys:
    """Find the keys that a function reads from its keywords.

    Fetches the source of the function and hands it to the cached scan. An
    indented source, as that of a method, goes under ``if True:``, so that
    it parses. Removing the indentation instead would fail when a line of a
    docstring has less of it than the function.

    Parameters
    ----------
    func : Callable[..., object]
        The function to read. Its source must be available.

    Returns
    -------
    ReadKeys
        The keys the function reads by a literal name, and whether it reads
        every key.

    Raises
    ------
    OSError
        If the function is a lambda on the same line as another function,
        since the source does not tell which of them it is.

    See Also
    --------
    _find_kwargs_keys_from_source : The cached scan of the source text.

    Examples
    --------
    >>> def plot(**kwargs):
    ...     return kwargs["color"]
    >>> find_kwargs_keys(plot)
    ReadKeys(names=frozenset({'color'}), every=False)
    """
    source: str = inspect.getsource(func)
    name: object = getattr(func, "__name__", None)
    # Python gives the whole line of a lambda, not the lambda alone
    if name == "<lambda>" and (source.count("lambda") > 1 or "def " in source):
        message: str = "the lambda shares its line with another function"
        raise OSError(message)
    # A method arrives indented inside its class, which does not parse alone
    if source[0].isspace():
        source = f"if True:\n{source}"
    return _find_kwargs_keys_from_source(source)
