#!/usr/bin/env python3
"""Print the installed plotting packages whose versions differ from analysis/requirements-figures.txt.

Usage: python analysis/check_figure_pins.py [analysis/requirements-figures.txt]
Prints nothing when every pin matches, otherwise one "name installed (pinned X)" entry per mismatch,
separated by "; ". scripts/reproduce_cpu.sh compares figure bytes only when the output is empty,
because matplotlib, fontTools (font subsetting) and Pillow (PNG encoding) all change the bytes.
"""
from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version as installed_version
from pathlib import Path
import sys
from typing import Callable

DEFAULT = Path(__file__).resolve().parent / "requirements-figures.txt"


def pins(requirements: Path) -> dict[str, str]:
    """``name -> version`` for every ``name==version`` line; comments and blank lines are ignored."""
    result = {}
    for raw in requirements.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if "==" not in line:
            raise ValueError(f"{requirements.name}: expected an exact pin, got {raw!r}")
        name, pinned = (part.strip() for part in line.split("==", 1))
        result[name] = pinned
    return result


def mismatches(requirements: Path, version: Callable[[str], str] = installed_version) -> list[str]:
    found = []
    for name, pinned in pins(requirements).items():
        try:
            have = version(name)
        except PackageNotFoundError:
            have = "not installed"
        if have != pinned:
            found.append(f"{name} {have} (pinned {pinned})")
    return found


def main(argv: list[str]) -> int:
    print("; ".join(mismatches(Path(argv[1]) if len(argv) > 1 else DEFAULT)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
