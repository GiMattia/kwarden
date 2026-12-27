# Copyright (c) 2026 Giancarlo Mattia
"""Test which names kwarden offers, so none comes or goes unnoticed."""

from __future__ import annotations

import kwarden


def test_the_public_names_are_the_tested_ones() -> None:
    """Compare ``__all__`` with the names these tests cover.

    A failure means a name was added, and needs its tests before it goes in
    this list, or one was removed that users may rely on.
    """
    assert kwarden.__all__ == [
        "ReadKeys",
        "UnusedKwargWarning",
        "track_kwargs",
        "tracked_keys",
    ]


def test_no_other_name_looks_public() -> None:
    """Find no name without an underscore outside ``__all__``.

    Only ``annotations`` is let through: it comes from the ``__future__``
    import that every file has. A failure means a name can be imported from
    kwarden that was never meant to be public.
    """
    names: set[str] = {name for name in vars(kwarden) if name[0] != "_"}
    assert names - {"annotations"} == set(kwarden.__all__)
