# Copyright (c) 2026 Giancarlo Mattia
"""Test ``track_kwargs`` from the outside, through the warnings it raises.

Each test decorates small functions and calls them: the keys a function
reads, the chain of calls and the line the warning names are all seen
through the public names only.
"""

from __future__ import annotations

import linecache
from typing import TYPE_CHECKING, NoReturn

import pytest

from kwarden import UnusedKwargWarning, track_kwargs

if TYPE_CHECKING:
    from collections.abc import Callable


def test_only_the_unread_key_is_reported() -> None:
    """Pass a key the function reads and one it does not.

    Only the unread key is named, once, with the function and its module.
    A failure means a key read by subscript went unseen, or the message
    no longer says where the key was refused.
    """

    @track_kwargs
    def plot(**kwargs: object) -> object:
        return kwargs["color"]

    with pytest.warns(UnusedKwargWarning, match="colour") as record:
        assert plot(color="red", colour="blue") == "red"
    assert len(record) == 1
    assert str(record[0].message) == (
        f"Unused kwargs: {{'colour'}} in function plot of {__name__}"
    )


@pytest.mark.xfail(
    raises=UnusedKwargWarning,
    strict=True,
    reason="a key read through a variable is not found yet",
)
def test_a_computed_key_is_found() -> None:
    """Read a key through a variable, and get no warning.

    The scan parses the source and never runs it, so it cannot see the key
    yet. A strict pass means it now can, and the mark must go.
    """

    @track_kwargs
    def plot(name: str, **kwargs: object) -> object:
        return kwargs[name]

    assert plot("color", color="red") == "red"


def test_another_objects_kwargs_are_not_read() -> None:
    """Read a key from another object's ``kwargs``, and report the call's.

    Only the function's own ``kwargs`` counts. A failure means a key read
    elsewhere hides an unread key of the call.
    """

    class Holder:
        def __init__(self) -> None:
            super().__init__()
            self.kwargs: dict[str, object] = {"color": "red"}

    @track_kwargs
    def plot(holder: Holder, **kwargs: object) -> object:
        return holder.kwargs["color"], kwargs

    with pytest.warns(UnusedKwargWarning, match="color"):
        assert plot(Holder(), color="blue") == ("red", {"color": "blue"})


def test_a_parameter_name_is_not_unused() -> None:
    """Pass a keyword that names a parameter, and get no warning.

    The keyword is bound to the parameter and never reaches ``kwargs``. A
    failure means every ordinary keyword call is reported as a typo.
    """

    @track_kwargs
    def plot(color: str, **kwargs: object) -> object:
        return color, kwargs

    assert plot(color="red") == ("red", {})


def test_the_arguments_reach_the_function() -> None:
    """Call with a positional, a default, a parameter by keyword and a key.

    The wrapper passes everything through unchanged. A failure means a
    tracked function no longer gets the arguments it was called with.
    """

    @track_kwargs
    def join(first: str, second: str = "b", **kwargs: object) -> str:
        return first + second + str(kwargs["third"])

    assert join("a", third="c") == "abc"
    assert join("a", second="x", third="c") == "axc"


def test_a_chain_warns_once_from_the_outermost_call() -> None:
    """Run a chain of two calls, each reading its own key.

    The inner call's key is not reported, and the warning comes once, from
    the outer call. A failure means each call judges keys meant for the
    other, or the inner call warns too.
    """

    @track_kwargs
    def draw(**kwargs: object) -> object:
        return kwargs["linewidth"]

    @track_kwargs
    def plot(**kwargs: object) -> object:
        return kwargs["color"], draw(**kwargs)

    with pytest.warns(UnusedKwargWarning, match="colour") as record:
        assert plot(color="red", linewidth="thin", colour="blue") == (
            "red",
            "thin",
        )
    assert len(record) == 1
    assert str(record[0].message) == (
        f"Unused kwargs: {{'colour'}} in function plot of {__name__}"
    )


def test_each_call_starts_a_new_chain() -> None:
    """Call cleanly, then with one typo, then with another.

    Each warning names its own call's typo alone. A failure means a record
    was left behind: the next call counted as nested and stayed silent, or
    it reported the keys of the call before.
    """

    @track_kwargs
    def plot(**kwargs: object) -> object:
        return kwargs["color"]

    assert plot(color="red") == "red"
    with pytest.warns(UnusedKwargWarning, match="colour"):
        assert plot(color="red", colour="blue") == "red"
    with pytest.warns(UnusedKwargWarning, match="marker") as record:
        assert plot(color="red", marker="o") == "red"
    assert str(record[0].message) == (
        f"Unused kwargs: {{'marker'}} in function plot of {__name__}"
    )


def test_a_call_that_raises_reports_nothing() -> None:
    """Raise from a tracked call, then warn from the next one.

    The exception is the message, so the first call stays silent. A
    failure of the second call means the exception left the record behind.
    """

    @track_kwargs
    def fail(**kwargs: object) -> NoReturn:
        raise ValueError(kwargs["color"])

    @track_kwargs
    def plot(**kwargs: object) -> object:
        return kwargs["color"]

    with pytest.raises(ValueError, match="red"):
        fail(color="red", colour="blue")
    with pytest.warns(UnusedKwargWarning, match="colour"):
        assert plot(color="red", colour="blue") == "red"


def test_the_tracked_keys_are_the_keys_read() -> None:
    """Read ``__tracked_keys__`` and find the scanned keys only.

    Parameter names are left out: they never reach ``kwargs``. A failure
    means the attribute no longer shows what the scan found.
    """

    @track_kwargs
    def plot(color: str, **kwargs: object) -> object:
        return color, kwargs["marker"]

    keys: object = vars(plot)["__tracked_keys__"]
    assert keys == frozenset({"marker"})


def test_the_keys_are_cached_and_never_written_into() -> None:
    """Track one function twice, and call the first with a typo.

    Both share one cached frozenset of keys, unchanged by the call. A
    failure means the source is scanned again, or a call changed the keys
    of every function with the same source.
    """

    def plot(**kwargs: object) -> object:
        return kwargs["color"]

    first: Callable[..., object] = track_kwargs(plot)
    second: Callable[..., object] = track_kwargs(plot)
    with pytest.warns(UnusedKwargWarning, match="colour"):
        assert first(color="red", colour="blue") == "red"
    first_keys: object = vars(first)["__tracked_keys__"]
    second_keys: object = vars(second)["__tracked_keys__"]
    assert second_keys is first_keys
    assert first_keys == frozenset({"color"})


def test_a_method_is_read_at_its_indentation() -> None:
    """Track a method, whose source is indented inside its class.

    A failure means indented source no longer parses, so no method can be
    tracked.
    """

    class Plotter:
        @track_kwargs
        def plot(self, **kwargs: object) -> tuple[object, object]:
            return self, kwargs["color"]

    plotter: Plotter = Plotter()
    with pytest.warns(UnusedKwargWarning, match="colour"):
        assert plotter.plot(color="red", colour="blue") == (plotter, "red")


def test_the_warning_names_the_users_line() -> None:
    """Warn, and find this file and the line of the call named.

    A failure means the warning points inside kwarden instead of at the
    code that made the call.
    """

    @track_kwargs
    def plot(**kwargs: object) -> object:
        return kwargs["color"]

    with pytest.warns(UnusedKwargWarning, match="colour") as record:
        assert plot(color="red", colour="blue") == "red"
    assert record[0].filename == __file__
    assert "colour=" in linecache.getline(__file__, record[0].lineno)
