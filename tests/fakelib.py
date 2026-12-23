# Copyright (c) 2026 Giancarlo Mattia
"""Stand for a library that calls tracked functions from its own lines."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable


def call(func: Callable[..., object], **kwargs: object) -> object:
    """Call a function from this file, as a library does with its own.

    Parameters
    ----------
    func : Callable[..., object]
        The function to call.
    **kwargs : object
        The keywords to give it.

    Returns
    -------
    object
        What the function returns.
    """
    return func(**kwargs)
