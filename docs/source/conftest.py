# Copyright (c) 2026 Giancarlo Mattia
"""Let pytest see the warnings in the examples of the pages."""

from __future__ import annotations

import sys
import warnings

import pytest


@pytest.fixture
def print_warnings(monkeypatch: pytest.MonkeyPatch) -> None:
    """Print each warning in the output of its example.

    A page asks for it in a comment. Python prints warnings to the standard
    error, which the examples do not compare. A failure means a page shows
    a warning that kwarden no longer gives, or misses one that it does.

    Parameters
    ----------
    monkeypatch : pytest.MonkeyPatch
        Puts Python's own function back after the page.
    """

    def show(
        message: Warning | str, category: type[Warning], *_place: object
    ) -> None:
        _ = sys.stdout.write(f"{category.__name__}: {message}\n")

    warnings.simplefilter("always")
    monkeypatch.setattr(warnings, "showwarning", show)
