# Changelog

## 0.3.0 (not released yet)

- The `**` parameter can have any name, such as `**options`
- No more false warnings with `kwargs[name]`, `kwargs.items()` and loops
- `del kwargs["color"]` no longer counts as reading `color`
- `tracked_keys(func)` shows the keys a function reads
- No more crashes with lambdas, `functools.partial`, classes and functions
  without a source
- `plot(kwargs=options)`, with the `**` forgotten, is reported
- Fixed an `IndentationError` when decorating some methods

## 0.2.0 (2026-12-23)

The first working version of kwarden (0.1.0 only reserved the name).

- `@track_kwargs` warns about the `**kwargs` that no function in a call chain
  reads
- `extra_keys`: keys that always count as read
- `switch_keys`: keys that count only when another keyword is given
- `category` and `package`: your library's own warning, pointing at your
  user's line
- Tracked functions keep their signature, types and docstring
- Python 3.11 to 3.15, no dependencies
