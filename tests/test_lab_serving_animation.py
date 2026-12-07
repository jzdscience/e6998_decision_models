"""Serving animation tab: values come from the tracked serving reports; the page is self-contained and local."""
from html import unescape
import json
from pathlib import Path
import re
import shutil

import pytest

from decision_study.lab import serving_animation as sa

REPO = Path(__file__).resolve().parents[1]
OLD = (REPO / "reports/decision-lab-2026-11-04", REPO / "reports/decision-lab-2026-11-02")


@pytest.fixture(scope="module")
def data():
    return sa.load_data(REPO)


def _row(rows, **match):
    found = [r for r in rows if all(r[k] == v for k, v in match.items())]
    assert len(found) == 1, match
    return found[0]


def test_recorded_values_match_the_report_tables(data):
    assert {k: len(v) for k, v in data.items() if isinstance(v, list)} == {
        "s1": 20, "s2": 12, "clinc": 12, "nineb": 24, "budget": 40}
    # Budget serving, 500 ms medians (reports/budget-serving-2026-11-18/RESULTS and paper Table 10).
    assert _row(data["budget"], dep="direct4b", rate=80, slo=500)["cg"] == 55.858
    assert _row(data["budget"], dep="budget", rate=40, slo=500)["cg"] == 29.108
    assert _row(data["budget"], dep="random", rate=80, slo=1000)["cg"] == 31.675
    assert _row(data["budget"], dep="budget", rate=80, slo=1000)["cg"] == 8.858
    assert _row(data["budget"], dep="budget", rate=40, slo=500)["apo"] == 0.0999
    # Earlier 9B serving study at 500 ms.
    assert _row(data["nineb"], dep="cascade", rate=40, slo=500)["cg"] == 0.367
    assert _row(data["nineb"], dep="startlux4b", rate=80, slo=500)["cg"] == 38.258
    # Study 2 open arrival: cascade at 40 requests/s.
    assert _row(data["s2"], dep="selected_cascade", rate=40)["gp"] == 4.889
    assert data["late"] == {"queue": 712.87, "model": 334.1, "total": 1047.05, "gold": "entailment",
                            "pred": "entailment", "count": 4282, "base": 5746, "offer": 138}


def test_page_is_self_contained_and_carries_the_data(data):
    page = sa.render_page(data)
    assert "__DATA__" not in page
    embedded = re.search(r'<script id="data" type="application/json">(.*?)</script>', page, re.S).group(1)
    assert json.loads(embedded.replace("<\\/", "</")) == data
    assert not re.search(r"https?://", page), "the page must not fetch anything from the network"
    assert not re.search(r"claude|anthropic", page, re.I)


def test_frame_escapes_the_page(data):
    page = sa.render_page(data)
    frame = sa.render_frame(page)
    srcdoc = re.fullmatch(r'<iframe [^>]*srcdoc="([^"]*)"[^>]*></iframe>', frame).group(1)
    assert unescape(srcdoc) == page


def test_missing_or_inconsistent_sources_fail(tmp_path):
    with pytest.raises(ValueError, match="missing"):
        sa.load_data(tmp_path)
    for name in sa.SOURCES:
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO / name, tmp_path / name)
    summary = tmp_path / sa.SOURCES[3]
    lines = summary.read_text(encoding="utf-8").splitlines()
    header = lines[0].split(",")
    column = header.index("correct_and_timely_total")
    first = lines[1].split(",")
    first[column] = str(int(first[column]) + 1)
    summary.write_text("\n".join([lines[0], ",".join(first), *lines[2:]]) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="disagree"):
        sa.load_data(tmp_path)


def test_tab_is_added_only_when_requested():
    gr = pytest.importorskip("gradio")
    from decision_study.lab import app
    labels = lambda built: [b.label for b in built.blocks.values() if isinstance(b, gr.Tab)]
    built = app.create_app(*OLD, serving_animation_root=REPO)
    assert labels(built)[0] == "Serving animation"  # the first tab, shown when the link opens
    tabs = next(b for b in built.blocks.values() if isinstance(b, gr.Tabs))
    assert tabs.selected == "serving_animation"
    assert labels(built)[1:] == labels(app.create_app(*OLD))  # the other tabs keep their order
    frame = next(str(b.value) for b in built.blocks.values() if isinstance(b, gr.HTML) and "ds-serving-frame" in str(b.value))
    assert "srcdoc=" in frame
    assert "Serving animation" not in labels(app.create_app(*OLD))
