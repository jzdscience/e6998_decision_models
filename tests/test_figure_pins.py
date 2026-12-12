"""Figure byte comparison runs only when every plotting pin matches the installed versions."""
from __future__ import annotations

import importlib.util
from importlib.metadata import PackageNotFoundError
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check_figure_pins", REPO / "analysis/check_figure_pins.py")
pins = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pins)


def fake_versions(installed):
    def version(name):
        if name not in installed:
            raise PackageNotFoundError(name)
        return installed[name]
    return version


def test_tracked_pins_cover_every_package_that_changes_figure_bytes():
    assert set(pins.pins(REPO / "analysis/requirements-figures.txt")) == {"matplotlib", "numpy", "fonttools", "pillow"}


def test_matching_versions_report_nothing(tmp_path):
    req = tmp_path / "req.txt"
    req.write_text("# comment\nmatplotlib==3.11.2\n\nfonttools==4.68.0  # subsetting\n")
    assert pins.mismatches(req, fake_versions({"matplotlib": "3.11.2", "fonttools": "4.68.0"})) == []


def test_a_newer_fonttools_and_a_missing_package_are_both_named(tmp_path):
    req = tmp_path / "req.txt"
    req.write_text("matplotlib==3.11.2\nfonttools==4.68.0\npillow==12.3.0\n")
    found = pins.mismatches(req, fake_versions({"matplotlib": "3.11.2", "fonttools": "4.69.1"}))
    assert found == ["fonttools 4.69.1 (pinned 4.68.0)", "pillow not installed (pinned 12.3.0)"]


def test_a_range_instead_of_an_exact_pin_is_rejected(tmp_path):
    req = tmp_path / "req.txt"
    req.write_text("matplotlib>=3.11\n")
    with pytest.raises(ValueError, match="exact pin"):
        pins.pins(req)
