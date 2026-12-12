"""The results walkthrough notebook carries current outputs and re-executes from a clean checkout."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
NOTEBOOK = REPO / "notebooks/results_walkthrough.ipynb"
spec = importlib.util.spec_from_file_location("results_tables", REPO / "analysis/results_tables.py")
tables = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tables)
HAVE_NOTEBOOK_EXTRA = all(importlib.util.find_spec(m) for m in ("nbclient", "nbformat", "ipykernel"))


def _code_cells():
    return [c for c in json.loads(NOTEBOOK.read_text(encoding="utf-8"))["cells"] if c["cell_type"] == "code"]


def _markdown_outputs():
    return ["".join(o["data"]["text/markdown"]) for c in _code_cells() for o in c["outputs"]
            if "text/markdown" in o.get("data", {})]


def test_saved_notebook_has_outputs_for_every_code_cell_and_no_errors():
    cells = _code_cells()
    assert cells and all(c.get("outputs") for c in cells)
    assert not [o for c in cells for o in c["outputs"] if o.get("output_type") == "error"]


def test_saved_tables_equal_a_fresh_build_from_tracked_files():
    saved = _markdown_outputs()
    for expected in (tables.direct_accuracy_markdown(), tables.primary_endpoint_markdown(),
                     tables.budget_serving_markdown(500)):
        assert expected in saved


def test_saved_outputs_name_no_local_paths():
    texts = []
    for cell in _code_cells():
        for output in cell["outputs"]:
            texts.append("".join(output.get("text", "")))
            for key in ("text/plain", "text/markdown"):
                texts.append("".join(output.get("data", {}).get(key, "")))
    joined = "\n".join(texts)
    for marker in ("/Users/", "/home/", "/tmp/", "/private/", "/var/folders/"):
        assert marker not in joined, marker


@pytest.mark.skipif(not HAVE_NOTEBOOK_EXTRA, reason="needs the notebook extra: pip install -e '.[notebook]'")
def test_notebook_executes_headless():
    import nbformat
    from nbclient import NotebookClient
    nb = nbformat.read(NOTEBOOK, as_version=4)
    NotebookClient(nb, timeout=300, kernel_name="python3",
                   resources={"metadata": {"path": str(REPO / "notebooks")}}).execute()
    errors = [o for c in nb.cells if c.cell_type == "code" for o in c.outputs if o.output_type == "error"]
    assert not errors
