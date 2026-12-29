# Copyright (c) 2026 Giancarlo Mattia
"""Test ``track_kwargs`` from the outside, through the warnings it raises.

Each test decorates small functions and calls them: the keys a function
reads, the chain of calls and the line the warning names are all seen
through the public names only.
"""

from __future__ import annotations

import functools
import linecache
import math
import pydoc
from typing import TYPE_CHECKING, NoReturn, Protocol

import pytest

from kwarden import ReadKeys, UnusedKwargWarning, track_kwargs, tracked_keys

from . import fakelib

if TYPE_CHECKING:
    from collections.abc import Callable


# A lambda has no annotations, so its type comes from the variable that
# holds it, or from _typed where there is no variable
class _Reader(Protocol):
    def __call__(self, **kwargs: object) -> object: ...


def _typed(func: _Reader) -> _Reader:
    return func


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


def test_get_pop_and_setdefault_are_read() -> None:
    """Read keys with ``get``, ``pop`` and ``setdefault``, and pass a typo.

    Each names its key in the first argument, with or without a default.
    A failure means one of these forms went unseen, and its key is
    reported as unused.
    """

    @track_kwargs
    def plot(**kwargs: object) -> list[object]:
        return [
            kwargs.get("color"),
            kwargs.get("marker", "o"),
            kwargs.pop("label"),
            kwargs.pop("alpha", None),
            kwargs.setdefault("zorder", "1"),
        ]

    with pytest.warns(UnusedKwargWarning, match="colour") as record:
        assert plot(
            color="red",
            marker="x",
            label="a",
            alpha="0.5",
            zorder="2",
            colour="blue",
        ) == ["red", "x", "a", "0.5", "2"]
    assert str(record[0].message) == (
        f"Unused kwargs: {{'colour'}} in function plot of {__name__}"
    )


def test_a_membership_test_reads_the_key() -> None:
    """Test for keys with ``in`` and ``not in``, and pass a typo.

    Asking whether a key was given is a use of it. A failure means one of
    the two forms went unseen, and its key is reported as unused.
    """

    @track_kwargs
    def plot(**kwargs: object) -> tuple[bool, bool]:
        return "color" in kwargs, "marker" not in kwargs

    with pytest.warns(UnusedKwargWarning, match="colour") as record:
        assert plot(color="red", marker="o", colour="blue") == (True, False)
    assert str(record[0].message) == (
        f"Unused kwargs: {{'colour'}} in function plot of {__name__}"
    )


def test_a_chained_membership_test_reads_the_key() -> None:
    """Test for a key at the end of a chained comparison, and pass a typo.

    Python compares each neighboring pair, so the key next to ``kwargs`` is
    the one tested. A failure means only the start of the chain is read.
    """

    @track_kwargs
    def plot(name: str, **kwargs: object) -> bool:
        return name == "marker" in kwargs

    with pytest.warns(UnusedKwargWarning, match="colour") as record:
        assert plot("marker", marker="o", colour="blue")
    assert str(record[0].message) == (
        f"Unused kwargs: {{'colour'}} in function plot of {__name__}"
    )


def test_the_parameter_can_have_any_name() -> None:
    """Collect the keywords in ``**options``, and pass a typo.

    A failure means only a parameter called ``kwargs`` is looked for, or
    another name silences every key.
    """

    @track_kwargs
    def plot(**options: object) -> object:
        return options["color"]

    with pytest.warns(UnusedKwargWarning, match="colour") as record:
        assert plot(color="red", colour="blue") == "red"
    assert str(record[0].message) == (
        f"Unused kwargs: {{'colour'}} in function plot of {__name__}"
    )


def test_a_dictionary_called_kwargs_is_read() -> None:
    """Hand the keywords to a function as a plain dictionary.

    The inner function has no ``**``, so its ``kwargs`` is found by name. A
    failure means the keys it reads are reported as unused.
    """

    @track_kwargs
    def draw(kwargs: dict[str, object]) -> object:
        return kwargs["color"]

    @track_kwargs
    def plot(**kwargs: object) -> object:
        return draw(kwargs)

    with pytest.warns(UnusedKwargWarning, match="colour") as record:
        assert plot(color="red", colour="blue") == "red"
    assert str(record[0].message) == (
        f"Unused kwargs: {{'colour'}} in function plot of {__name__}"
    )


def test_a_computed_key_is_found() -> None:
    """Read a key through a variable, and get no warning.

    The source does not name the key, so every key of the call counts as
    read. A failure means correct code is reported.
    """

    @track_kwargs
    def plot(name: str, **kwargs: object) -> object:
        return kwargs[name]

    assert plot("color", color="red") == "red"


def test_get_with_a_computed_key_reads_every_key() -> None:
    """Read a key through a variable with ``get``, and get no warning.

    A failure means only ``kwargs[name]`` is seen, and not the methods that
    read one key.
    """

    @track_kwargs
    def plot(name: str, **kwargs: object) -> object:
        return kwargs.get(name)

    assert plot("color", color="red") == "red"


def test_a_computed_membership_test_reads_every_key() -> None:
    """Test for a key held in a variable, and get no warning.

    A failure means ``in`` counts only with a key written in the source.
    """

    @track_kwargs
    def plot(name: str, **kwargs: object) -> bool:
        return name in kwargs

    assert plot("color", color="red")


def test_reading_all_of_kwargs_reads_every_key() -> None:
    """Loop over ``kwargs.items()``, and get no warning.

    The loop reads every key and names none. A failure means correct code
    is reported.
    """

    @track_kwargs
    def plot(**kwargs: object) -> list[str]:
        return [f"{key}={value}" for key, value in kwargs.items()]

    assert plot(color="red") == ["color=red"]


def test_a_loop_reads_every_key() -> None:
    """Loop over ``kwargs`` itself, and get no warning.

    A failure means only a loop that calls ``items``, ``keys`` or
    ``values`` is seen.
    """

    @track_kwargs
    def plot(**kwargs: object) -> str:
        names: str = ""
        key: str
        for key in kwargs:
            names += key
        return names

    assert plot(color="red", marker="o") == "colormarker"


def test_a_comprehension_reads_every_key() -> None:
    """Loop over ``kwargs`` in a comprehension, and get no warning.

    A failure means only a ``for`` statement is seen as a loop.
    """

    @track_kwargs
    def plot(**kwargs: object) -> list[str]:
        return [key.upper() for key in kwargs]

    assert plot(color="red") == ["COLOR"]


def test_only_the_keys_given_to_that_call_are_read() -> None:
    """Give one key to a function that reads any, and a typo to its caller.

    The typo never reaches ``pick``, which cannot have read it. A failure
    means one function that reads any key silences the whole chain.
    """

    @track_kwargs
    def pick(name: str, **kwargs: object) -> object:
        return kwargs[name]

    @track_kwargs
    def plot(**kwargs: object) -> object:
        return pick("color", color=kwargs["color"])

    with pytest.warns(UnusedKwargWarning, match="colour") as record:
        assert plot(color="red", colour="blue") == "red"
    assert str(record[0].message) == (
        f"Unused kwargs: {{'colour'}} in function plot of {__name__}"
    )


def test_a_written_key_is_read() -> None:
    """Replace the value of a key, and get no warning.

    A function that writes a key knows its name, so it is no typo. A
    failure means only reading the value counts.
    """

    @track_kwargs
    def plot(**kwargs: object) -> object:
        kwargs["color"] = "red"
        return kwargs

    assert plot(color="blue") == {"color": "red"}


def test_a_deleted_key_is_not_read() -> None:
    """Delete a key that nothing reads, and report it.

    Its value is thrown away. A failure means ``del`` counts as reading the
    key, and nobody is told.
    """

    @track_kwargs
    def plot(**kwargs: object) -> object:
        del kwargs["color"]
        return kwargs

    with pytest.warns(UnusedKwargWarning, match="color") as record:
        assert plot(color="red") == {}
    assert str(record[0].message) == (
        f"Unused kwargs: {{'color'}} in function plot of {__name__}"
    )


def test_a_key_tested_and_deleted_is_read() -> None:
    """Test for a key, delete it, and get no warning.

    The test is a use of the key. A failure means ``del`` hides the other
    places where the function reads it.
    """

    @track_kwargs
    def plot(**kwargs: object) -> bool:
        found: bool = "color" in kwargs
        del kwargs["color"]
        return found

    assert plot(color="red")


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
        return (
            holder.kwargs["color"],
            holder.kwargs.get("color"),
            "color" in holder.kwargs,
            kwargs,
        )

    with pytest.warns(UnusedKwargWarning, match="color"):
        assert plot(Holder(), color="blue") == (
            "red",
            "red",
            True,
            {"color": "blue"},
        )


def test_another_mapping_is_not_read() -> None:
    """Read a key from another dictionary, and report the call's.

    A failure means a key read from any dictionary hides an unread key of
    the call.
    """

    @track_kwargs
    def plot(options: dict[str, object], **kwargs: object) -> object:
        return (
            options["color"],
            options.get("color"),
            "color" in options,
            kwargs,
        )

    with pytest.warns(UnusedKwargWarning, match="color"):
        assert plot({"color": "red"}, color="blue") == (
            "red",
            "red",
            True,
            {"color": "blue"},
        )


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


def test_help_shows_the_function_unchanged() -> None:
    """Compare what ``help`` shows of a function before and after tracking.

    It shows the name, the module, the signature and the docstring. A
    failure means the documentation of a library shows the wrapper instead
    of its functions.
    """

    def plot(color: str, **kwargs: object) -> None:
        """Draw a line."""

    tracked: Callable[..., object] = track_kwargs(plot)
    assert pydoc.render_doc(tracked) == pydoc.render_doc(plot)
    assert "Draw a line." in pydoc.render_doc(tracked)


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
    """Ask for the tracked keys, and find the scanned ones only.

    Parameter names are left out: they never reach ``kwargs``. A failure
    means ``tracked_keys`` no longer shows what the scan found.
    """

    @track_kwargs
    def plot(color: str, **kwargs: object) -> object:
        return color, kwargs["marker"]

    assert tracked_keys(plot) == ReadKeys(frozenset({"marker"}), every=False)


def test_a_function_that_is_not_tracked_is_read_too() -> None:
    """Ask for the keys of a function without the decorator.

    It reads one key by name, and then all of them. A failure means a
    library has to decorate a function to see its keys, or one of the two
    ways of reading is not shown.
    """

    def plot(**kwargs: object) -> object:
        return kwargs["color"], list(kwargs.values())

    assert tracked_keys(plot) == ReadKeys(frozenset({"color"}), every=True)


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
    first_keys: frozenset[str] = tracked_keys(first).names
    second_keys: frozenset[str] = tracked_keys(second).names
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


def test_a_line_at_the_margin_is_read() -> None:
    """Track a method with a string that has a line at the margin.

    The line has less indentation than the method. A failure means such a
    method raises ``IndentationError`` when it is decorated.
    """

    class Plotter:
        @track_kwargs
        def plot(self, **kwargs: object) -> tuple[object, str]:
            return (
                self,
                f"""
{kwargs["color"]}
""",
            )

    plotter: Plotter = Plotter()
    with pytest.warns(UnusedKwargWarning, match="colour"):
        assert plotter.plot(color="red", colour="blue") == (plotter, "\nred\n")


def test_a_function_without_a_source_reads_every_key() -> None:
    """Track a function whose file is gone, bare and with ``extra_keys``.

    The keys it reads are not known, so none is reported. A failure means
    a library shipped without its source crashes, or a key it reads is
    reported as unused.
    """

    def plot(**kwargs: object) -> object:
        return kwargs["color"]

    plot.__code__ = plot.__code__.replace(co_filename="gone.py")
    bare: Callable[..., object] = track_kwargs(plot)
    extended: Callable[..., object] = track_kwargs(extra_keys={"size"})(plot)
    assert bare(color="red") == "red"
    assert extended(color="red") == "red"


def test_a_lambda_in_a_dictionary_is_tracked() -> None:
    """Track a lambda written as the value of a dictionary.

    Its line does not parse alone, so its keys are not known. A failure
    means the dictionary raises ``SyntaxError`` when it is created.
    """
    tools: dict[str, _Reader] = {
        "line": track_kwargs(lambda **kwargs: kwargs["color"]),
    }
    assert tools["line"](color="red") == "red"


def test_two_lambdas_on_a_line_are_not_mixed() -> None:
    """Track two lambdas on one line, and call the second.

    Python gives the whole line as the source of each. A failure means the
    second is given the keys of the first, and its own is reported.
    """
    pair: list[_Reader]
    pair = [track_kwargs(lambda **a: a["x"]), track_kwargs(lambda **b: b["y"])]
    assert pair[1](y=1) == 1


def test_a_lambda_beside_a_function_is_not_mixed_with_it() -> None:
    """Write the function of a switch keyword as a lambda, on its line.

    The source of the lambda goes on to the end of ``plot``. A failure
    means the keys of ``plot`` are taken for its own, and ``frame`` is
    reported.
    """

    @track_kwargs(switch_keys={"legpos": _typed(lambda **kw: kw["frame"])})
    def plot(**kwargs: object) -> object:
        return kwargs["legpos"]

    assert plot(legpos="top", frame="on") == "top"


def test_what_is_not_a_plain_function_still_works() -> None:
    """Track a partial, an object with ``__call__`` and a C function.

    None of them has a source, so no key is reported. A failure means one
    of them raises ``TypeError`` when it is decorated.
    """

    def plot(size: int = 1, **kwargs: object) -> object:
        return size, kwargs["color"]

    class Plotter:
        def __call__(self, **kwargs: object) -> object:
            return self, kwargs["color"]

    plotter: Plotter = Plotter()
    big: Callable[..., object] = functools.partial(plot, size=2)
    assert track_kwargs(big)(color="red") == (2, "red")
    assert track_kwargs(plotter)(color="red") == (plotter, "red")
    assert track_kwargs(math.isclose)(1, 2, rel_tol=1)


def test_a_class_is_given_back() -> None:
    """Track a class, and get the class itself.

    A failure means it becomes a function, so ``isinstance`` and its
    subclasses raise ``TypeError``.
    """

    class Line:
        pass

    assert track_kwargs(Line) is Line


def test_static_and_class_methods_are_given_back() -> None:
    """Write the decorator above ``@staticmethod`` and ``@classmethod``.

    A failure means one of them raises ``TypeError`` when it is called from
    an object of the class.
    """

    class Line:
        @track_kwargs
        @staticmethod
        def draw(**kwargs: object) -> object:
            return kwargs["color"]

        @track_kwargs
        @classmethod
        def scale(cls, **kwargs: object) -> object:
            return cls, kwargs["size"]

    assert Line().draw(color="red") == "red"
    assert Line().scale(size=2) == (Line, 2)


def test_a_type_that_does_not_exist_is_not_looked_up(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Track a function whose annotations raise ``NameError``.

    Since Python 3.14 a type imported only for the type checkers does this
    when it is looked up. A failure means kwarden asks for the types, and
    the function cannot be decorated.
    """

    def plot(**kwargs: object) -> object:
        return kwargs["color"]

    def fail(_: int) -> NoReturn:
        raise NameError

    monkeypatch.setattr(plot, "__annotate__", fail, raising=False)
    assert track_kwargs(plot)(color="red") == "red"


def test_a_forgotten_unpacking_is_reported() -> None:
    """Give ``kwargs=`` instead of ``**``, and get a warning.

    Python puts a key called ``kwargs`` in the keywords, and nothing reads
    it. A failure means it is taken for a parameter.
    """

    @track_kwargs
    def plot(**kwargs: object) -> object:
        return kwargs.get("color")

    with pytest.warns(UnusedKwargWarning) as record:
        assert plot(kwargs={"color": "red"}) is None
    assert str(record[0].message) == (
        f"Unused kwargs: {{'kwargs'}} in function plot of {__name__}"
    )


def test_a_positional_only_name_is_reported() -> None:
    """Give by name a parameter that can only be given by position.

    Python puts it in ``kwargs``, where nothing reads it, while ``size`` is
    a real parameter. A failure means ``data`` is taken for one, or
    ``size`` is not.
    """

    @track_kwargs
    def plot(data: int, /, *, size: int, **kwargs: object) -> object:
        return data, size, kwargs

    with pytest.warns(UnusedKwargWarning) as record:
        assert plot(1, size=3, data=2) == (1, 3, {"data": 2})
    assert str(record[0].message) == (
        f"Unused kwargs: {{'data'}} in function plot of {__name__}"
    )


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


def test_an_extra_key_is_not_reported() -> None:
    """Name a key in ``extra_keys``, and pass it with a typo.

    The source names neither, and only the typo is reported. A failure
    means the option is ignored, or it silences every key.
    """

    @track_kwargs(extra_keys={"color"})
    def plot(name: str, **kwargs: object) -> object:
        return kwargs[name]

    with pytest.warns(UnusedKwargWarning, match="colour") as record:
        assert plot("color", color="red", colour="blue") == "red"
    assert str(record[0].message) == (
        f"Unused kwargs: {{'colour'}} in function plot of {__name__}"
    )


def test_empty_parentheses_work_like_the_bare_form() -> None:
    """Decorate with ``@track_kwargs()``, and pass a typo.

    A failure means the decorator called without options no longer tracks
    the function as the bare one does.
    """

    @track_kwargs()
    def plot(**kwargs: object) -> object:
        return kwargs["color"]

    with pytest.warns(UnusedKwargWarning, match="colour") as record:
        assert plot(color="red", colour="blue") == "red"
    assert str(record[0].message) == (
        f"Unused kwargs: {{'colour'}} in function plot of {__name__}"
    )


def test_a_given_switch_reads_the_keys_of_its_function() -> None:
    """Give a switch keyword with the keys of its function, and a typo.

    The key ``legend`` reads and the name of its parameter count as read,
    even with the switch set to None, and only the typo is reported. A
    failure means one of the two is reported, the value of the switch
    matters, or the switch silences every key.
    """

    def legend(size: int = 1, **kwargs: object) -> object:
        return size, kwargs["frame"]

    @track_kwargs(switch_keys={"legpos": legend})
    def plot(**kwargs: object) -> object:
        return kwargs["legpos"]

    with pytest.warns(UnusedKwargWarning, match="colour") as record:
        assert plot(legpos=None, size=2, frame="on", colour="blue") is None
    assert str(record[0].message) == (
        f"Unused kwargs: {{'colour'}} in function plot of {__name__}"
    )


def test_a_switch_that_is_not_given_reads_nothing() -> None:
    """Pass the keys of a switched function without its keyword.

    Nothing uses them, so each is reported. A failure means the keys of
    ``legend`` count as read in every call.
    """

    def legend(size: int = 1, **kwargs: object) -> object:
        return size, kwargs["frame"]

    @track_kwargs(switch_keys={"legpos": legend})
    def plot(**kwargs: object) -> object:
        return kwargs.get("legpos")

    with pytest.warns(UnusedKwargWarning, match="frame"):
        assert plot(frame="on") is None
    with pytest.warns(UnusedKwargWarning, match="size"):
        assert plot(size=2) is None


def test_a_switched_function_can_read_every_key() -> None:
    """Switch on a function that loops over its keywords, with no warning.

    A failure means the loop of ``legend`` is ignored, and its keys are
    reported as unused.
    """

    def legend(**kwargs: object) -> list[str]:
        return [f"{key}={value}" for key, value in kwargs.items()]

    @track_kwargs(switch_keys={"legpos": legend})
    def plot(**kwargs: object) -> object:
        return kwargs["legpos"]

    assert plot(legpos="top", frame="on") == "top"


def test_a_class_can_be_switched_on() -> None:
    """Give a class as the function of a switch keyword.

    The key that ``__init__`` reads and the name of its parameter count as
    read. A class without ``__init__`` takes no keywords, so they are
    reported. A failure means one of the two classes is not read.
    """

    class Legend:
        def __init__(self, size: int = 1, **kwargs: object) -> None:
            super().__init__()
            self.look: object = size, kwargs["frame"]

    class Grid:
        pass

    @track_kwargs(switch_keys={"legpos": Legend, "grid": Grid})
    def plot(**kwargs: object) -> object:
        return kwargs.get("legpos"), kwargs.get("grid")

    assert plot(legpos="top", size=2, frame="on") == ("top", None)
    with pytest.warns(UnusedKwargWarning, match="size"):
        assert plot(grid="on", size=2) == (None, "on")


def test_a_switch_works_inside_a_chain() -> None:
    """Give the switch keyword of an inner call, and pass a typo.

    The keys of ``legend`` count as read for the whole chain. A failure
    means only the outermost call looks at its switch keywords.
    """

    def legend(**kwargs: object) -> object:
        return kwargs["frame"]

    @track_kwargs(switch_keys={"legpos": legend})
    def draw(**kwargs: object) -> object:
        return kwargs["legpos"]

    @track_kwargs
    def plot(**kwargs: object) -> object:
        return kwargs["color"], draw(**kwargs)

    with pytest.warns(UnusedKwargWarning, match="colour") as record:
        assert plot(color="red", legpos="top", frame="on", colour="blue") == (
            "red",
            "top",
        )
    assert str(record[0].message) == (
        f"Unused kwargs: {{'colour'}} in function plot of {__name__}"
    )


def test_a_switched_function_is_never_called() -> None:
    """Switch on a function that raises, and get every argument back.

    Only the keys of ``legend`` matter to the decorator. A failure means
    it is run, or the switch changes what ``plot`` receives.
    """

    def legend(size: int = 1) -> NoReturn:
        raise ValueError(size)

    @track_kwargs(switch_keys={"legpos": legend})
    def plot(name: str, **kwargs: object) -> object:
        return name, kwargs["legpos"], kwargs

    assert plot("a", legpos="top", size=2) == (
        "a",
        "top",
        {"legpos": "top", "size": 2},
    )


def test_the_tracked_keys_include_the_extra_keys() -> None:
    """Track one function with ``extra_keys``, then without.

    The first has the scanned key and the extra one, the second the scanned
    key alone. A failure means ``tracked_keys`` hides a key that counts as
    read, or the extra key was written into the cache.
    """

    def plot(**kwargs: object) -> object:
        return kwargs["marker"]

    extended: Callable[..., object] = track_kwargs(extra_keys={"color"})(plot)
    bare: Callable[..., object] = track_kwargs(plot)
    assert tracked_keys(extended).names == frozenset({"marker", "color"})
    assert tracked_keys(bare).names == frozenset({"marker"})


def test_the_extra_keys_of_a_method_are_found() -> None:
    """Ask for the keys of a method, from an object of its class.

    A failure means its ``extra_keys`` are lost, and the method seems to
    read any key.
    """

    class Plotter:
        @track_kwargs(extra_keys={"color"})
        def plot(self, name: str, **kwargs: object) -> tuple[object, object]:
            return self, kwargs[name]

    assert tracked_keys(Plotter().plot) == ReadKeys(
        frozenset({"color"}), every=False
    )


def test_a_function_tracked_twice_keeps_its_keys() -> None:
    """Track a function again, bare and with other ``extra_keys``.

    The extra keys of both count, and a typo is still reported. A failure
    means the second ``track_kwargs`` forgets the keys of the first.
    """

    @track_kwargs(extra_keys={"color"})
    def plot(name: str, **kwargs: object) -> object:
        return kwargs[name]

    again: Callable[..., object] = track_kwargs(plot)
    extended: Callable[..., object] = track_kwargs(extra_keys={"size"})(plot)
    assert tracked_keys(extended).names == frozenset({"color", "size"})
    with pytest.warns(UnusedKwargWarning, match="colour"):
        assert again("color", color="red", colour="blue") == "red"


def test_a_string_as_extra_keys_is_refused() -> None:
    """Give a string as ``extra_keys``, and get a ``TypeError``.

    A string is a sequence of letters and not a set of keys. A failure
    means each letter counts as a key, and ``left`` itself does not.
    """

    def plot(**kwargs: object) -> object:
        return kwargs["color"]

    with pytest.raises(TypeError, match="unsupported operand"):
        _: object = track_kwargs(extra_keys="left")(plot)  # pyright: ignore[reportArgumentType]  # pyrefly: ignore[no-matching-overload]  # ty: ignore[invalid-argument-type]


def test_the_category_is_the_class_of_the_warning() -> None:
    """Give a subclass of ``UnusedKwargWarning``, and pass a typo.

    A failure means the subclass is ignored, and the users of a library
    cannot filter its warnings alone.
    """

    class LibraryWarning(UnusedKwargWarning):
        pass

    @track_kwargs(category=LibraryWarning)
    def plot(**kwargs: object) -> object:
        return kwargs["color"]

    with pytest.warns(LibraryWarning, match="colour"):
        assert plot(color="red", colour="blue") == "red"


def test_without_package_the_librarys_line_is_named() -> None:
    """Call through a library without ``package``, and find its line named.

    The library is never guessed, so its call is the first outside kwarden.
    A failure means lines are skipped that nobody asked to skip.
    """

    @track_kwargs
    def plot(**kwargs: object) -> object:
        return kwargs["color"]

    with pytest.warns(UnusedKwargWarning, match="colour") as record:
        assert fakelib.call(plot, color="red", colour="blue") == "red"
    assert record[0].filename == fakelib.__file__
    assert "func(**kwargs)" in linecache.getline(
        record[0].filename, record[0].lineno
    )


def test_with_package_the_users_line_is_named() -> None:
    """Call through a library given as ``package``, and find this file named.

    A failure means the warning points inside the library, at a line its
    user did not write.
    """

    @track_kwargs(package=fakelib.__name__)
    def plot(**kwargs: object) -> object:
        return kwargs["color"]

    with pytest.warns(UnusedKwargWarning, match="colour") as record:
        assert fakelib.call(plot, color="red", colour="blue") == "red"
    assert record[0].filename == __file__
    assert "colour=" in linecache.getline(__file__, record[0].lineno)


def test_a_package_with_a_similar_name_is_not_skipped() -> None:
    """Give the start of the library's name as ``package``.

    It names another package, so the library's line is the one named. A
    failure means ``mylib`` also skips the lines of ``mylib2``.
    """

    @track_kwargs(package=fakelib.__name__.removesuffix("lib"))
    def plot(**kwargs: object) -> object:
        return kwargs["color"]

    with pytest.warns(UnusedKwargWarning, match="colour") as record:
        assert fakelib.call(plot, color="red", colour="blue") == "red"
    assert record[0].filename == fakelib.__file__


def test_one_decorator_tracks_many_functions() -> None:
    """Keep the decorator that the options give, and use it twice.

    The option holds for both functions, while each reads its own key. A
    failure means the keys of one count for the other, or a library cannot
    set its options once.
    """
    track: Callable[[Callable[..., object]], Callable[..., object]] = (
        track_kwargs(extra_keys={"label"})
    )

    @track
    def plot(**kwargs: object) -> object:
        return kwargs["color"]

    @track
    def scatter(**kwargs: object) -> object:
        return kwargs["marker"]

    assert plot(color="red", label="a") == "red"
    with pytest.warns(UnusedKwargWarning, match="color") as record:
        assert scatter(marker="o", label="b", color="red") == "o"
    assert str(record[0].message) == (
        f"Unused kwargs: {{'color'}} in function scatter of {__name__}"
    )


# Keep it last: only at the end of the file does the string never close
def test_a_lambda_after_a_long_string_is_tracked() -> None:
    """Track a lambda on the line where a string of two lines ends.

    Its source starts at that line, where the end of the string looks like
    the start of another. A failure means it raises ``TokenError``.
    """
    text: str = """
""".join(["a", str(track_kwargs(_typed(lambda **kw: kw["x"]))(x="b"))])
    assert text == "a\nb"
