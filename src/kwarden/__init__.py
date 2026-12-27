# Copyright (c) 2026 Giancarlo Mattia
"""Warn about the ``**kwargs`` that no function in a call chain reads."""

from __future__ import annotations

from ._decorator import track_kwargs, tracked_keys
from ._scan import ReadKeys
from ._warning import UnusedKwargWarning

__all__: list[str] = [
    "ReadKeys",
    "UnusedKwargWarning",
    "track_kwargs",
    "tracked_keys",
]

__version__: str = "0.2.0"
