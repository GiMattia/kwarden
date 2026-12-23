# Copyright (c) 2026 Giancarlo Mattia
"""Add the output of the checks, piped in by pre-commit, to ``report.txt``."""

from __future__ import annotations

import sys
from datetime import UTC, datetime
from pathlib import Path

# In the root of the repository, where pre-commit runs its hooks
_REPORT: Path = Path("report.txt")


def main() -> None:
    """Write the newest report first and print one line per check.

    The earlier reports stay below the new one. Nothing here fails when a
    check does, so the commit always goes through.
    """
    output: str = str(sys.stdin.read())
    results: list[str] = [
        line
        for line in output.splitlines()
        if line.endswith(("Passed", "Failed", "Skipped"))
    ]
    passed: int = sum(line.endswith("Passed") for line in results)
    summary: str = f"{passed} of {len(results)} checks passed"
    now: datetime = datetime.now(tz=UTC).astimezone()
    title: str = f"{now:%Y-%m-%d %H:%M}: {summary}"
    history: str = (
        _REPORT.read_text(encoding="utf-8") if _REPORT.exists() else ""
    )

    _ = _REPORT.write_text(
        f"{title}\n\n{output}\n\n{history}",
        encoding="utf-8",
    )
    _ = sys.stdout.write("\n".join([*results, f"{summary}, see {_REPORT}\n"]))


if __name__ == "__main__":
    main()
