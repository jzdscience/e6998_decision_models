"""The headline tables are rebuilt from tracked accepted files and match the published values."""
from __future__ import annotations

import importlib.util
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("results_tables", REPO / "analysis/results_tables.py")
tables = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tables)


def test_percent_rounds_half_up_like_the_paper():
    assert tables.percent(1, 32) == "3.13"      # 3.125 -> 3.13 (half up, not half even)
    assert tables.percent(561, 600) == "93.50"
    assert tables.percent(2374, 3200) == "74.19"


def test_direct_accuracy_has_nine_systems_on_four_evaluation_sets():
    rows = tables.direct_accuracy_rows()
    assert [r["system"] for r in rows] == ["Kev-4B", "StartLux-4B", "StartLux-9B", "Qwen3.5-4B", "Qwen3.5-9B",
                                           "TF-IDF-400", "TF-IDF-1600", "MiniLM-400", "MiniLM-1600"]
    assert all(set(r["accuracy"]) == set(tables.DATASETS) for r in rows)


def test_headline_numbers_match_the_published_ones():
    h = tables.headline_numbers()
    assert (h["startlux4b"]["clinc"], h["qwen4b"]["clinc"]) == ("93.50", "88.00")
    assert (h["startlux4b"]["squad1"], h["qwen4b"]["squad1"]) == ("91.25", "86.00")
    assert (h["startlux4b"]["anli"], h["qwen4b"]["anli"]) == ("74.19", "55.41")
    assert h["startlux9b"]["anli"] == "76.69"


def test_cpu_rows_come_from_the_baseline_reports():
    cpu = {r["system"]: r["accuracy"] for r in tables.direct_accuracy_rows() if r["kind"] == "CPU"}
    assert cpu["MiniLM-1600"]["clinc"] == "93.17"     # 559 of 600
    assert cpu["TF-IDF-400"]["clinc"] == "73.83"      # 443 of 600
    assert cpu["TF-IDF-400"]["anli"] == "34.25"       # 1,096 of 3,200
    assert cpu["MiniLM-1600"]["squad2"] == "59.05"    # 2,362 of 4,000


def test_markdown_table_has_header_separator_and_one_line_per_row():
    rows = tables.direct_accuracy_rows()
    lines = tables.direct_accuracy_markdown(rows).splitlines()
    assert lines[0].startswith("| System |") and set(lines[1]) <= set("|-: ")
    assert len(lines) == 2 + len(rows)


def test_primary_endpoint_rows_cover_both_tasks_models_and_calibrations():
    rows = tables.primary_endpoint_rows()
    assert len(rows) == 8
    row = next(r for r in rows if (r["task"], r["model"], r["calibration"]) == ("CLINC", "StartLux-4B", "refitted"))
    assert (row["accepted"], row["n"], row["target_miss"]) == (599, 600, True)


def test_budget_serving_rows_at_500_ms():
    rows = tables.budget_serving_rows(500)
    assert len(rows) == 20
    direct4b_80 = next(r for r in rows if r["condition"] == "direct4b" and r["rate"] == 80)
    assert direct4b_80["median"] == "55.86"
