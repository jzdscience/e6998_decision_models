"""Repository documentation is English and every relative link in it resolves.

The scan covers tracked and new (unignored) text files. JSON and CSV data are excluded: SQuAD
passages and one verbatim receipt legitimately contain Chinese characters. Fullwidth Latin letters
are allowed because two tests use "Ａ" as a Unicode-normalisation fixture.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess

import pytest

REPO = Path(__file__).resolve().parents[1]
CJK = re.compile("[\u3000-\u303f\u3400-\u4dbf\u4e00-\u9fff\uff01-\uff0f\uff1a-\uff1f]")
TEXT_SUFFIXES = {".md", ".py", ".sh", ".ipynb", ".toml", ".yml", ".yaml", ".txt", ".cfg"}
LINK = re.compile(r"(?<!\!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)|!\[[^\]]*\]\(([^)\s]+)\)")
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
# Hash-bound files keep their bytes even when a link target was removed; the original target is
# preserved at tag course-submission-2026-11-22.
BOUND_DEAD_LINKS = {("docs/runtime.md", "RECOVER_KEV_ZH.md")}


def repository_files() -> list[Path]:
    try:
        out = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                             cwd=REPO, capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("needs a Git checkout to list repository files")
    return sorted({REPO / name for name in out.decode().split("\0") if name and (REPO / name).is_file()})


def slug(heading: str) -> str:
    """GitHub-style anchor for a Markdown heading."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading)
    text = re.sub(r"[`*_~]", "", text).strip().lower()
    return re.sub(r"[^\w\- ]", "", text).replace(" ", "-")


def anchors(path: Path) -> set[str]:
    seen: dict[str, int] = {}
    result, in_code = set(), False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.lstrip().startswith("```"):
            in_code = not in_code
            continue
        match = None if in_code else HEADING.match(line)
        if match:
            base = slug(match.group(2))
            count = seen.get(base, 0)
            seen[base] = count + 1
            result.add(base if count == 0 else f"{base}-{count}")
    return result


def markdown_sources(path: Path) -> list[str]:
    if path.suffix == ".ipynb":
        cells = json.loads(path.read_text(encoding="utf-8"))["cells"]
        return ["".join(c["source"]) for c in cells if c["cell_type"] == "markdown"]
    text = path.read_text(encoding="utf-8")
    return [re.sub(r"```.*?```", "", text, flags=re.S)]


def test_no_chinese_text_in_repository_text_files():
    offenders = []
    for path in repository_files():
        if path.suffix not in TEXT_SUFFIXES:
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if CJK.search(line):
                offenders.append(f"{path.relative_to(REPO)}:{number}")
                break
    assert not offenders, offenders


def test_relative_markdown_links_and_anchors_resolve():
    problems = []
    for path in repository_files():
        if path.suffix not in {".md", ".ipynb"}:
            continue
        rel = path.relative_to(REPO).as_posix()
        for source in markdown_sources(path):
            for match in LINK.finditer(source):
                target = match.group(1) or match.group(2)
                if re.match(r"^[a-z][a-z0-9+.-]*:", target) or target.startswith("#"):
                    continue
                file_part, _, anchor = target.partition("#")
                if (rel, file_part) in BOUND_DEAD_LINKS:
                    continue
                resolved = (path.parent / file_part).resolve()
                if not resolved.is_relative_to(REPO) or not resolved.exists():
                    problems.append(f"{rel}: missing {target}")
                elif anchor and resolved.suffix == ".md" and anchor not in anchors(resolved):
                    problems.append(f"{rel}: no heading for {target}")
    assert not problems, problems


def test_readme_quick_start_matches_the_package():
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    assert "3.11" in readme and "3.13" in readme
    for path in ("scripts/run_lab.sh", "scripts/reproduce_cpu.sh", "analysis/requirements-figures.txt",
                 "notebooks/results_walkthrough.ipynb", "docs/SETUP.md", "docs/DEMO.md", "docs/TESTING.md"):
        assert path in readme and (REPO / path).exists(), path
