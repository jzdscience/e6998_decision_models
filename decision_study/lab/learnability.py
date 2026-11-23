"""Portable, read-only evidence for the ANLI learnability study and the direct-accuracy matrix.

Every number comes from five small tracked files whose SHA-256 values are fixed by acceptance
records: the learnability results and fitting audit, the LLM and CPU accuracy matrices and the
CLINC CPU baseline summary. The portable bundle keeps byte-identical copies of those files next
to a derived view. Loading checks each copy against its accepted hash, derives the view again
from the copies and rejects any difference, so a manifest rehashed after an edit cannot carry
changed numbers. ``verify_sources`` additionally rebuilds the bundle from the tracked sources and
fails when an accepted source has changed. Building needs only tracked files and loading needs
only the bundle. Nothing here fits, selects, thresholds or calls a model, and no raw input text
or evaluation gold is read or shipped.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
from pathlib import Path

from ..common import StudyError, canonical

KIND = "decision-study-learnability-lab"
EVIDENCE_TYPE = "accepted_aggregate_results"
PAYLOAD = "learnability.json"
MANIFEST = "manifest.json"

# Root of trust: the acceptance records, pinned by SHA-256. Each record fixes the inputs it covers.
RECORDS = {
    "learnability": ("records/anli-learnability-2026-11-15-acceptance.json",
                     "7e5614c4ef07bd1e700d4b9cf932080ded4ffde4e7c11d934433037ad41aa999"),
    "direct_matrix": ("records/direct-matrix-formal-2026-11-11-acceptance.json",
                      "2e301b6774834631609f4b520b8030fa50a8f1a436ba5bde9545f8d0fe2f0ef7"),
    "cpu_matrix": ("records/cpu-matrix-2026-11-11-acceptance.json",
                   "d45285bacaa5753c158a388a4817b400e54dca942758b769b50c679c6c08388c"),
    "clinc_cpu": ("records/cheap-baselines-acceptance-2026-11-04.json",
                  "a8669440a7e70c30031cdbb5e35b8d26f3884a54895508d1b2189b1429f9dd37"),
}
# Bundle copy -> (tracked source, accepted SHA-256, fixing record, (record field, entry naming the source)).
INPUTS = {
    "accepted/learnability-results.json": (
        "reports/learnability-2026-11-15/results.json",
        "27bcca5b43a3064a50f20e567342f7dd3d6403761ae1a6a0fa6fe7ab14d1d15b",
        "learnability", ("selected_evidence", "reports/learnability-2026-11-15/results.json")),
    "accepted/learnability-fitting-audit.json": (
        "reports/learnability-2026-11-15/audit/fitting.json",
        "13d9e4e394faa44676304953d22e89f377b976cb07d6164aca4671e52b38c387",
        "learnability", ("selected_evidence", "reports/learnability-2026-11-15/audit/fitting.json")),
    "accepted/direct-matrix.csv": (
        "reports/direct-matrix-2026-11-11/matrix.csv",
        "cdb58fc747be9c4f367d53d14ae673ad24c1599c63f212b34b29cf6797138c6e",
        "direct_matrix", ("evidence_sha256", "matrix.csv")),
    "accepted/cpu-matrix.csv": (
        "reports/cpu-matrix-2026-11-11/matrix.csv",
        "19ee333b80b558cc1ac0b36d3a68563bad0fb414e6e15fbe7fe085b4362564d9",
        "cpu_matrix", ("evidence_sha256", "matrix.csv")),
    "accepted/clinc-cpu-baselines.csv": (
        "reports/cheap-baselines-2026-11-04/summary.csv",
        "641e60466633634cb6622ff7d6574673798fbb587dc2226c4c36579945a052f1",
        "clinc_cpu", ("report_files_sha256", "reports/cheap-baselines-2026-11-04/summary.csv")),
}
# Read while building only, as further cross-checks; neither is copied into the bundle.
STATISTICS_AUDIT = "reports/learnability-2026-11-15/audit/statistics.json"
PROTOCOL = "configs/anli_learnability_full_protocol.json"  # its hash is fixed by the fitting audit

# Study design and the accepted figures from the acceptance record, independent of results.json.
POPULATIONS = ("eligible_dev", "train_holdout")
FALLBACKS = ("qwen9b", "startlux9b")
SIZES = (1800, 6000, 18000)
FEATURES = ("front", "text")
MODES = ("quota", "threshold")
DIRECT = ("startlux4b", "qwen9b", "startlux9b")
REFERENCES = {"confidence": "confidence10", "random": "random10", "oracle_hindsight": "oracle10_hindsight"}
ROLES = {"fitting": (18000, 4813), "selection": (900, 93), "eligible_dev": (1737, 1540), "train_holdout": (1800, 199)}
L2_GRID = (1.0, 0.1, 0.01)
PRIMARY_KEY = ("eligible_dev", "qwen9b", 18000)
SECONDARY_KEY = ("train_holdout", "qwen9b", 18000)
ACCEPTED_PRIMARY = {"difference_pp": 0.921128382268277, "ci95_pp": (-0.11396499238964992, 1.881819621363276),
                    "n": 1737, "direct_front_correct": 1263, "text_correct": 1249, "text_deferred": 173,
                    "text_rescues": 14, "text_harms": 28}
PRACTICAL_REFERENCE_PP = 1.0
BOOTSTRAP = {"replicates": 2000, "seed": 20261113}
STUDY = {"id": "anli-learnability-full-v1", "protocol_revision": 1,
         "source_commit": "41dfb7547698691634fa0e5a4b8f87824436fc8f",
         "archive_sha256": "08d88006855aef956bac8722293e24f333afd6cb4249f400dd9393cdf9649874",
         "formal_predictions": 67311, "omitted_embedding_matrices": 176, "head_records": 72}

DATASETS = (("clinc", 600), ("squad1", 2000), ("squad2", 4000), ("anli", 3200))
LLM_SYSTEMS = ("kev4b", "startlux4b", "startlux9b", "qwen4b", "qwen9b")
CPU_SYSTEMS = {"tfidf400": ("tfidf", 400), "tfidf1600": ("tfidf", 1600),
               "minilm400": ("minilm", 400), "minilm1600": ("minilm", 1600)}
# The eight LLM cells the direct-matrix completion added; every other LLM cell keeps its study status.
MATRIX_COMPLETION = {("startlux9b", "clinc"), ("qwen9b", "clinc"), ("startlux9b", "squad1"), ("qwen9b", "squad1"),
                     ("kev4b", "squad2"), ("startlux9b", "squad2"), ("qwen9b", "squad2"), ("kev4b", "anli")}
SIZE_CONTROL = ("startlux9b", "anli")
CLINC_LLM = {"kev": "kev4b", "qwen": "qwen4b", "startlux": "startlux4b"}
DIRECT_HEADER = ["model", "dataset", "n", "correct", "accuracy", "failures", "source"]
CPU_HEADER = ["recipe", "family", "budget", "dataset", "fit", "n", "correct", "accuracy", "macro_f1", "failures"]
ROUTED = {"accuracy", "correct", "defer_fraction", "deferred", "harms", "n", "net_correct_vs_front", "rescues"}

_PARSE_ERRORS = (KeyError, TypeError, ValueError, ZeroDivisionError, AttributeError, IndexError)


def _require(condition, message):
    if not condition:
        raise StudyError(message)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _short(digest) -> str:
    return f"{digest[:12]}…" if isinstance(digest, str) else repr(digest)


def _safe(root: Path, relative: str) -> Path:
    rel = Path(relative)
    _require(not rel.is_absolute() and ".." not in rel.parts, "Unsafe evidence path")
    path = root / rel
    _require(not any(x.is_symlink() for x in (path, *list(path.parents)[:len(rel.parts) - 1])),
             "Symlink evidence paths are not accepted")
    return path


def _int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _close(a, b) -> bool:
    return (isinstance(a, (int, float)) and not isinstance(a, bool) and math.isfinite(a)
            and math.isclose(a, b, rel_tol=0, abs_tol=1e-12))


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


def _csv(data: bytes, header: list[str] | None, what: str) -> list[dict]:
    reader = csv.DictReader(io.StringIO(data.decode("utf-8")))
    _require(header is None or reader.fieldnames == header, f"{what}: unexpected columns {reader.fieldnames}")
    return list(reader)


def _parse(copies: dict[str, bytes]) -> dict:
    return {"results": json.loads(copies["accepted/learnability-results.json"]),
            "fitting": json.loads(copies["accepted/learnability-fitting-audit.json"]),
            "direct": _csv(copies["accepted/direct-matrix.csv"], DIRECT_HEADER, "Direct matrix"),
            "cpu": _csv(copies["accepted/cpu-matrix.csv"], CPU_HEADER, "CPU matrix"),
            "clinc": _csv(copies["accepted/clinc-cpu-baselines.csv"], None, "CLINC CPU baselines")}


def _mismatch(condition, message):
    _require(condition, "Accepted summary mismatch: " + message)


def _cross_check(tracked: _Tracked, parsed: dict):
    """Build-time agreement between the copied inputs and the acceptance records that fix them."""
    acceptance = tracked.records["learnability"]
    _mismatch(acceptance.get("status") == "PASS_PACKAGED_EVIDENCE_AND_INDEPENDENT_AUDITS",
              "learnability acceptance is not PASS")
    _mismatch({k: (acceptance["split_counts"][k], acceptance["split_premise_groups"][k]) for k in ROLES} == ROLES,
              "learnability data roles differ from the acceptance record")
    _mismatch(acceptance["archive"]["zip_sha256"] == STUDY["archive_sha256"]
              and acceptance["source_commit"] == STUDY["source_commit"]
              and acceptance["formal_predictions"] == STUDY["formal_predictions"],
              "learnability archive, source commit or prediction count differs from the acceptance record")
    accepted = acceptance["primary"]
    _mismatch((accepted["population"], accepted["fallback"], accepted["fitting_labels"], accepted["n"]) ==
              ("eligible_dev", "qwen9b", 18000, ACCEPTED_PRIMARY["n"]) and accepted["contrast"] == "text minus front",
              "the acceptance record names a different primary comparison")
    _mismatch(_close(accepted["accuracy_difference_pp"], ACCEPTED_PRIMARY["difference_pp"])
              and all(_close(a, b) for a, b in zip(accepted["ci95_pp"], ACCEPTED_PRIMARY["ci95_pp"], strict=True)),
              "the acceptance record's primary estimate or interval differs from the pinned values")
    results = parsed["results"]["eligible_dev"]
    comparison = results["comparisons"]["qwen9b/n18000"]
    _mismatch(_close(100 * comparison["accuracy_difference"], accepted["accuracy_difference_pp"])
              and all(_close(100 * a, b) for a, b in zip(comparison["interval"]["ci95"], accepted["ci95_pp"], strict=True)),
              "results.json primary estimate or interval differs from the acceptance record")
    _mismatch(results["cells"]["qwen9b/n18000/text"] == accepted["text_route"]
              and results["baselines"]["direct_startlux4b"] == accepted["direct_startlux4b"],
              "results.json primary text route or direct StartLux-4B differs from the acceptance record")
    statistics = json.loads(tracked.read(STATISTICS_AUDIT, acceptance["selected_evidence"][STATISTICS_AUDIT]))
    _mismatch(statistics.get("status") == "PASS_INDEPENDENT_NUMERICAL_AUDIT", "statistics audit is not PASS")
    for population in POPULATIONS:
        main, saved = statistics["populations"][population]["main"], parsed["results"][population]["comparisons"]["qwen9b/n18000"]
        _mismatch(main["accuracy_difference"] == saved["accuracy_difference"] and main["interval"] == saved["interval"]
                  and main["primary"] is saved["primary"] and statistics["populations"][population]["n"] == ROLES[population][0],
                  f"independent statistics audit differs from results.json for {population}")
    fitting = parsed["fitting"]
    protocol = json.loads(tracked.read(PROTOCOL, fitting["protocol"]["config_sha256"]))
    _mismatch(protocol["evaluation"]["minimum_useful_difference_pp"] == PRACTICAL_REFERENCE_PP
              and {k: protocol["evaluation"]["bootstrap"][k] for k in BOOTSTRAP} == BOOTSTRAP
              and tuple(protocol["modeling"]["l2_grid"]) == L2_GRID
              and protocol["protocol"] == STUDY["id"] and protocol["revision"] == STUDY["protocol_revision"],
              "the frozen protocol differs from the pinned design")
    direct = tracked.records["direct_matrix"]
    _mismatch(direct.get("status") == "COMPLETE_INDEPENDENTLY_VERIFIED_AND_RESCORED" and len(direct["matrix"]) == 20,
              "direct-matrix acceptance is incomplete")
    for row in parsed["direct"]:
        saved = direct["matrix"][f'{row["model"]}-{row["dataset"]}']
        _mismatch((saved["n"], saved["correct"], saved["accuracy"], saved["failures"], saved["source"]) ==
                  (int(row["n"]), int(row["correct"]), float(row["accuracy"]), int(row["failures"]), row["source"]),
                  f'direct matrix cell {row["model"]}/{row["dataset"]} differs from its acceptance record')
    cpu = tracked.records["cpu_matrix"]
    _mismatch(cpu.get("status") == "COMPLETE_INDEPENDENTLY_VERIFIED_AND_RESCORED" and len(cpu["cells"]) == 12,
              "CPU-matrix acceptance is incomplete")
    for row in parsed["cpu"]:
        saved = cpu["cells"][f'{row["recipe"]}-{row["dataset"]}']
        _mismatch((saved["n"], saved["correct"], saved["accuracy"], saved["failures"], saved["family"], saved["budget"]) ==
                  (int(row["n"]), int(row["correct"]), float(row["accuracy"]), int(row["failures"]), row["family"], int(row["budget"])),
                  f'CPU matrix cell {row["recipe"]}/{row["dataset"]} differs from its acceptance record')
    clinc = tracked.records["clinc_cpu"]["main_test_summary"]
    for row in parsed["clinc"]:
        saved = clinc[row["model"]]
        _mismatch((saved["correct"], saved["count"], saved["accuracy"]) ==
                  (int(row["main_correct"]), int(row["main_count"]), float(row["main_accuracy"])),
                  f'CLINC baseline {row["model"]} differs from its acceptance record')
    from .followups import EXPECTED_SOURCES, FOLLOWUP_MANIFEST, SIZE_EVALUATION
    manifest = json.loads(tracked.read(*FOLLOWUP_MANIFEST))["sha256"]
    _mismatch(manifest.get(SIZE_EVALUATION) == EXPECTED_SOURCES[SIZE_EVALUATION],
              "the follow-up report manifest does not fix the size-control evaluation")
    size = json.loads(tracked.read(SIZE_EVALUATION, EXPECTED_SOURCES[SIZE_EVALUATION]))
    matrix = next(r for r in parsed["direct"] if (r["model"], r["dataset"]) == SIZE_CONTROL)
    _mismatch(size["status"] == "complete" and size["n"] == int(matrix["n"])
              and size["direct"]["startlux9b"]["correct"] == int(matrix["correct"]),
              "StartLux-9B on ANLI differs from the accepted size control")


# Derived view ------------------------------------------------------------------------------------

def _routed(m: dict, n: int, front_correct: int, quota: int | None, where: str) -> dict:
    _require(isinstance(m, dict) and set(m) == ROUTED, f"{where}: unexpected result fields")
    counts = ("correct", "deferred", "rescues", "harms")
    _require(m["n"] == n and all(_int(m[k]) and 0 <= m[k] <= n for k in counts) and _int(m["net_correct_vs_front"]),
             f"{where}: invalid counts")
    _require(_close(m["accuracy"], m["correct"] / n) and _close(m["defer_fraction"], m["deferred"] / n),
             f"{where}: accuracy or handoff fraction disagrees with its counts")
    _require(m["net_correct_vs_front"] == m["rescues"] - m["harms"] and m["correct"] == front_correct + m["net_correct_vs_front"],
             f"{where}: rescues minus harms must equal the change from direct StartLux-4B")
    _require(m["rescues"] + m["harms"] <= m["deferred"], f"{where}: more changed answers than handoffs")
    if quota is not None:
        _require(m["deferred"] == quota, f"{where}: an exact-quota result must hand off floor(0.1 × {n}) = {quota}")
    return {"correct": m["correct"], "n": n, "accuracy": m["correct"] / n, "deferred": m["deferred"],
            "defer_fraction": m["deferred"] / n, "rescues": m["rescues"], "harms": m["harms"],
            "net_correct_vs_front": m["net_correct_vs_front"]}


def _configurations(fitting: dict) -> dict:
    _require(fitting.get("status") == "PASS_WITH_STATED_SCOPE_LIMITS", "Fitting audit is not the accepted PASS receipt")
    roles = fitting["data_roles"]
    _require({k: (roles[k]["count"], roles[k]["premise_groups"]) for k in ROLES} == ROLES,
             "Fitting audit data roles differ from the accepted study")
    _require(fitting["fitting"]["cells"] == 12 and fitting["fitting"]["head_records"] == STUDY["head_records"]
             and fitting["embeddings"]["receipt_count"] == STUDY["omitted_embedding_matrices"]
             and fitting["embeddings"]["numeric_text_vectors_replayed"] is False,
             "Fitting audit scope differs from the accepted study")
    selection_n = ROLES["selection"][0]
    cap = selection_n // 10
    summary = fitting["fitting"]["cells_summary"]
    keys = [f"{fb}/n{size}/{feat}" for fb in FALLBACKS for size in SIZES for feat in FEATURES]
    _require(sorted(summary) == sorted(keys), "Fitting audit configuration inventory differs from the 12 accepted configurations")
    out = {}
    for key in keys:
        s, t = summary[key], summary[key]["deployment_threshold"]
        scores = s["selection_correct"]
        _require(len(scores) == len(L2_GRID) and all(_int(v) and 0 <= v <= selection_n for v in scores),
                 f"{key}: invalid selection counts")
        _require(s["selected_index"] == scores.index(max(scores)) and s["selected_l2"] == L2_GRID[s["selected_index"]],
                 f"{key}: selected L2 does not follow the frozen rule (most selection-correct, ties to the larger L2)")
        _require(_int(t["deferred"]) and 0 <= t["deferred"] <= cap and _int(t["net_correct"]),
                 f"{key}: frozen threshold exceeds the 10% selection-set cap")
        _require((t["threshold"] is None) == (t["deferred"] == 0), f"{key}: threshold and selection handoffs disagree")
        fb, size, feat = key.split("/")
        out[key] = {"fallback": fb, "labels": int(size[1:]), "features": feat, "selected_l2": s["selected_l2"],
                    "selection_correct_by_l2": scores,
                    "threshold": {"selection_n": selection_n, "selection_cap": cap, "selection_deferred": t["deferred"],
                                  "selection_fraction": t["deferred"] / selection_n,
                                  "selection_net_correct": t["net_correct"], "value": t["threshold"]}}
    return out


def _population(name: str, r: dict) -> dict:
    n, groups = ROLES[name]
    _require(r.get("split") == name and r.get("n") == n, f"{name}: population size differs from the accepted {n:,}")
    quota = n // 10
    baselines = r["baselines"]
    _require(set(baselines) == {f"direct_{m}" for m in DIRECT} | {f"{fb}/{k}" for fb in FALLBACKS for k in REFERENCES.values()},
             f"{name}: baseline inventory differs from the accepted results")
    direct = {}
    for model in DIRECT:
        b = baselines[f"direct_{model}"]
        _require(set(b) == {"accuracy", "correct", "n"} and b["n"] == n and _int(b["correct"]) and 0 <= b["correct"] <= n
                 and _close(b["accuracy"], b["correct"] / n), f"{name}/direct_{model}: invalid direct result")
        direct[model] = {"correct": b["correct"], "n": n, "accuracy": b["correct"] / n}
    front = direct["startlux4b"]["correct"]
    references = {fb: {ref: _routed(baselines[f"{fb}/{key}"], n, front, quota, f"{name}/{fb}/{key}")
                       for ref, key in REFERENCES.items()} for fb in FALLBACKS}
    _require(all(references[fb]["oracle_hindsight"]["harms"] == 0 for fb in FALLBACKS), f"{name}: a hindsight oracle cannot harm")
    keys = [f"{fb}/n{size}/{feat}" for fb in FALLBACKS for size in SIZES for feat in FEATURES]
    _require(sorted(r["cells"]) == sorted(keys), f"{name}: configuration inventory differs from the 12 accepted configurations")
    cells = {}
    for key in keys:
        c = r["cells"][key]
        _require(set(c) == ROUTED | {"deployment_threshold_result"}, f"{name}/{key}: unexpected result fields")
        fb, size, feat = key.split("/")
        cells[key] = {"fallback": fb, "labels": int(size[1:]), "features": feat,
                      "quota": _routed({k: c[k] for k in ROUTED}, n, front, quota, f"{name}/{key}/quota"),
                      "threshold": _routed(c["deployment_threshold_result"], n, front, None, f"{name}/{key}/threshold")}
    pairs = [f"{fb}/n{size}" for fb in FALLBACKS for size in SIZES]
    _require(sorted(r["comparisons"]) == sorted(pairs), f"{name}: comparison inventory differs from the accepted results")
    comparisons = {}
    for key in pairs:
        c = r["comparisons"][key]
        fb, size = key.split("/")
        _require(c["front_cell"] == f"{key}/front" and c["text_cell"] == f"{key}/text", f"{name}/{key}: comparison arms mismatch")
        delta = cells[f"{key}/text"]["quota"]["correct"] - cells[f"{key}/front"]["quota"]["correct"]
        _require(_close(c["accuracy_difference"], delta / n), f"{name}/{key}: difference disagrees with the two quota results")
        is_primary, is_secondary = (name, fb, int(size[1:])) == PRIMARY_KEY, (name, fb, int(size[1:])) == SECONDARY_KEY
        _require(c["primary"] is is_primary,
                 f"{name}/{key}: only eligible dev, Qwen3.5-9B, 18,000 labels is the primary comparison")
        entry = {"fallback": fb, "labels": int(size[1:]), "difference": c["accuracy_difference"], "difference_correct": delta,
                 "role": "primary" if is_primary else "secondary" if is_secondary else "descriptive",
                 "interval": None, "round_weight_sensitivity": None}
        if is_primary or is_secondary:
            _require(set(c) == {"accuracy_difference", "front_cell", "text_cell", "primary", "interval",
                                "official_round_weight_sensitivity", "weighting_limit"},
                     f"{name}/{key}: the prespecified comparison lacks its interval")
            iv = c["interval"]
            lo, hi = iv["ci95"]
            _require(iv["status"] == "PASS" and iv["replicates"] == BOOTSTRAP["replicates"] and iv["seed"] == BOOTSTRAP["seed"]
                     and iv["premise_groups"] == groups and _close(lo, lo) and _close(hi, hi)
                     and lo <= c["accuracy_difference"] <= hi, f"{name}/{key}: invalid interval")
            entry["interval"] = {"ci95": [lo, hi], "replicates": iv["replicates"], "seed": iv["seed"],
                                 "premise_groups": iv["premise_groups"], "scope": iv["scope"]}
            entry["round_weight_sensitivity"] = c["official_round_weight_sensitivity"]
        else:
            _require(set(c) == {"accuracy_difference", "front_cell", "text_cell", "primary"},
                     f"{name}/{key}: only the prespecified Qwen3.5-9B/18,000 comparison carries an interval")
        comparisons[key] = entry
    return {"n": n, "premise_groups": groups, "role": "primary" if name == "eligible_dev" else "secondary",
            "quota": {"deferred": quota, "fraction": quota / n}, "direct": direct, "references": references,
            "cells": cells, "comparisons": comparisons, "frozen_scores_sha256": r["frozen_scores_sha256"]}


def _primary(populations: dict) -> dict:
    def contrast(name):
        pop = populations[name]
        c = pop["comparisons"]["qwen9b/n18000"]
        text, front = pop["cells"]["qwen9b/n18000/text"]["quota"], pop["cells"]["qwen9b/n18000/front"]["quota"]
        return {"population": name, "n": pop["n"], "premise_groups": pop["premise_groups"],
                "difference_pp": 100 * c["difference"], "ci95_pp": [100 * v for v in c["interval"]["ci95"]],
                "difference_correct": c["difference_correct"], "round_weight_sensitivity_pp": 100 * c["round_weight_sensitivity"],
                "text": {k: text[k] for k in ("correct", "accuracy", "deferred", "rescues", "harms")},
                "front": {k: front[k] for k in ("correct", "accuracy", "deferred", "rescues", "harms")},
                "direct_front_model": pop["direct"]["startlux4b"]}
    view = {"fallback": "qwen9b", "labels": 18000, "mode": "quota", "contrast": "text minus front",
            "practical_reference_pp": PRACTICAL_REFERENCE_PP, **BOOTSTRAP,
            **contrast("eligible_dev"), "secondary": contrast("train_holdout")}
    a = ACCEPTED_PRIMARY
    _mismatch(_close(view["difference_pp"], a["difference_pp"])
              and all(_close(x, y) for x, y in zip(view["ci95_pp"], a["ci95_pp"], strict=True))
              and (view["n"], view["direct_front_model"]["correct"], view["text"]["correct"], view["text"]["deferred"],
                   view["text"]["rescues"], view["text"]["harms"]) ==
              (a["n"], a["direct_front_correct"], a["text_correct"], a["text_deferred"], a["text_rescues"], a["text_harms"]),
              "the primary comparison differs from the acceptance record")
    return view


def _matrix(direct_rows: list[dict], cpu_rows: list[dict], clinc_rows: list[dict]) -> dict:
    sizes = dict(DATASETS)
    cells = {}

    def add(system, dataset, n, correct, accuracy, retrospective, origin):
        key = f"{system}/{dataset}"
        _require(key not in cells, f"Duplicate accuracy cell {key}")
        _require(n == sizes[dataset] and 0 <= correct <= n and math.isclose(accuracy, correct / n, rel_tol=0, abs_tol=1e-15),
                 f"Accuracy cell {key} disagrees with its counts or test-set size")
        cells[key] = {"system": system, "dataset": dataset, "n": n, "correct": correct, "accuracy": correct / n,
                      "retrospective": retrospective, "origin": origin}

    _require(len(direct_rows) == 20, "The direct matrix must hold the 20 accepted LLM cells")
    for row in direct_rows:
        model, dataset, source = row["model"], row["dataset"], row["source"]
        _require(model in LLM_SYSTEMS and dataset in sizes and int(row["failures"]) == 0
                 and source in {"historical_reference", "new_retrospective"}, f"Unexpected direct-matrix row {model}/{dataset}")
        _require((source == "new_retrospective") == ((model, dataset) in MATRIX_COMPLETION),
                 f"Retrospective scope of {model}/{dataset} differs from the accepted direct matrix")
        origin = ("matrix_completion" if source == "new_retrospective" else
                  "size_control" if (model, dataset) == SIZE_CONTROL else "study")
        add(model, dataset, int(row["n"]), int(row["correct"]), float(row["accuracy"]), origin != "study", origin)
    _require(len(cpu_rows) == 12, "The CPU matrix must hold the 12 accepted SQuAD and ANLI cells")
    for row in cpu_rows:
        recipe, dataset = row["recipe"], row["dataset"]
        _require(recipe in CPU_SYSTEMS and dataset in {"squad1", "squad2", "anli"} and int(row["failures"]) == 0
                 and (row["family"], int(row["budget"])) == CPU_SYSTEMS[recipe], f"Unexpected CPU-matrix row {recipe}/{dataset}")
        add(recipe, dataset, int(row["n"]), int(row["correct"]), float(row["accuracy"]), True, "cpu_matrix")
    clinc = {row["model"]: row for row in clinc_rows}
    _require(set(CPU_SYSTEMS) | set(CLINC_LLM) <= set(clinc), "CLINC baseline summary lacks an accepted row")
    for recipe in CPU_SYSTEMS:
        row = clinc[recipe]
        add(recipe, "clinc", int(row["main_count"]), int(row["main_correct"]), float(row["main_accuracy"]), True, "clinc_cpu")
    for name, model in CLINC_LLM.items():
        _require(int(clinc[name]["main_correct"]) == cells[f"{model}/clinc"]["correct"],
                 f"CLINC baseline summary and direct matrix disagree on {model}")
    systems = list(LLM_SYSTEMS) + list(CPU_SYSTEMS)
    _require(sorted(cells) == sorted(f"{s}/{d}" for s in systems for d, _ in DATASETS), "Accuracy matrix is incomplete")
    retro = {kind: sum(c["retrospective"] for c in cells.values() if (c["system"] in CPU_SYSTEMS) == (kind == "cpu"))
             for kind in ("llm", "cpu")}
    _require(retro == {"llm": 9, "cpu": 16}, "Retrospective scope differs from the accepted matrices")
    return {"datasets": [{"id": d, "n": n} for d, n in DATASETS], "llm_systems": list(LLM_SYSTEMS),
            "cpu_systems": list(CPU_SYSTEMS), "cells": cells, "retrospective_cells": retro}


def derive(parsed: dict) -> dict:
    """The complete display view, re-derived identically at build and load time."""
    results = parsed["results"]
    _require(isinstance(results, dict) and set(results) == set(POPULATIONS),
             "Learnability results must hold exactly the eligible dev and train-source holdout populations")
    populations = {name: _population(name, results[name]) for name in POPULATIONS}
    return {
        "schema_version": 1, "kind": KIND, "evidence_type": EVIDENCE_TYPE, "model_calls": 0,
        "study": {**STUDY, "front_model": "startlux4b", "roles": {k: {"n": n, "premise_groups": g} for k, (n, g) in ROLES.items()},
                  "configurations": 12, "l2_grid": list(L2_GRID), "bootstrap": BOOTSTRAP,
                  "practical_reference_pp": PRACTICAL_REFERENCE_PP},
        "design": {"populations": list(POPULATIONS), "fallbacks": list(FALLBACKS), "fitting_labels": list(SIZES),
                   "features": list(FEATURES), "modes": list(MODES), "references": list(REFERENCES)},
        "configurations": _configurations(parsed["fitting"]),
        "populations": populations,
        "primary": _primary(populations),
        "matrix": _matrix(parsed["direct"], parsed["cpu"], parsed["clinc"]),
        "provenance": {
            "accepted_inputs": {name: {"source": source, "sha256": digest, "fixed_by": RECORDS[record][0]}
                                for name, (source, digest, record, _) in sorted(INPUTS.items())},
            "acceptance_records": {path: digest for path, digest in sorted(RECORDS.values())},
            "learnability_archive_sha256": STUDY["archive_sha256"],
            "frozen_scores_sha256": {name: populations[name]["frozen_scores_sha256"] for name in POPULATIONS},
            "note": "Copies in accepted/ are byte-identical to the tracked sources; every value in this file is derived "
                    "from them again whenever the bundle is loaded.",
        },
    }


# Bundle ------------------------------------------------------------------------------------------

def _bundle_files(repo: Path) -> dict[str, bytes]:
    tracked = _Tracked(repo)
    copies = {name: tracked.read(source, digest) for name, (source, digest, _, _) in INPUTS.items()}
    try:
        parsed = _parse(copies)
        _cross_check(tracked, parsed)
        view = derive(parsed)
    except _PARSE_ERRORS as exc:
        raise StudyError(f"Accepted sources are malformed: {exc!r}") from exc
    files = {**copies, PAYLOAD: canonical(view) + b"\n"}
    manifest = {"schema_version": 1, "kind": KIND,
                "files": {name: {"sha256": _sha(data), "bytes": len(data)} for name, data in sorted(files.items())},
                "note": "Checksums detect changes; they are not digital signatures. The loader also checks each accepted/ copy "
                        "against the hash its acceptance record fixes and re-derives learnability.json from the copies."}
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
    _require(path.is_file(), f"Portable learnability manifest missing: {path}")
    raw = path.read_bytes()
    try:
        manifest = json.loads(raw)
    except ValueError as exc:
        raise StudyError("Invalid portable learnability manifest") from exc
    expected = set(INPUTS) | {PAYLOAD}
    _require(isinstance(manifest, dict) and manifest.get("schema_version") == 1 and manifest.get("kind") == KIND
             and isinstance(manifest.get("files"), dict) and set(manifest["files"]) == expected,
             f"Invalid portable learnability manifest; it must list exactly {', '.join(sorted(expected))}")
    files = {MANIFEST: raw}
    for name in sorted(expected):
        file = _safe(directory, name)
        _require(file.is_file(), f"Portable file missing: {name}")
        data, entry = file.read_bytes(), manifest["files"][name]
        _require(isinstance(entry, dict) and len(data) == entry.get("bytes") and _sha(data) == entry.get("sha256"),
                 f"Portable file hash/size mismatch: {name}")
        files[name] = data
    return files


def _first_difference(a, b, path="$"):
    if type(a) is not type(b):
        return path
    if isinstance(a, dict):
        for key in sorted(set(a) | set(b)):
            if key not in a or key not in b:
                return f"{path}.{key}"
            found = _first_difference(a[key], b[key], f"{path}.{key}")
            if found:
                return found
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path} (length)"
        for i, (x, y) in enumerate(zip(a, b)):
            found = _first_difference(x, y, f"{path}[{i}]")
            if found:
                return found
        return None
    return None if a == b else path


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
        raise StudyError("Malformed portable learnability data") from exc
    _require(isinstance(view, dict) and view.get("schema_version") == 1 and view.get("kind") == KIND
             and view.get("evidence_type") == EVIDENCE_TYPE, "Unsupported learnability evidence schema")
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
