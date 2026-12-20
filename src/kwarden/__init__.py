# Copyright (c) 2026 Giancarlo Mattia
"""Warn about the ``**kwargs`` that no function in a call chain reads."""

from __future__ import annotations

from ._decorator import track_kwargs
from ._warning import UnusedKwargWarning

__all__: list[str] = ["UnusedKwargWarning", "track_kwargs"]

__version__: str = "0.2.0"
