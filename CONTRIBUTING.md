# Contributing

## Scope

kwarden is only about `**kwargs`: it finds the keys that no function reads, such
as a typo. It is made for libraries that pass `**kwargs` from one function to
another, and it works next to ruff, pydoclint and the type checkers.

## Hard rules

- **No dependencies.** kwarden is pure Python, small and fast, and needs no
  other package to run.
- **Never run the source.** It is parsed, and nothing in it is executed.
- **As few false warnings as possible.** When a function may read any key,
  kwarden stays silent. The cases left are in the
  [known limits](https://kwarden.readthedocs.io/en/latest/limits.html).
- **Python 3.11 to 3.15.** Every check passes on every version.
- **100% coverage**, branches included. The tests use only the public names.
- **pyright, pyrefly and ty in their strictest mode**, and ruff, pydoclint and
  numpydoc clean. Fix the code instead of adding an ignore comment.
- **Small changes.** One thing at a time, so that every line can be read.

## Use of AI

The use of AI (for example, LLMs) is allowed if used responsibly.

Every contributor remains responsible for what they submit: all generated code
and text must be reviewed by a human before being published.

This also applies to communication (issues, pull requests, and emails).
AI-assisted translation is acceptable, but please make sure the final text
matches your intent.

To keep kwarden maintainable, autonomous agents must not contribute without
human supervision.
