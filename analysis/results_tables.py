#!/usr/bin/env python3
"""Rebuild the headline result tables from tracked, accepted files.

Run from anywhere:  python analysis/results_tables.py
Prints Markdown tables for the direct-accuracy matrix (paper Table 2), the Study 1 primary endpoint
and the budget-serving medians. Reads only CSV/JSON files tracked in reports/; needs no external
evidence, model or GPU, and uses only the standard library.
"""
from __future__ import annotations

import csv
from decimal import ROUND_HALF_UP, Decimal
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DATASETS = ("clinc", "squad1", "squad2", "anli")
DATASET_LABELS = {"clinc": "CLINC", "squad1": "SQuAD S1", "squad2": "SQuAD S2", "anli": "ANLI"}
LLM_LABELS = {"kev4b": "Kev-4B", "startlux4b": "StartLux-4B", "startlux9b": "StartLux-9B",
              "qwen4b": "Qwen3.5-4B", "qwen9b": "Qwen3.5-9B"}
CPU_LABELS = {"tfidf400": "TF-IDF-400", "tfidf1600": "TF-IDF-1600", "minilm400": "MiniLM-400",
              "minilm1600": "MiniLM-1600"}
STUDY1_MODELS = {"kev": "Kev-4B", "startlux": "StartLux-4B"}
STUDY1_TASKS = {"clinc": "CLINC", "squad": "SQuAD S1"}
BUDGET_LABELS = {"direct4b": "Direct StartLux-4B", "direct9b": "Direct StartLux-9B",
                 "threshold": "Threshold cascade", "budget": "Budget cascade, 10% cap",
                 "random": "Random handoff, 10% cap"}

DIRECT_MATRIX = "reports/direct-matrix-2026-11-11/matrix.csv"
CPU_MATRIX = "reports/cpu-matrix-2026-11-11/matrix.csv"
CLINC_TFIDF400 = "reports/light-baseline-2026-11-04/summary.csv"
CLINC_CHEAP = "reports/cheap-baselines-2026-11-04/summary.csv"
STUDY1_METRICS = "reports/formal-2026-11-02/analysis/metrics.json"
BUDGET_SUMMARY = "reports/budget-serving-2026-11-18/summary.csv"


def _rows(root: Path, relative: str) -> list[dict]:
    path = root / relative
    if not path.is_file():
        raise FileNotFoundError(f"Tracked result file is missing: {relative}")
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _round2(value: Decimal) -> str:
    return str(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def percent(correct: int, n: int) -> str:
    """Accuracy in percent with two decimals, rounded half up as in the paper's tables."""
    if n <= 0 or not 0 <= correct <= n:
        raise ValueError(f"Invalid count {correct}/{n}")
    return _round2(Decimal(correct) * 100 / Decimal(n))


def direct_accuracy_rows(root: Path = ROOT) -> list[dict]:
    """Paper Table 2: five LLMs and four CPU recipes, accuracy (%) on the four evaluation sets."""
    llm: dict[str, dict[str, str]] = {key: {} for key in LLM_LABELS}
    for row in _rows(root, DIRECT_MATRIX):
        llm[row["model"]][row["dataset"]] = percent(int(row["correct"]), int(row["n"]))
    cpu: dict[str, dict[str, str]] = {key: {} for key in CPU_LABELS}
    for relative in (CLINC_TFIDF400, CLINC_CHEAP):
        for row in _rows(root, relative):
            if row["model"] in cpu:
                cpu[row["model"]]["clinc"] = percent(int(row["main_correct"]), int(row["main_count"]))
    for row in _rows(root, CPU_MATRIX):
        cpu[row["recipe"]][row["dataset"]] = percent(int(row["correct"]), int(row["n"]))
    rows = [{"system": LLM_LABELS[k], "key": k, "kind": "LLM", "accuracy": v} for k, v in llm.items()]
    rows += [{"system": CPU_LABELS[k], "key": k, "kind": "CPU", "accuracy": v} for k, v in cpu.items()]
    for row in rows:
        missing = set(DATASETS) - set(row["accuracy"])
        if missing:
            raise ValueError(f"{row['system']} lacks accepted values for {sorted(missing)}")
    return rows


def direct_accuracy_markdown(rows: list[dict] | None = None) -> str:
    rows = direct_accuracy_rows() if rows is None else rows
    header = "| System | Kind | " + " | ".join(DATASET_LABELS[d] for d in DATASETS) + " |"
    lines = [header, "|---|---|" + "---:|" * len(DATASETS)]
    for row in rows:
        lines.append(f"| {row['system']} | {row['kind']} | " + " | ".join(row["accuracy"][d] for d in DATASETS) + " |")
    return "\n".join(lines)


def headline_numbers(root: Path = ROOT) -> dict[str, dict[str, str]]:
    """Accuracy strings by model key and dataset for the five LLMs, e.g. ``["startlux4b"]["clinc"]``."""
    return {row["key"]: row["accuracy"] for row in direct_accuracy_rows(root) if row["kind"] == "LLM"}


def primary_endpoint_rows(root: Path = ROOT) -> list[dict]:
    """Study 1 primary endpoint: test coverage and risk at the validation-selected 5% risk gate."""
    metrics = json.loads((root / STUDY1_METRICS).read_text(encoding="utf-8"))
    rows = []
    for task, task_label in STUDY1_TASKS.items():
        routes = metrics["datasets"][task]["main"]["routes"]
        for model, model_label in STUDY1_MODELS.items():
            for calibration in ("released", "refitted"):
                r = routes[f"{model}/{calibration}"]
                rows.append({"task": task_label, "model": model_label, "calibration": calibration,
                             "n": r["n"], "accepted": r["accepted"], "coverage": r["coverage"],
                             "selective_risk": r["selective_risk"], "target_miss": bool(r["target_miss"]),
                             "validation_risk": r["gate"]["validation_risk"],
                             "validation_coverage": r["gate"]["validation_coverage"]})
    return rows


def primary_endpoint_markdown(rows: list[dict] | None = None) -> str:
    rows = primary_endpoint_rows() if rows is None else rows
    lines = ["| Task | Model | Temperature | Validation coverage | Test coverage | Test risk | 5% target missed |",
             "|---|---|---|---:|---:|---:|---|"]
    for r in rows:
        risk = "—" if r["selective_risk"] is None else _round2(Decimal(str(r["selective_risk"])) * 100) + "%"
        lines.append(f"| {r['task']} | {r['model']} | {r['calibration']} | "
                     f"{_round2(Decimal(str(r['validation_coverage'])) * 100)}% | "
                     f"{_round2(Decimal(str(r['coverage'])) * 100)}% ({r['accepted']}/{r['n']}) | {risk} | "
                     f"{'yes' if r['target_miss'] else 'no'} |")
    return "\n".join(lines)


def budget_serving_rows(slo_ms: int = 500, root: Path = ROOT) -> list[dict]:
    """Median [min, max] timely-correct answers per second over three repeats, by deployment and rate."""
    if slo_ms not in (500, 1000):
        raise ValueError("The budget-serving study measured only 500 ms and 1,000 ms deadlines")
    rows = []
    for row in _rows(root, BUDGET_SUMMARY):
        prefix = f"timely_correct_per_second_{slo_ms}_"
        rows.append({"condition": row["condition"], "rate": int(row["rate"]),
                     **{k: _round2(Decimal(row[prefix + k])) for k in ("median", "min", "max")}})
    return rows


def budget_serving_markdown(slo_ms: int = 500, rows: list[dict] | None = None) -> str:
    rows = budget_serving_rows(slo_ms) if rows is None else rows
    rates = sorted({r["rate"] for r in rows})
    conditions = list(dict.fromkeys(r["condition"] for r in rows))
    cell = {(r["condition"], r["rate"]): f"{r['median']} [{r['min']}, {r['max']}]" for r in rows}
    lines = ["| Deployment | " + " | ".join(f"{rate}/s" for rate in rates) + " |",
             "|---|" + "---:|" * len(rates)]
    lines += [f"| {BUDGET_LABELS.get(c, c)} | " + " | ".join(cell[(c, rate)] for rate in rates) + " |" for c in conditions]
    return "\n".join(lines)


def main() -> int:
    print("## Direct accuracy (%), paper Table 2\n")
    print(direct_accuracy_markdown())
    print("\n## Study 1 primary endpoint (validation-selected 5% risk gate)\n")
    print(primary_endpoint_markdown())
    print("\n## Budget serving: timely-correct answers per second within 500 ms, median [min, max] of 3 repeats\n")
    print(budget_serving_markdown(500))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
