# Copyright (c) 2026 Giancarlo Mattia
"""Configure Sphinx, which builds the documentation of kwarden."""

from __future__ import annotations

import kwarden

project: str = "kwarden"
author: str = "Giancarlo Mattia"
project_copyright: str = "2026 Giancarlo Mattia"
release: str = kwarden.__version__

extensions: list[str] = [
    "myst_parser",
    "numpydoc",
    "sphinx.ext.autodoc",
    "sphinx.ext.intersphinx",
]
intersphinx_mapping: dict[str, tuple[str, None]] = {
    "python": ("https://docs.python.org/3", None)
}

# A link to nothing is a warning, and the build fails on warnings
nitpicky: bool = True
# The type variables of track_kwargs have no page to link to
nitpick_ignore: list[tuple[str, str]] = [("py:class", "P"), ("py:class", "R")]

numpydoc_validation_checks: set[str] = {"all"}
# The warning only inherits its methods, from Python's own exceptions
numpydoc_show_class_members: bool = False

html_theme: str = "pydata_sphinx_theme"
