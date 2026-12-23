# kwarden

[![CI](https://github.com/GiMattia/kwarden/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/GiMattia/kwarden/actions/workflows/ci.yml)
[![Coverage](https://img.shields.io/badge/coverage-100%25-brightgreen)](https://github.com/GiMattia/kwarden/actions/workflows/ci.yml)
[![Documentation](https://readthedocs.org/projects/kwarden/badge/?version=latest)](https://kwarden.readthedocs.io)
[![PyPI](https://img.shields.io/pypi/v/kwarden)](https://pypi.org/project/kwarden/)
[![Typing](https://img.shields.io/badge/typing-typed-blue)](https://typing.python.org)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![Development](https://img.shields.io/badge/development-active-brightgreen)](https://github.com/GiMattia/kwarden/commits/master)

kwarden warns about the `**kwargs` that no function in a call chain reads, such
as a typo:

```pycon
>>> from kwarden import track_kwargs
>>> @track_kwargs
... def plot(**kwargs):
...     return kwargs.get("color", "black")
>>> plot(colour="red")
UnusedKwargWarning: Unused kwargs: {'colour'} in function plot of __main__
'black'
```

The warning also names the file and the line of the call. Without
`@track_kwargs`, the result is the same and nothing says why.

## Installation

```console
$ python -m pip install kwarden
```

kwarden needs Python 3.11 or newer, and has no dependencies. It is still in
alpha and under development.

## Documentation

The guide, the API reference and the known limits are at
<https://kwarden.readthedocs.io>.

## License

BSD 3-Clause, see
[LICENSE](https://github.com/GiMattia/kwarden/blob/master/LICENSE).
