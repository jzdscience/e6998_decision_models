"""Portable, read-only evidence for the online budget-serving follow-up and the Study 4 full refit.

Every number comes from five small tracked files whose SHA-256 values two acceptance records fix:
the 60-cell table, the 20-row summary, the repeat-wise paired differences and the independent audit
receipt of the budget-serving study, and the summary of the Study 4 full text-head refit. The portable
bundle keeps byte-identical copies of those files next to a derived view. Loading checks each copy
against its accepted hash, derives the view again from the copies and rejects any difference, so a
manifest rehashed after an edit cannot carry changed numbers. ``verify_sources`` also rebuilds the
bundle from the tracked sources and fails when an accepted source has changed. Building needs only
tracked files and loading needs only the bundle. Nothing here schedules requests, calls a model,
refits a router, reads gold labels or opens the raw serving archive.
"""
from __future__ import annotations

import csv
import io
import json
import math

from pathlib import Path

from ..common import StudyError, canonical
from .learnability import _close, _first_difference, _int, _require, _safe, _sha, _short

KIND = "decision-study-budget-serving-lab"
EVIDENCE_TYPE = "accepted_serving_measurements_and_refit_status"
PAYLOAD = "budget_serving.json"
MANIFEST = "manifest.json"

# Root of trust: the acceptance records, pinned by SHA-256. Each record fixes the inputs it covers.
RECORDS = {
    "serving": ("records/budget-serving-return-2026-11-18-acceptance.json",
                "e40f72cbb601594774eb15cc34306701fd0333283671d919cd4d3037ec563a50"),
    "refit": ("records/learnability-embeddings-refit-2026-11-18-acceptance.json",
              "5365d1c5bc79ee6a249cbe80852ef22e0f8b10035862fe12d8c85397c2b2cedd"),
    "software": ("records/budget-serving-2026-11-16/software-acceptance.json",
                 "3df5d04f4f5110cc7d3880cb88c65315e725070e351cbacb65b143e2c3df530a"),
}
REPORT = "reports/budget-serving-2026-11-18/"
REFIT_REPORT = "reports/learnability-refit-2026-11-18/"
# Bundle copy -> (tracked source, accepted SHA-256, fixing record, (record field, entry holding the SHA-256)).
INPUTS = {
    "accepted/budget-serving-cells.csv": (
        REPORT + "cells.csv", "f05d91a7708e8a5e19919e52fa254bead4437d7b44e3e1a0e0aa96f1db188b9d",
        "serving", ("artifact_sha256", REPORT + "cells.csv")),
    "accepted/budget-serving-summary.csv": (
        REPORT + "summary.csv", "35be1fad26230cd65b9c04d4d3459ca051d357ec01e9e0838e4d04878c0c9bf4",
        "serving", ("artifact_sha256", REPORT + "summary.csv")),
    "accepted/budget-serving-paired.csv": (
        REPORT + "paired.csv", "ede3de4e3b890692af408d45f30727d1c614a625251a77279134652980640d09",
        "serving", ("artifact_sha256", REPORT + "paired.csv")),
    "accepted/budget-serving-audit-receipt.json": (
        REPORT + "audit-receipt.json", "df167c48dd7c26fca354fa99b418e120d8d9217123c8329f1ba23e9a4854ccbc",
        "serving", ("artifact_sha256", REPORT + "audit-receipt.json")),
    "accepted/learnability-refit-summary.json": (
        REFIT_REPORT + "refit-summary.json", "98bd826e94b3b1a3809326b702f79fc54c23adaf63455e9143ed8925a85e4641",
        "refit", ("evidence", "summary_sha256")),
}
# Read while building only, as a further cross-check; its hash is fixed by the software acceptance record.
PROTOCOL = ("configs/budget_serving_protocol.json", "8d5869132cc0358dabbc364985b1744dc2e41a857de2115e6a2672fde5ee189c")

# Study design and accepted totals, typed from the protocol and the acceptance records, independent of the CSVs.
CONDITIONS = ("direct4b", "direct9b", "threshold", "budget", "random")
CAPPED = ("budget", "random")
PAIRED = ("threshold", "budget", "random")
RATES = (10, 20, 40, 80)
SLOS_MS = (500, 1000)
REPEATS = (0, 1, 2)
MEMORY = {"direct4b": {"startlux4b": 0.9}, "direct9b": {"startlux9b": 0.9},
          "threshold": {"startlux4b": 0.4, "startlux9b": 0.5}, "budget": {"startlux4b": 0.4, "startlux9b": 0.5},
          "random": {"startlux4b": 0.4, "startlux9b": 0.5}}
STUDY = {
    "id": "anli-budget-serving-v1", "protocol_revision": 1,
    "source_commit": "cb817901f35401855cea7bd92cccc8551f46044d",
    "archive_sha256": "a7ea868624abb356b9dc627bd180610f7098a890199ac5f2d001edb58225f939", "archive_bytes": 96952826,
    "cells": 60, "offers": 269195, "client_rejected": 36559, "errors": 0, "deadlines": 0, "unused_reservations": 0,
    "inputs": 1737, "premise_groups": 1540, "window_seconds": 120, "repeats": 3, "client_workers": 16,
    "max_in_flight": 64, "max_num_seqs": 64, "request_timeout_seconds": 30, "max_attempts_per_model_call": 1,
    "cap_numerator": 1, "cap_denominator": 10, "random_probability": 0.1,
    "router": {"cell": "startlux9b/n18000/front", "selected_index": 2, "l2": 0.01, "threshold": 0.027109315183045934,
               "selection_deferred": 87, "selection_count": 900, "eligible_dev_threshold_deferred": 438},
    "allocation": {"jobs": ["3602757"], "hosts": 1, "gpu_cards": 1, "gpu": "NVIDIA L40S"},
}
AUDIT_STATUS = "PASS_INDEPENDENT_SERVING_AUDIT"
AUDIT_CHECKS = 1856775
AUDIT_GATES = 33
REFIT = {"status": "PASS_FULL_TEXT_REFIT_REPRODUCED", "arrays": 176, "rows": 22437, "dimension": 1536,
         "configurations": 12, "candidate_pairs": 36, "serialized_heads": 72, "unique_problems": 54, "score_vectors": 24,
         "supplement_sha256": "b1db99604470463184c7ffda38e07e1f0858dd4db6050d9bc9d39e0ec4f687d5",
         "compact_bundle_sha256": "08d88006855aef956bac8722293e24f333afd6cb4249f400dd9393cdf9649874",
         "pinned_source_commit": "41dfb7547698691634fa0e5a4b8f87824436fc8f", "pinned_source_files": 152,
         "primary_difference_pp": 0.921128382268277, "primary_ci95_pp": (-0.11396499238964992, 1.881819621363276),
         "gates": 28, "mutants": 18}

CELL_HEADER = [
    "cell_id", "repeat", "rate", "condition", "offered", "admitted", "client_rejected", "successful", "errors", "deadlines",
    "correct", "accuracy_successful", "correct_per_offer", "timely_correct_500", "timely_correct_per_second_500",
    "timely_correct_1000", "timely_correct_per_second_1000", "late_successful_500", "late_successful_1000",
    "startlux9b_attempts", "startlux9b_attempts_per_offer", "candidates", "budget_granted", "budget_denied",
    "ledger_reserved", "ledger_cap_final", "ledger_min_cap_slack", "unused_reservations", "live_pairs", "rescues", "harms",
    "latency_p50_ms", "latency_p95_ms", "latency_p99_ms", "client_queue_p50_ms", "client_queue_p95_ms", "mean_worker_ms",
    "mean_active_workers", "max_active_workers", "inflight_peak", "inflight_min_at_rejection",
    "inflight_timestamp_excess_events", "gpu_used_mib_max", "gpu_used_mib_mean", "gpu_util_mean", "gpu_after_start_mib",
    "kv_gib_4b", "kv_gib_9b", "max_concurrency_4b", "max_concurrency_9b", "deployment_started", "deployment_stopped",
    "stop_seconds"]
COUNTS = ("offered", "admitted", "client_rejected", "successful", "errors", "deadlines", "correct", "timely_correct_500",
          "timely_correct_1000", "late_successful_500", "late_successful_1000", "startlux9b_attempts", "ledger_reserved",
          "ledger_cap_final", "unused_reservations", "max_active_workers", "gpu_used_mib_max")
REALS = ("accuracy_successful", "correct_per_offer", "timely_correct_per_second_500", "timely_correct_per_second_1000",
         "startlux9b_attempts_per_offer", "latency_p50_ms", "latency_p95_ms", "latency_p99_ms", "client_queue_p50_ms",
         "client_queue_p95_ms", "mean_worker_ms", "mean_active_workers")
ROUTED = ("candidates", "budget_granted", "budget_denied", "live_pairs", "rescues", "harms")
# Repeat-level metrics carried into the summary: name -> how it is read from a normalized cell.
METRICS = {
    "timely_correct_per_second_500": lambda c: c["timely_correct_per_second"]["500"],
    "timely_correct_per_second_1000": lambda c: c["timely_correct_per_second"]["1000"],
    "accuracy_successful": lambda c: c["accuracy_successful"],
    "correct_per_offer": lambda c: c["correct_per_offer"],
    "client_rejected_fraction": lambda c: c["client_rejected"] / c["offered"],
    "startlux9b_attempts_per_offer": lambda c: c["startlux9b_attempts_per_offer"],
    "latency_p95_ms": lambda c: c["latency_ms"]["p95"],
    "client_queue_p50_ms": lambda c: c["client_queue_ms"]["p50"],
    "mean_worker_ms": lambda c: c["mean_worker_ms"],
    "mean_active_workers": lambda c: c["mean_active_workers"],
}
# summary.csv column stem -> the metric it must equal (client_rejected/errors/deadlines are counts).
SUMMARY_COLUMNS = {
    "timely_correct_per_second_500": "timely_correct_per_second_500",
    "timely_correct_per_second_1000": "timely_correct_per_second_1000",
    "accuracy_successful": "accuracy_successful", "correct_per_offer": "correct_per_offer",
    "client_rejected": "client_rejected", "errors": "errors", "deadlines": "deadlines",
    "startlux9b_attempts_per_offer": "startlux9b_attempts_per_offer", "latency_p95_ms": "latency_p95_ms",
}
SUMMARY_HEADER = ["condition", "rate"] + [f"{stem}_{stat}" for stem in SUMMARY_COLUMNS for stat in ("median", "min", "max")]
PAIRED_HEADER = ["contrast", "rate", "metric", "r0", "r1", "r2", "median", "min", "max", "same_sign_all_repeats"]
CONTRASTS = ("budget - threshold", "budget - random", "budget - direct4b", "budget - direct9b", "threshold - direct4b",
             "threshold - direct9b", "direct9b - direct4b", "random - direct4b")
PAIRED_METRICS = ("timely_correct_per_second_500", "timely_correct_per_second_1000", "accuracy_successful",
                  "correct_per_offer", "startlux9b_attempts_per_offer", "latency_p95_ms")
SHOWN_PAIRED_METRICS = ("timely_correct_per_second_500", "timely_correct_per_second_1000", "accuracy_successful")

_PARSE_ERRORS = (KeyError, TypeError, ValueError, ZeroDivisionError, AttributeError, IndexError)


def _mismatch(condition, message):
    _require(condition, "Accepted summary mismatch: " + message)


def _finite(value, where) -> float:
    number = float(value)
    _require(math.isfinite(number) and number >= 0, f"{where}: not a finite non-negative number")
    return number


def _count(value, where) -> int:
    _require(isinstance(value, str) and value.isdigit(), f"{where}: not a non-negative integer count")
    return int(value)


def _optional_count(value, where):
    return None if value == "" else _count(value, where)


def _stats(values: list) -> dict:
    ordered = sorted(values)
    _require(len(ordered) == len(REPEATS), "Each summary needs exactly three repeats")
    return {"repeats": list(values), "median": ordered[1], "min": ordered[0], "max": ordered[2]}


# Tracked sources ---------------------------------------------------------------------------------

class _Tracked:
    """Tracked repository files, each checked against the SHA-256 its acceptance record fixes."""

    def __init__(self, repo: Path):
        self.repo = repo
        self.records = {key: json.loads(self.read(path, digest)) for key, (path, digest) in RECORDS.items()}
        for source, digest, record, (field, entry) in INPUTS.values():
            listed = (self.records[record].get(field) or {}).get(entry)
            _require(listed == digest, f"Acceptance record {RECORDS[record][0]} does not fix {source} to the pinned "
                                       f"SHA-256 {_short(digest)} (it lists {_short(listed)})")

    def read(self, relative: str, digest: str) -> bytes:
        path = _safe(self.repo, relative)
        _require(path.is_file(), f"Accepted source missing: {relative}")
        data = path.read_bytes()
        actual = _sha(data)
        _require(actual == digest, f"Accepted source changed: {relative} (accepted SHA-256 {_short(digest)}, found "
                                   f"{_short(actual)}). Restore the accepted bytes; a changed source is not re-pinned.")
        return data


def _csv(data: bytes, header: list[str], what: str) -> list[dict]:
    reader = csv.DictReader(io.StringIO(data.decode("utf-8")))
    _require(reader.fieldnames == header, f"{what}: unexpected columns {reader.fieldnames}")
    return list(reader)


def _parse(copies: dict[str, bytes]) -> dict:
    return {"cells": _csv(copies["accepted/budget-serving-cells.csv"], CELL_HEADER, "Budget-serving cells"),
            "summary": _csv(copies["accepted/budget-serving-summary.csv"], SUMMARY_HEADER, "Budget-serving summary"),
            "paired": _csv(copies["accepted/budget-serving-paired.csv"], PAIRED_HEADER, "Budget-serving paired differences"),
            "audit": json.loads(copies["accepted/budget-serving-audit-receipt.json"]),
            "refit": json.loads(copies["accepted/learnability-refit-summary.json"])}


def _cross_check(tracked: _Tracked, parsed: dict, view: dict):
    """Build-time agreement between the copied inputs, the acceptance records and the frozen protocol."""
    serving = tracked.records["serving"]
    _mismatch(serving.get("status") == "PASS_COMPLETE_RETURN" and serving.get("protocol") == STUDY["id"]
              and serving.get("source_commit") == STUDY["source_commit"], "serving acceptance is not the accepted PASS record")
    archive = serving["archive"]
    _mismatch((archive["sha256"], archive["bytes"]) == (STUDY["archive_sha256"], STUDY["archive_bytes"]),
              "serving archive identity differs from the acceptance record")
    official = serving["official_audit"]
    _mismatch(official["status"] == "PASS" and (official["cells"], official["offers"]) == (STUDY["cells"], STUDY["offers"]),
              "official serving audit is not PASS for the accepted cells and offers")
    independent = serving["independent_audit"]
    _mismatch(independent["status"] == parsed["audit"]["status"] == AUDIT_STATUS
              and independent["totals"] == parsed["audit"]["totals"] == view["totals"]["audit"],
              "independent audit status or totals differ between the acceptance record and the receipt")
    _mismatch(independent["allocation"] == parsed["audit"]["allocation"], "audit allocation differs from the acceptance record")
    _mismatch(serving["root_checks"]["formal_schedules_regenerated_exactly"] == len(RATES) * len(REPEATS)
              and serving["root_checks"]["formal_offers"] == STUDY["offers"],
              "Root's schedule regeneration does not cover one arrival trace per repeat and rate")
    refit = tracked.records["refit"]
    summary = parsed["refit"]
    _mismatch(refit.get("status") == summary.get("status") == REFIT["status"]
              and refit["root_acceptance"]["status"] == "PASS", "refit acceptance is not the accepted PASS record")
    _mismatch(refit["evidence"]["summary"] == REFIT_REPORT + "refit-summary.json" and refit["evidence"]["summary_equals_run_05"] is True,
              "refit acceptance names a different summary")
    _mismatch(refit["inputs"]["arrays"] == summary["inputs"]["arrays"]
              and refit["inputs"]["supplement_archive_sha256"] == summary["inputs"]["supplement_archive_sha256"]
              and refit["historical_replay"] == summary["historical_replay"] and refit["independent"] == summary["independent"],
              "refit summary differs from its acceptance record")
    primary = refit["primary_metric_replayed"]
    _mismatch(primary["equal_to_2026_11_15_acceptance"] is True
              and _close(primary["accuracy_difference_pp"], REFIT["primary_difference_pp"])
              and all(_close(100 * a, b) for a, b in zip(primary["ci95_fraction"], REFIT["primary_ci95_pp"], strict=True)),
              "refit acceptance does not reproduce the accepted Study 4 primary comparison")
    software = tracked.records["software"]
    _mismatch(software["inventory_sha256"].get(PROTOCOL[0]) == PROTOCOL[1], "software acceptance does not fix the protocol")
    protocol = json.loads(tracked.read(*PROTOCOL))
    policy, budget = protocol["policy"], protocol["budget"]
    _mismatch((protocol["protocol"], protocol["revision"]) == (STUDY["id"], STUDY["protocol_revision"])
              and tuple(protocol["conditions"]) == CONDITIONS and protocol["memory_by_condition"] == MEMORY
              and tuple(protocol["rates_per_second"]) == RATES and protocol["duration_seconds"] == STUDY["window_seconds"]
              and protocol["repeats"] == STUDY["repeats"] and protocol["cell_count"] == STUDY["cells"]
              and protocol["workers"] == STUDY["client_workers"] and protocol["max_inflight"] == STUDY["max_in_flight"]
              and protocol["engine"]["max_num_seqs"] == STUDY["max_num_seqs"]
              and (protocol["slo_ms"], protocol["secondary_slo_ms"]) == SLOS_MS
              and protocol["request_timeout_seconds"] == STUDY["request_timeout_seconds"]
              and protocol["max_attempts_per_model_call"] == STUDY["max_attempts_per_model_call"],
              "the frozen protocol differs from the pinned design")
    _mismatch((budget["numerator"], budget["denominator"]) == (STUDY["cap_numerator"], STUDY["cap_denominator"])
              and tuple(budget["applies_to"]) == CAPPED and budget["random_probability"] == STUDY["random_probability"]
              and budget["initial_reservations"] == 0, "the frozen budget rule differs from the pinned design")
    router, regression = STUDY["router"], policy["offline_regression"]
    _mismatch((policy["cell"], policy["selected_index"], policy["l2"], policy["threshold"]) ==
              (router["cell"], router["selected_index"], router["l2"], router["threshold"])
              and (regression["selection_deferred"], regression["selection_count"], regression["eligible_dev_threshold_deferred"]) ==
              (router["selection_deferred"], router["selection_count"], router["eligible_dev_threshold_deferred"])
              and (protocol["workload"]["count"], protocol["workload"]["premise_groups"]) == (STUDY["inputs"], STUDY["premise_groups"]),
              "the frozen router or workload differs from the pinned design")


# Derived view ------------------------------------------------------------------------------------

def _cell(row: dict) -> dict:
    """Normalize and check one accepted cell; every identity here holds in the audited table."""
    where = f'cell {row.get("cell_id")!r}'
    condition, rate, repeat = row["condition"], int(row["rate"]), int(row["repeat"])
    _require(condition in CONDITIONS and rate in RATES and repeat in REPEATS
             and row["cell_id"] == f"r{repeat}-rate{rate}-{condition}", f"{where}: unexpected cell identity")
    n = {k: _count(row[k], f"{where} {k}") for k in COUNTS}
    x = {k: _finite(row[k], f"{where} {k}") for k in REALS}
    routed = {k: _optional_count(row[k], f"{where} {k}") for k in ROUTED}
    window = STUDY["window_seconds"]
    _require(n["offered"] == n["admitted"] + n["client_rejected"] and n["admitted"] == n["successful"] + n["errors"] + n["deadlines"],
             f"{where}: offers, admissions and outcomes do not add up")
    _require(n["timely_correct_500"] <= n["timely_correct_1000"] <= n["correct"] <= n["successful"]
             and n["late_successful_1000"] <= n["late_successful_500"] <= n["successful"]
             and all(n[f"timely_correct_{s}"] <= n["successful"] - n[f"late_successful_{s}"] for s in SLOS_MS),
             f"{where}: timely, late and correct counts are inconsistent")
    _require(all(math.isclose(x[f"timely_correct_per_second_{s}"], n[f"timely_correct_{s}"] / window, rel_tol=0, abs_tol=1e-9)
                 for s in SLOS_MS), f"{where}: timely-correct rate is not the count divided by the {window} s window")
    _require(math.isclose(x["accuracy_successful"], n["correct"] / n["successful"], rel_tol=0, abs_tol=1e-11)
             and math.isclose(x["correct_per_offer"], n["correct"] / n["offered"], rel_tol=0, abs_tol=1e-11)
             and math.isclose(x["startlux9b_attempts_per_offer"], n["startlux9b_attempts"] / n["offered"], rel_tol=0, abs_tol=1e-11),
             f"{where}: a ratio disagrees with its counts")
    _require(x["latency_p50_ms"] <= x["latency_p95_ms"] <= x["latency_p99_ms"]
             and x["client_queue_p50_ms"] <= x["client_queue_p95_ms"], f"{where}: quantiles are not ordered")
    cap = n["offered"] * STUDY["cap_numerator"] // STUDY["cap_denominator"]
    _require(n["ledger_cap_final"] == cap, f"{where}: final cap is not floor(offered / 10)")
    _require(n["unused_reservations"] == 0, f"{where}: unused 9B permits")
    if condition == "direct4b":
        _require(n["startlux9b_attempts"] == 0 and n["ledger_reserved"] == 0 and all(v is None for v in routed.values()),
                 f"{where}: direct StartLux-4B cannot call StartLux-9B")
    elif condition == "direct9b":
        _require(n["startlux9b_attempts"] == n["admitted"] and n["ledger_reserved"] == 0 and all(v is None for v in routed.values()),
                 f"{where}: direct StartLux-9B must answer every admitted request itself")
    else:
        _require(all(v is not None for v in routed.values()), f"{where}: a cascade cell lacks its routing counts")
        _require(routed["rescues"] + routed["harms"] <= routed["live_pairs"] <= n["startlux9b_attempts"] <= n["admitted"]
                 and routed["candidates"] <= n["admitted"], f"{where}: routing counts exceed their denominators")
        if condition == "threshold":
            _require(n["startlux9b_attempts"] == routed["candidates"] and routed["budget_granted"] == routed["budget_denied"] == 0
                     and n["ledger_reserved"] == 0, f"{where}: the uncapped threshold must call StartLux-9B for every candidate")
        else:
            _require(routed["candidates"] == routed["budget_granted"] + routed["budget_denied"]
                     and n["startlux9b_attempts"] == routed["budget_granted"] == n["ledger_reserved"] <= cap,
                     f"{where}: the capped ledger does not account for every candidate within floor(offered / 10)")
    rejected_at = row["inflight_min_at_rejection"]
    if n["client_rejected"]:
        _require(rejected_at == str(STUDY["max_in_flight"]), f"{where}: a rejection happened below {STUDY['max_in_flight']} in flight")
    else:
        _require(rejected_at == "", f"{where}: in-flight level recorded without a rejection")
    return {
        "cell_id": row["cell_id"], "condition": condition, "rate": rate, "repeat": repeat,
        **{k: n[k] for k in ("offered", "admitted", "client_rejected", "successful", "errors", "deadlines", "correct",
                             "startlux9b_attempts", "ledger_cap_final", "max_active_workers")},
        "timely_correct": {str(s): n[f"timely_correct_{s}"] for s in SLOS_MS},
        "timely_correct_per_second": {str(s): x[f"timely_correct_per_second_{s}"] for s in SLOS_MS},
        "late_successful": {str(s): n[f"late_successful_{s}"] for s in SLOS_MS},
        "accuracy_successful": x["accuracy_successful"], "correct_per_offer": x["correct_per_offer"],
        "startlux9b_attempts_per_offer": x["startlux9b_attempts_per_offer"],
        "latency_ms": {k: x[f"latency_{k}_ms"] for k in ("p50", "p95", "p99")},
        "client_queue_ms": {k: x[f"client_queue_{k}_ms"] for k in ("p50", "p95")},
        "mean_worker_ms": x["mean_worker_ms"], "mean_active_workers": x["mean_active_workers"],
        "in_flight_at_rejection": STUDY["max_in_flight"] if n["client_rejected"] else None,
        "cap_applies": condition in CAPPED,
        "routing": None if condition in ("direct4b", "direct9b") else {
            "candidates": routed["candidates"], "granted": routed["budget_granted"] if condition in CAPPED else None,
            "denied": routed["budget_denied"] if condition in CAPPED else None, "live_pairs": routed["live_pairs"],
            "rescues": routed["rescues"], "harms": routed["harms"]},
    }


def _cells(rows: list[dict]) -> dict:
    cells = {}
    for row in rows:
        cell = _cell(row)
        _require(cell["cell_id"] not in cells, f'Duplicate cell {cell["cell_id"]}')
        cells[cell["cell_id"]] = cell
    expected = {f"r{rep}-rate{rate}-{c}" for rep in REPEATS for rate in RATES for c in CONDITIONS}
    _require(set(cells) == expected, "The budget-serving table must hold exactly the 60 accepted cells")
    for rep in REPEATS:
        for rate in RATES:
            offers = {cells[f"r{rep}-rate{rate}-{c}"]["offered"] for c in CONDITIONS}
            _require(len(offers) == 1, f"Repeat {rep} at {rate}/s: the five deployments did not share one arrival trace")
    return cells


def _group(cells: dict, condition: str, rate: int) -> list[dict]:
    return [cells[f"r{rep}-rate{rate}-{condition}"] for rep in REPEATS]


def _summary(cells: dict, rows: list[dict]) -> dict:
    view = {c: {str(rate): {name: _stats([read(cell) for cell in _group(cells, c, rate)]) for name, read in METRICS.items()}
                for rate in RATES} for c in CONDITIONS}
    seen = set()
    for row in rows:
        key = (row["condition"], int(row["rate"]))
        _require(key[0] in CONDITIONS and key[1] in RATES and key not in seen, f"Unexpected summary row {key}")
        seen.add(key)
        group = _group(cells, *key)
        for stem, metric in SUMMARY_COLUMNS.items():
            if metric in METRICS:
                derived = view[key[0]][str(key[1])][metric]
            else:
                derived = _stats([cell[metric] for cell in group])
            for stat in ("median", "min", "max"):
                saved = float(row[f"{stem}_{stat}"])
                _mismatch(math.isfinite(saved) and math.isclose(saved, derived[stat], rel_tol=0, abs_tol=1e-9),
                          f"summary {key[0]}/{key[1]} {stem}_{stat} differs from the 60-cell table")
    _require(len(seen) == len(CONDITIONS) * len(RATES), "The summary must hold one row per deployment and rate")
    return view


def _paired(cells: dict, rows: list[dict]) -> dict:
    read = {"timely_correct_per_second_500": METRICS["timely_correct_per_second_500"],
            "timely_correct_per_second_1000": METRICS["timely_correct_per_second_1000"],
            "accuracy_successful": METRICS["accuracy_successful"], "correct_per_offer": METRICS["correct_per_offer"],
            "startlux9b_attempts_per_offer": METRICS["startlux9b_attempts_per_offer"],
            "latency_p95_ms": METRICS["latency_p95_ms"]}
    view, seen = {}, set()
    for row in rows:
        contrast, rate, metric = row["contrast"], int(row["rate"]), row["metric"]
        key = (contrast, rate, metric)
        _require(contrast in CONTRASTS and rate in RATES and metric in PAIRED_METRICS and key not in seen,
                 f"Unexpected paired-difference row {key}")
        seen.add(key)
        a, b = contrast.split(" - ")
        operands = [(read[metric](x), read[metric](y)) for x, y in zip(_group(cells, a, rate), _group(cells, b, rate))]
        derived = [x - y for x, y in operands]
        # Both CSVs print 12 significant digits and the accepted differences were taken before rounding, so the
        # tolerance scales with the operands (a p95 near 1,500 ms carries about 1e-8 ms of rounding).
        tolerance = [1e-12 + 1e-11 * (abs(x) + abs(y)) for x, y in operands]
        saved = [float(row[f"r{rep}"]) for rep in REPEATS]
        _mismatch(all(math.isfinite(s) and abs(s - d) <= t for s, d, t in zip(saved, derived, tolerance)),
                  f"paired {contrast} at {rate}/s for {metric} differs from the 60-cell table")
        stats = _stats(derived)
        _mismatch(all(abs(float(row[k]) - stats[k]) <= max(tolerance) for k in ("median", "min", "max")),
                  f"paired {contrast} at {rate}/s for {metric}: median or range disagrees with its repeats")
        same = all(v > 0 for v in derived) or all(v < 0 for v in derived)
        _mismatch(row["same_sign_all_repeats"] == str(same), f"paired {contrast} at {rate}/s for {metric}: sign flag is wrong")
        if metric in SHOWN_PAIRED_METRICS:  # every row is checked above; the page displays these three
            view.setdefault(contrast, {}).setdefault(str(rate), {})[metric] = {**stats, "same_sign_all_repeats": same}
    _require(len(seen) == len(CONTRASTS) * len(RATES) * len(PAIRED_METRICS), "The paired differences are incomplete")
    return view


def _accounting(cells: dict) -> dict:
    """What the 10% cap allowed and what each deployment actually spent, per repeat; no value is simulated."""
    out = {}
    for c in CONDITIONS:
        out[c] = {}
        for rate in RATES:
            group = _group(cells, c, rate)
            entry = {"cap_applies": c in CAPPED, "offered": [g["offered"] for g in group], "admitted": [g["admitted"] for g in group],
                     "attempts": [g["startlux9b_attempts"] for g in group],
                     "attempts_per_offer": _stats([g["startlux9b_attempts_per_offer"] for g in group]),
                     "cap_final": [g["ledger_cap_final"] for g in group] if c in CAPPED else None}
            if c in PAIRED:
                entry["candidates"] = [g["routing"]["candidates"] for g in group]
                entry["candidate_fraction_of_admitted"] = _stats([g["routing"]["candidates"] / g["admitted"] for g in group])
                entry["rescues"] = [g["routing"]["rescues"] for g in group]
                entry["harms"] = [g["routing"]["harms"] for g in group]
                entry["live_pairs"] = [g["routing"]["live_pairs"] for g in group]
            if c in CAPPED:
                entry["granted"] = [g["routing"]["granted"] for g in group]
                entry["denied"] = [g["routing"]["denied"] for g in group]
                entry["denied_fraction_of_candidates"] = _stats([g["routing"]["denied"] / g["routing"]["candidates"] for g in group])
                entry["granted_at_cap"] = sum(g["routing"]["granted"] == g["ledger_cap_final"] for g in group)
            out[c][str(rate)] = entry
    return out


def _totals(cells: dict, audit: dict) -> dict:
    keys = ("offered", "client_rejected", "errors", "deadlines")
    sums = {k: sum(c[k] for c in cells.values()) for k in keys}
    mine = {"cells": len(cells), "offers": sums["offered"], "client_rejected": sums["client_rejected"],
            "errors": sums["errors"], "deadlines": sums["deadlines"], "unused_reservations": 0}
    _mismatch(mine == {k: STUDY[k] for k in mine}, "the 60-cell totals differ from the accepted study totals")
    _mismatch(audit.get("totals") == mine, "the audit receipt totals differ from the 60-cell table")
    rejecting = sorted(c["cell_id"] for c in cells.values() if c["client_rejected"])
    return {**mine, "admitted": sum(c["admitted"] for c in cells.values()), "audit": dict(mine),
            "rejecting_cells": rejecting, "rejecting_rates": sorted({cells[i]["rate"] for i in rejecting})}


def _audit(audit: dict) -> dict:
    _require(audit.get("schema_version") == 1 and audit.get("status") == AUDIT_STATUS, "The audit receipt is not the accepted PASS")
    gates = audit["gates"]
    _require(isinstance(gates, dict) and len(gates) == AUDIT_GATES
             and all(g["status"] == "PASS" and g["failures"] == 0 and _int(g["checks"]) and g["checks"] > 0 for g in gates.values()),
             "Every independent audit gate must PASS with zero failures")
    checks = sum(g["checks"] for g in gates.values())
    _require(checks == AUDIT_CHECKS, f"The audit receipt holds {checks:,} checks, not the accepted {AUDIT_CHECKS:,}")
    zip_ = audit["integrity"]["zip"]
    _require((zip_["sha256"], zip_["bytes"]) == (STUDY["archive_sha256"], STUDY["archive_bytes"]),
             "The audit receipt names a different serving archive")
    allocation = audit["allocation"]
    _require(allocation["jobs"] == STUDY["allocation"]["jobs"] and len(allocation["hosts"]) == STUDY["allocation"]["hosts"]
             and len(allocation["gpu_cards"]) == STUDY["allocation"]["gpu_cards"], "The audit receipt names another allocation")
    _require(audit["report_rows_reproduced"] == len(CONDITIONS) * len(RATES) and audit["inputs"]["workload"] == STUDY["inputs"]
             and all(p["status"] == "PASS" for p in (audit["preflights"][k] for k in ("direct4b", "direct9b", "pair"))),
             "The audit receipt scope differs from the accepted study")
    return {"status": audit["status"], "gates": len(gates), "checks": checks, "failures": 0,
            "report_rows_reproduced": audit["report_rows_reproduced"], "frozen_files": audit["integrity"]["frozen_files"],
            "allocation": {"job": allocation["jobs"][0], "first_deployment_start": allocation["first_deployment_start"],
                           "last_deployment_stop": allocation["last_deployment_stop"]},
            "preflights": "direct4b, direct9b and pair preflights PASS"}


def _refit(summary: dict) -> dict:
    """The accepted status of the Study 4 full text-head refit, as display facts with their limits."""
    _require(summary.get("schema_version") == 1 and summary.get("status") == REFIT["status"], "The refit summary is not the accepted PASS")
    arrays, inputs = summary["inputs"]["arrays"], summary["inputs"]
    _require((arrays["arrays"], arrays["rows"], arrays["dimension"], arrays["dtype"]) ==
             (REFIT["arrays"], REFIT["rows"], REFIT["dimension"], "<f4") and arrays["all_finite"] is True
             and arrays["ids_match_collection_and_prepared_order"] is True, "The refit arrays differ from the accepted supplement")
    _require(inputs["supplement_archive_sha256"] == REFIT["supplement_sha256"]
             and inputs["compact_bundle_sha256"] == REFIT["compact_bundle_sha256"]
             and inputs["pinned_source"] == {"commit": REFIT["pinned_source_commit"], "files_verified": REFIT["pinned_source_files"]},
             "The refit inputs differ from the accepted archives or pinned source")
    replay, independent = summary["historical_replay"], summary["independent"]
    _require(replay["heads"] == replay["heads_with_equal_iterations"] == REFIT["unique_problems"]
             and replay["score_vectors"] == replay["score_vectors_rank_order_identical"] == REFIT["score_vectors"]
             and independent["newton_converged"] == REFIT["unique_problems"], "The refit replay scope differs from the accepted run")
    _require(len(summary["cells"]) == REFIT["configurations"]
             and all(len(c["selection_correct"]) == 3 for c in summary["cells"].values()), "The refit does not cover the 12 configurations")
    gates = summary["gates"]
    _require(len(gates) == REFIT["gates"] and all(g["status"] == "PASS" and g["failures"] == 0 for g in gates.values()),
             "Every refit gate must PASS")
    _require(len(summary["mutants"]) == REFIT["mutants"] and all(m["caught"] is True for m in summary["mutants"]),
             "Every refit mutant must be rejected")
    metric = summary["metrics"]["eligible_dev"]
    _require(_close(metric["primary_text_minus_front_pp"], REFIT["primary_difference_pp"])
             and all(_close(100 * a, b) for a, b in zip(metric["primary_ci95"], REFIT["primary_ci95_pp"], strict=True)),
             "The refit does not reproduce the accepted primary comparison")
    coefficient = replay["max_abs_coefficient_difference"]
    _require(all(math.isfinite(v) and 0 <= v < 1e-9 for v in (*coefficient.values(), replay["max_score_difference"])),
             "Refit coefficient or score differences are outside the accepted scale")
    limits = summary["limitations"]
    _require(any("regenerating them from the MiniLM weights is outside this check" in s for s in limits),
             "The refit summary must keep its embedding-regeneration limit")
    return {"status": summary["status"], "arrays": arrays["arrays"], "rows": arrays["rows"], "dimension": arrays["dimension"],
            "configurations": REFIT["configurations"], "candidate_pairs": REFIT["candidate_pairs"],
            "serialized_heads": REFIT["serialized_heads"], "unique_problems": replay["heads"],
            "score_vectors": replay["score_vectors"], "rank_orders_identical": replay["score_vectors_rank_order_identical"],
            "bitwise_identical_score_vectors": replay["score_vectors_bitwise_identical"],
            "max_abs_coefficient_difference": dict(coefficient), "max_score_difference": replay["max_score_difference"],
            "newton_converged": independent["newton_converged"], "gates": len(gates),
            "checks": sum(g["checks"] for g in gates.values()), "mutants_rejected": len(summary["mutants"]),
            "primary_difference_pp": metric["primary_text_minus_front_pp"],
            "primary_ci95_pp": [100 * v for v in metric["primary_ci95"]],
            "supplement_sha256": inputs["supplement_archive_sha256"], "compact_bundle_sha256": inputs["compact_bundle_sha256"],
            "pinned_source_commit": inputs["pinned_source"]["commit"], "scope": summary["scope"], "limitations": list(limits)}


def derive(parsed: dict) -> dict:
    """The complete display view, re-derived identically at build and load time."""
    cells = _cells(parsed["cells"])
    view = {
        "schema_version": 1, "kind": KIND, "evidence_type": EVIDENCE_TYPE, "model_calls": 0,
        "study": {**STUDY, "memory": MEMORY, "front_model": "startlux4b", "fallback_model": "startlux9b",
                  "workload_note": "The 1,737 eligible dev inputs of Study 4, already evaluated; repeated offers are workload "
                                   "instances, not new independent quality samples.",
                  "candidate_note": "Chosen after Study 4's results were viewed, from its secondary StartLux-9B fallback result."},
        "design": {"conditions": list(CONDITIONS), "capped": list(CAPPED), "paired": list(PAIRED), "rates": list(RATES),
                   "slos_ms": list(SLOS_MS), "repeats": list(REPEATS), "contrasts": list(CONTRASTS)},
        "cells": cells,
        "summary": _summary(cells, parsed["summary"]),
        "paired": _paired(cells, parsed["paired"]),
        "accounting": _accounting(cells),
        "totals": _totals(cells, parsed["audit"]),
        "audit": _audit(parsed["audit"]),
        "refit": _refit(parsed["refit"]),
        "provenance": {
            "accepted_inputs": {name: {"source": source, "sha256": digest, "fixed_by": RECORDS[record][0]}
                                for name, (source, digest, record, _) in sorted(INPUTS.items())},
            "acceptance_records": {path: digest for path, digest in sorted(RECORDS.values())},
            "serving_archive_sha256": STUDY["archive_sha256"], "serving_source_commit": STUDY["source_commit"],
            "refit_supplement_sha256": REFIT["supplement_sha256"],
            "note": "Copies in accepted/ are byte-identical to the tracked sources; every value in this file is derived "
                    "from them again whenever the bundle is loaded.",
        },
    }
    return view


# Bundle ------------------------------------------------------------------------------------------

def _bundle_files(repo: Path) -> dict[str, bytes]:
    tracked = _Tracked(repo)
    copies = {name: tracked.read(source, digest) for name, (source, digest, _, _) in INPUTS.items()}
    try:
        parsed = _parse(copies)
        view = derive(parsed)
        _cross_check(tracked, parsed, view)
    except _PARSE_ERRORS as exc:
        raise StudyError(f"Accepted sources are malformed: {exc!r}") from exc
    files = {**copies, PAYLOAD: canonical(view) + b"\n"}
    manifest = {"schema_version": 1, "kind": KIND,
                "files": {name: {"sha256": _sha(data), "bytes": len(data)} for name, data in sorted(files.items())},
                "note": "Checksums detect changes; they are not digital signatures. The loader also checks each accepted/ copy "
                        "against the hash its acceptance record fixes and re-derives budget_serving.json from the copies."}
    files[MANIFEST] = canonical(manifest) + b"\n"
    return files


def build(repo_root: Path | str, target_dir: Path | str) -> Path:
    """Create a new portable bundle from the tracked accepted sources; no source file is modified."""
    repo, target = Path(repo_root).resolve(), Path(target_dir).resolve()
    _require(not target.exists(), "Output already exists; choose a new bundle directory")
    for source, *_ in INPUTS.values():
        _require(not target.is_relative_to((repo / source).parent), "Bundle output must stay outside the accepted source directories")
    files = _bundle_files(repo)
    target.mkdir(parents=True, exist_ok=False)
    (target / "accepted").mkdir()
    for name, data in sorted(files.items()):
        (target / name).write_bytes(data)
    return target / PAYLOAD


def _read_portable(directory: Path) -> dict[str, bytes]:
    path = _safe(directory, MANIFEST)
    _require(path.is_file(), f"Portable budget-serving manifest missing: {path}")
    raw = path.read_bytes()
    try:
        manifest = json.loads(raw)
    except ValueError as exc:
        raise StudyError("Invalid portable budget-serving manifest") from exc
    expected = set(INPUTS) | {PAYLOAD}
    _require(isinstance(manifest, dict) and manifest.get("schema_version") == 1 and manifest.get("kind") == KIND
             and isinstance(manifest.get("files"), dict) and set(manifest["files"]) == expected,
             f"Invalid portable budget-serving manifest; it must list exactly {', '.join(sorted(expected))}")
    files = {MANIFEST: raw}
    for name in sorted(expected):
        file = _safe(directory, name)
        _require(file.is_file(), f"Portable file missing: {name}")
        data, entry = file.read_bytes(), manifest["files"][name]
        _require(isinstance(entry, dict) and len(data) == entry.get("bytes") and _sha(data) == entry.get("sha256"),
                 f"Portable file hash/size mismatch: {name}")
        files[name] = data
    return files


def load_bundle(bundle_dir: Path | str) -> dict:
    """Validate the portable bundle without reading anything outside it."""
    files = _read_portable(Path(bundle_dir))
    for name, (source, digest, record, _) in INPUTS.items():
        actual = _sha(files[name])
        _require(actual == digest, f"Accepted input copy differs from the accepted bytes: {name} is a copy of {source} "
                                   f"(fixed by {RECORDS[record][0]} at {_short(digest)}, found {_short(actual)}). "
                                   "Rebuild the bundle from the tracked sources instead of editing it.")
    try:
        view = json.loads(files[PAYLOAD])
    except ValueError as exc:
        raise StudyError("Malformed portable budget-serving data") from exc
    _require(isinstance(view, dict) and view.get("schema_version") == 1 and view.get("kind") == KIND
             and view.get("evidence_type") == EVIDENCE_TYPE, "Unsupported budget-serving evidence schema")
    try:
        expected = canonical(derive(_parse({name: files[name] for name in INPUTS}))) + b"\n"
    except _PARSE_ERRORS as exc:
        raise StudyError("Malformed accepted input copy") from exc
    if files[PAYLOAD] != expected:
        where = _first_difference(view, json.loads(expected)) or "its byte layout"
        raise StudyError(f"Portable view differs from the accepted results at {where}; rebuild the bundle instead of editing it")
    return view


def verify_sources(bundle_dir: Path | str, repo_root: Path | str) -> dict:
    """Strict in-repository check: the tracked accepted sources must still rebuild this bundle byte for byte."""
    files = _read_portable(Path(bundle_dir))
    rebuilt = _bundle_files(Path(repo_root).resolve())
    for name in sorted(rebuilt):
        _require(files.get(name) == rebuilt[name], f"Portable bundle differs from a rebuild from the accepted sources: {name}. "
                                                   "Rebuild into a new directory.")
    return {INPUTS[name][0]: _sha(rebuilt[name]) for name in sorted(INPUTS)}
