"""Checks on the test harness itself: host-independent rehearsals and the unit/integration split."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import uuid

import conftest
import recover_node_runtime_runner as runner

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts/recover_node_runtime.py"


def _load_tool():
    spec = importlib.util.spec_from_file_location(f"recover_node_runtime_{uuid.uuid4().hex}", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_rehearsal_disk_probe_is_stubbed_in_both_modes():
    for mode in ("stub", "real"):
        tool = _load_tool()
        runner.install_stubs(tool, mode, {})
        assert tool.free_bytes("/") == 2**40


def test_rehearsal_disk_probe_honours_override():
    tool = _load_tool()
    runner.install_stubs(tool, "stub", {"REHEARSAL_FREE_BYTES": "123"})
    assert tool.free_bytes("/") == 123


def test_rehearsal_stub_mode_still_replaces_the_frozen_boundaries():
    tool = _load_tool()
    original = tool.Matrix.__init__
    runner.install_stubs(tool, "stub", {})
    assert tool.Matrix.__init__ is not original
    tool = _load_tool()
    original = tool.Matrix.__init__
    runner.install_stubs(tool, "real", {})
    assert tool.Matrix.__init__ is original


def test_integration_modules_exist_and_are_test_files():
    names = {path.stem for path in (REPO / "tests").glob("test_*.py")}
    assert conftest.INTEGRATION_MODULES, "integration list is empty"
    assert conftest.INTEGRATION_MODULES <= names, sorted(conftest.INTEGRATION_MODULES - names)


def test_layer_marker_is_exactly_one_of_unit_or_integration():
    assert conftest.layer_for("test_lab_app") == "integration"
    assert conftest.layer_for("test_v3_stats") == "unit"
