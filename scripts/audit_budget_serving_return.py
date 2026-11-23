#!/usr/bin/env python3
"""Independent offline audit of the returned StartLux 4B -> 9B budget-serving study (2026-11-18).

Reads Root's read-only extraction of the returned archive and recomputes, without
importing project code or calling the official evaluation: archive/freeze/evaluation
receipt bindings, the eligible-dev gold subset, schedule coverage, per-offer timing,
live router gains from raw 4B probabilities, random flags, the causal budget ledger and
fallback journal for every cell, all reported service/quality metrics, per-repeat paired
differences, and lifecycle receipts (preflights, fresh starts, stops, GPU memory,
session timing). Writes a JSON receipt and CSV tables to a new output directory.
Exit 0: every gate passes; 1: evidence/audit failure; 2: missing prerequisite.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import random
import statistics
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ZIP_SHA256, ZIP_BYTES, ZIP_MEMBERS = "a7ea868624abb356b9dc627bd180610f7098a890199ac5f2d001edb58225f939", 96952826, 1664
FREEZE_SHA256 = "5842561d614220580f4dc68bd00da3e702e79b7fe23d18fe1026311e58ce0b7f"
RESULTS_SHA256 = "d7c2e7df346682e629063cf5692ad95c5e057ccc3641efaab858074a58fe8efe"
GOLD_SHA256 = "d5ca013d206caa7c47004da95f294fd116e125d4b126c5f963c4babbfc7dcea6"
MODELS_SHA256 = "7f0cf28ad22de16b0e4b292e2ba75f1f457371eda1ba2161f5f92f5e3c4bc0df"
THRESHOLD = 0.027109315183045934
MANIFEST_FILES, FROZEN_FILES, CELLS, OFFERS = 1663, 1647, 60, 269195
CONDITIONS = ("direct4b", "direct9b", "threshold", "budget", "random")
PAIR, CAPPED = ("threshold", "budget", "random"), ("budget", "random")
ROLE = {"direct4b": "startlux4b", "direct9b": "startlux9b"}
MEMORY = {"direct4b": {"startlux4b": "0.9"}, "direct9b": {"startlux9b": "0.9"},
          **{c: {"startlux4b": "0.4", "startlux9b": "0.5"} for c in PAIR}}
RATES, REPEATS, DURATION, SLOS, WORKERS, INFLIGHT = (10, 20, 40, 80), 3, 120, (500, 1000), 16, 64
LABELS = ("entailment", "neutral", "contradiction")
SEED = 20261116
SCORE_TOLERANCE, TIME_TOLERANCE_MS = 1e-9, 1e-6


class AuditError(RuntimeError):
    pass


class PrerequisiteError(AuditError):
    pass


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def load(path):
    return json.loads(Path(path).read_bytes())


def jsonl(path):
    return [json.loads(line) for line in Path(path).read_bytes().splitlines() if line.strip()]


def quantile(values, q):
    """Linear interpolation between order statistics (Hyndman-Fan type 7)."""
    if not values:
        return None
    ordered = sorted(values)
    h = (len(ordered) - 1) * q
    low = math.floor(h)
    return ordered[low] + (h - low) * (ordered[min(low + 1, len(ordered) - 1)] - ordered[low])


class Gates:
    def __init__(self):
        self.entries = {}

    def check(self, gate, ok, message):
        entry = self.entries.setdefault(gate, {"checks": 0, "failures": 0, "examples": []})
        entry["checks"] += 1
        if not ok:
            entry["failures"] += 1
            if len(entry["examples"]) < 20:
                entry["examples"].append(str(message))
        return bool(ok)

    def failures(self):
        return sum(e["failures"] for e in self.entries.values())

    def summary(self):
        return {k: {**v, "status": "PASS" if not v["failures"] else "FAIL"} for k, v in sorted(self.entries.items())}


def check_integrity(root, zip_path, gates):
    """Manifest, freeze and evaluation receipts, recomputed from bytes."""
    out = {}
    if zip_path is not None:
        out["zip"] = {"sha256": sha256_file(zip_path), "bytes": Path(zip_path).stat().st_size}
        gates.check("archive_identity", out["zip"] == {"sha256": ZIP_SHA256, "bytes": ZIP_BYTES}, "joined archive SHA/bytes")
    document = load(root / "BUNDLE_MANIFEST.json")
    gates.check("archive_inventory", document["kind"] == "result" and document["protocol"] == "anli-budget-serving-v1"
                and document["revision"] == 1, "manifest identity")
    manifest = document["files"]
    present = {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file() and p.name != ".DS_Store"}
    gates.check("archive_inventory", len(manifest) == MANIFEST_FILES and present == set(manifest) | {"BUNDLE_MANIFEST.json"},
                f"manifest {len(manifest)} vs present {len(present)}")
    bad = [n for n, item in manifest.items() if (root / n).stat().st_size != item["bytes"] or sha256_file(root / n) != item["sha256"]]
    gates.check("archive_inventory", not bad, f"changed files: {bad[:5]}")
    freeze = load(root / "freeze.json")
    gates.check("freeze_binding", sha256_file(root / "freeze.json") == FREEZE_SHA256 and len(freeze["files"]) == FROZEN_FILES
                and freeze["status"] == "FROZEN" and freeze["gold_labels_parsed"] is False and len(freeze["cells"]) == CELLS
                and freeze["frozen_at"] < load(root / "evaluation/access.json")["at"], "freeze SHA/count/order before gold access")
    frozen_bad = [n for n, h in freeze["files"].items() if sha256_file(root / n) != h]
    gates.check("freeze_binding", not frozen_bad, f"frozen files changed: {frozen_bad[:5]}")
    complete, access = load(root / "evaluation/complete.json"), load(root / "evaluation/access.json")
    bindings = {"freeze_sha256": "freeze.json", "access_sha256": "evaluation/access.json", "gold_sha256": "evaluation/gold.json",
                "results_sha256": "evaluation/results.json", "preserved_source_gold_sha256": "evaluation/source-gold.json"}
    gates.check("evaluation_binding", all(complete[k] == sha256_file(root / v) for k, v in bindings.items())
                and access["freeze_sha256"] == FREEZE_SHA256 and complete["results_sha256"] == RESULTS_SHA256
                and complete["source_gold_sha256"] == GOLD_SHA256, "evaluation receipt chain")
    out.update(manifest_files=len(manifest), frozen_files=len(freeze["files"]), freeze_sha256=FREEZE_SHA256,
               extra_local_files=sorted(p.name for p in root.rglob(".DS_Store")) and "Finder .DS_Store only")
    return out, freeze


def check_inputs(root, study4, gates):
    """Gold subset, workload and frozen policy; optionally bound to the Study 4 overlay bytes."""
    workload = load(root / "inputs/workload.json")
    ids = [row["sample_id"] for row in workload]
    source_gold = load(root / "evaluation/source-gold.json")
    gold = {sid: source_gold[sid] for sid in ids}
    gates.check("gold_subset", sha256_file(root / "evaluation/source-gold.json") == GOLD_SHA256 and len(source_gold) == 3537
                and len(ids) == len(set(ids)) == 1737 and gold == load(root / "evaluation/gold.json"), "eligible-dev gold subset")
    policy = load(root / "inputs/policy.json")
    picked = policy["cell"]["candidates"][policy["cell"]["selected_index"]]
    gates.check("frozen_policy", policy["policy"]["threshold"] == THRESHOLD and policy["binding"]["models_sha256"] == MODELS_SHA256
                and policy["cell"]["selected_index"] == 2 and picked["l2"] == 0.01, "policy identity")
    out = {"workload": len(ids), "gold_labels": dict(Counter(gold.values())), "study4_cross_check": None}
    if study4 is not None:
        models = study4 / "fitting/models.json"
        examples = [json.loads(line) for line in (study4 / "data/examples.jsonl").read_bytes().splitlines() if line.strip()]
        cell = load(models)["cells"]["startlux9b/n18000/front"]
        ok = (sha256_file(models) == MODELS_SHA256 and sha256_file(study4 / "sealed/evaluation_gold.json") == GOLD_SHA256
              and [r["sample_id"] for r in examples if r["split"] == "eligible_dev"] == ids
              and cell["candidates"][2] == picked and cell["deployment_threshold"]["threshold"] == THRESHOLD)
        gates.check("study4_binding", ok, "workload/gold/policy differ from the accepted Study 4 bytes")
        out["study4_cross_check"] = "PASS" if ok else "FAIL"
    return {row["sample_id"]: row for row in workload}, gold, picked, out


def head_probability(head, x):
    beta = np.asarray(head["coefficients"], dtype=float)
    z = beta[0] + ((x - np.asarray(head["mean"])) / np.asarray(head["scale"])) @ beta[1:]
    return 0.5 * (1.0 + np.tanh(0.5 * z))


def live_gain(picked, state, prediction, probabilities):
    """Seven front features from the actual 4B answer -> fallback minus local correctness probability."""
    x = np.zeros((1, 7))
    x[0, :3] = [probabilities[label] for label in LABELS]
    x[0, 3 + LABELS.index(prediction)] = 1.0
    x[0, 6] = math.log1p(len(state))
    return float(head_probability(picked["fallback_head"], x)[0] - head_probability(picked["local_head"], x)[0])


def regenerate_flags(label, count):
    rng = random.Random(f"{SEED}:random-candidates:{label}")
    return [int(rng.random() < 0.1) for _ in range(count)]


def check_schedule(rows, schedule, examples, gates, cell_id):
    gates.check("schedule_coverage", [r["offer_id"] for r in rows] == [s["offer_id"] for s in schedule] == list(range(len(schedule)))
                and all(r["sample_id"] == s["sample_id"] and r["arrival_seconds"] == s["arrival_seconds"] for r, s in zip(rows, schedule)),
                f"{cell_id}: traces do not cover the schedule exactly")
    arrivals = [s["arrival_seconds"] for s in schedule]
    gates.check("schedule_coverage", all(0 <= a < DURATION for a in arrivals) and arrivals == sorted(arrivals)
                and all(s["sample_id"] in examples for s in schedule), f"{cell_id}: schedule window/order/IDs")
    cycle = len(examples)
    full = [schedule[i:i + cycle] for i in range(0, len(schedule) - cycle + 1, cycle)]
    gates.check("schedule_coverage", all(len({s["sample_id"] for s in block}) == cycle for block in full),
                f"{cell_id}: complete input cycles repeat an ID")


def check_row(row, condition, examples, picked, flags, gates, cell_id):
    """Timing, stage, final-answer and routing consistency of one offer."""
    tag = f"{cell_id}#{row['offer_id']}"
    if row["rejected"]:
        gates.check("rejections", row["status"] == "client_rejected" and row["result"] is None
                    and row.get("reason") == "bounded_client_inflight", f"{tag}: rejection record")
        return
    a, d, w, c = (row[k] for k in ("arrival_seconds", "dispatch_seconds", "worker_start_seconds", "completion_seconds"))
    gates.check("timing_consistency", a <= d + 1e-9 and d <= w + 1e-9 and w <= c + 1e-9
                and abs(row["arrival_to_completion_ms"] - 1000 * (c - a)) <= TIME_TOLERANCE_MS
                and abs(row["client_queue_ms"] - 1000 * (w - d)) <= TIME_TOLERANCE_MS
                and abs(row["worker_ms"] - 1000 * (c - w)) <= TIME_TOLERANCE_MS
                and row["deadline_seconds"] - w <= 30 + 1e-9, f"{tag}: timestamps")
    result, stages = row["result"], row["result"]["stages"]
    roles = [s["role"] for s in stages]
    expected = [ROLE[condition]] if condition in ROLE else (["startlux4b", "startlux9b"] if result["route"]["fallback_step"] else ["startlux4b"])
    gates.check("stage_structure", roles == expected and row["status"] == result["status"], f"{tag}: stages {roles}")
    for s in stages:
        ok_stage = s["status"] == "ok" and s["http_status"] == 200 and s["prediction"] in LABELS and not s["late"] and s["error"] is None
        gates.check("stage_structure", (s["status"] != "ok" or ok_stage) and s["attempts"] == int(bool(s["http_started"]))
                    and s["ended_ms"] >= s["started_ms"], f"{tag}: stage {s['role']} record")
    if row["status"] == "ok":
        gates.check("final_answer", result["prediction"] == stages[-1]["prediction"] and result["final_source"] == stages[-1]["role"],
                    f"{tag}: final answer is not the last successful stage")
    if condition in PAIR:
        route, front = result["route"], stages[0]
        if front["status"] == "ok":
            gain = live_gain(picked, examples[row["sample_id"]]["state"], front["prediction"], front["probabilities"])
            gates.check("live_gain", route["score"] is not None and abs(gain - route["score"]) <= SCORE_TOLERANCE, f"{tag}: gain {gain} vs {route['score']}")
            if condition == "random":
                decision = bool(flags[row["offer_id"]])
                gates.check("random_flags", route["random_flag"] == decision, f"{tag}: random flag")
            else:
                decision = gain >= THRESHOLD
                gates.check("live_gain", abs(gain - THRESHOLD) > SCORE_TOLERANCE or route["candidate"] == (route["score"] >= THRESHOLD),
                            f"{tag}: borderline candidate")
            gates.check("candidate_decision", route["candidate"] == decision, f"{tag}: candidate {route['candidate']} vs {decision}")
        elif front["status"] == "deadline":  # serve.py returns before marking a late front as a candidate
            gates.check("candidate_decision", route["candidate"] is False and route["candidate_reason"] == "front_deadline"
                        and not route["fallback_step"], f"{tag}: late front")
        else:
            gates.check("candidate_decision", route["candidate"] is True and route["candidate_reason"] == "front_failure",
                        f"{tag}: failed front must be a forced candidate")
        if condition == "threshold":
            gates.check("candidate_decision", route["fallback_step"] == bool(route["candidate"]) and not route["permit_requested"],
                        f"{tag}: threshold fallback step")
        if condition in CAPPED:
            gates.check("candidate_decision", route["permit_requested"] == bool(route["candidate"])
                        and route["fallback_step"] == bool(route["budget_granted"]), f"{tag}: permit/fallback step")


def replay_ledger(ledger, journal, rows, condition, gates, cell_id):
    """Sequential replay of offers/permits; capped cells must keep reserved <= floor(offered/10) at every event."""
    offered = reserved = denied = 0
    reserve, deny, worst_slack = {}, {}, None
    gates.check("ledger_replay", [e["seq"] for e in ledger] == list(range(1, len(ledger) + 1)), f"{cell_id}: ledger sequence")
    for event in ledger:
        if event["type"] == "offer":
            offered += 1
            gates.check("ledger_replay", event["offered_received"] == offered and event["reserved"] == reserved
                        and event["denied"] == denied and event["slots"] == offered // 10, f"{cell_id}: offer event {event['seq']}")
            continue
        gates.check("ledger_replay", condition in CAPPED and event["offered_at_reservation"] == offered
                    and event["reserved_before"] == reserved and event["slots"] == offered // 10, f"{cell_id}: permit event {event['seq']}")
        if event["type"] == "reserve":
            gates.check("budget_cap", reserved < offered // 10, f"{cell_id}: permit granted beyond floor(offered/10)")
            reserved += 1
            reserve[event["offer_id"]] = event
        else:
            gates.check("budget_cap", reserved >= offered // 10, f"{cell_id}: permit denied with spare budget")
            denied += 1
            deny[event["offer_id"]] = event
        gates.check("ledger_replay", event["reserved_after"] == reserved and event["denied_after"] == denied, f"{cell_id}: counters")
        slack = offered // 10 - reserved
        worst_slack = slack if worst_slack is None else min(worst_slack, slack)
    gates.check("ledger_replay", offered == len(rows), f"{cell_id}: ledger offers {offered} vs traces {len(rows)}")
    routes = {r["offer_id"]: r["result"]["route"] for r in rows if not r["rejected"] and r["result"]["route"]}
    granted = {k for k, v in routes.items() if v["budget_granted"] is True}
    refused = {k for k, v in routes.items() if v["budget_denied"] is True}
    gates.check("ledger_routes", granted == set(reserve) and refused == set(deny)
                and all(routes[k]["reservation_sequence"] == e["seq"] and routes[k]["offered_at_reservation"] == e["offered_at_reservation"]
                        for k, e in reserve.items()), f"{cell_id}: ledger events differ from routes")
    steps = {k: v for k, v in routes.items() if v["fallback_step"]}
    by_offer = {e["offer_id"]: e for e in journal}
    gates.check("fallback_journal", [e["seq"] for e in journal] == list(range(1, len(journal) + 1)) and len(by_offer) == len(journal)
                and set(by_offer) == set(steps) and all(by_offer[k]["fallback_attempted"] == v["fallback_attempted"]
                and by_offer[k]["reservation_sequence"] == v["reservation_sequence"] for k, v in steps.items()),
                f"{cell_id}: journal differs from routes")
    started = sum(1 for r in rows if not r["rejected"] for s in r["result"]["stages"] if s["role"] == "startlux9b" and s["http_started"])
    attempted = sum(e["fallback_attempted"] for e in journal)
    if condition in PAIR:
        gates.check("fallback_journal", started == attempted, f"{cell_id}: 9B HTTP starts {started} vs journal {attempted}")
    return {"offered": offered, "reserved": reserved, "denied": denied, "cap_final": offered // 10, "min_cap_slack": worst_slack,
            "fallback_steps": len(journal), "fallback_attempted": attempted, "unused_reservations": len(journal) - attempted,
            "startlux9b_http_starts": started}


def cell_metrics(rows, gold, condition):
    offered = len(rows)
    admitted = [r for r in rows if not r["rejected"]]
    success = [r for r in admitted if r["status"] == "ok"]
    correct = [r for r in success if r["result"]["prediction"] == gold[r["sample_id"]]]
    nine = sum(1 for r in admitted for s in r["result"]["stages"] if s["role"] == "startlux9b" and s["attempts"] == 1)
    latency = [r["arrival_to_completion_ms"] for r in admitted]
    out = {"offered": offered, "admitted": len(admitted), "client_rejected": offered - len(admitted), "successful": len(success),
           "errors": sum(r["status"] == "error" for r in admitted), "deadlines": sum(r["status"] == "deadline" for r in admitted),
           "correct": len(correct), "accuracy_successful": len(correct) / len(success) if success else None,
           "correct_per_offer": len(correct) / offered, "startlux9b_attempts": nine, "startlux9b_attempts_per_offer": nine / offered,
           "final_source": dict(Counter(r["result"]["final_source"] for r in success))}
    for limit in SLOS:
        timely = sum(1 for r in correct if r["arrival_to_completion_ms"] <= limit)
        out[f"timely_correct_{limit}"] = timely
        out[f"timely_correct_per_second_{limit}"] = timely / DURATION
        out[f"late_successful_{limit}"] = sum(1 for r in success if r["arrival_to_completion_ms"] > limit)
    for q in (50, 95, 99):
        out[f"latency_p{q}_ms"] = quantile(latency, q / 100)
        out[f"client_queue_p{q}_ms"] = quantile([r["client_queue_ms"] for r in admitted], q / 100)
    out["mean_worker_ms"] = statistics.fmean(r["worker_ms"] for r in admitted)
    if condition in PAIR:
        both = [r for r in admitted if len(r["result"]["stages"]) == 2 and all(s["status"] == "ok" for s in r["result"]["stages"])]
        f_ok = lambda r: r["result"]["stages"][0]["prediction"] == gold[r["sample_id"]]
        b_ok = lambda r: r["result"]["stages"][1]["prediction"] == gold[r["sample_id"]]
        routes = [r["result"]["route"] for r in admitted]
        out.update(candidates=sum(bool(x["candidate"]) for x in routes), budget_granted=sum(x["budget_granted"] is True for x in routes),
                   budget_denied=sum(x["budget_denied"] is True for x in routes), live_pairs=len(both),
                   rescues=sum(not f_ok(r) and b_ok(r) for r in both), harms=sum(f_ok(r) and not b_ok(r) for r in both))
    return out


def inflight_at_rejections(rows):
    """Admitted offers still in flight (dispatched, not completed) at each client rejection."""
    import bisect
    starts = sorted(r["dispatch_seconds"] for r in rows if not r["rejected"])
    ends = sorted(r["completion_seconds"] for r in rows if not r["rejected"])
    level = lambda t: bisect.bisect_right(starts, t) - bisect.bisect_right(ends, t)
    at_reject = [level(r["dispatch_seconds"]) for r in rows if r["rejected"]]
    # measurement.py stamps dispatch before acquiring the BoundedSemaphore slot and completion before releasing it,
    # so a timestamp overlap above the bound must be covered by completions between this dispatch and worker start.
    excess = explained = 0
    peak = 0
    for r in rows:
        if r["rejected"]:
            continue
        current = level(r["dispatch_seconds"])
        peak = max(peak, current)
        if current > INFLIGHT:
            excess += 1
            window = bisect.bisect_right(ends, r["worker_start_seconds"]) - bisect.bisect_left(ends, r["dispatch_seconds"])
            explained += window >= current - INFLIGHT
    return {"min_at_rejection": min(at_reject) if at_reject else None, "max_at_rejection": max(at_reject) if at_reject else None,
            "peak": peak, "timestamp_excess_events": excess, "unexplained_excess_events": excess - explained}


def check_lifecycle(root, cell, attempt, accepted, gates, pids):
    cid, folder = cell["cell_id"], root / accepted["attempt"]
    files = load(folder / "complete.json")["files"]
    gates.check("cell_receipts", accepted["complete_sha256"] == sha256_file(folder / "complete.json") and accepted["evidence"] == files
                and all(sha256_file(folder / n) == h for n, h in files.items()) and accepted["prior_attempts"] == [], f"{cid}: receipts")
    plan, supervised, stop = load(folder / "plan.json"), load(folder / "supervised.json"), load(folder / "parent-stop.json")
    gates.check("stop_receipts", supervised["status"] == "COMPLETE" and supervised["returncode"] == 0
                and supervised["exited_epoch"] <= supervised["deadline_epoch"] and stop["gpu_checked"] is True
                and stop["gpu_compute_processes"] == [] and stop["observed_owned_processes"] == [] and stop["signals"] == []
                and plan["allocation"] == accepted["allocation"], f"{cid}: supervision/stop")
    deployment, health = load(folder / "deployment.json"), load(folder / "health.json")
    shares = {}
    for process in deployment["processes"]:
        command = process["command"]
        if "--gpu-memory-utilization" in command:
            port = command[command.index("--port") + 1]
            shares["startlux4b" if port == "18381" else "startlux9b"] = command[command.index("--gpu-memory-utilization") + 1]
        pid = process.get("pid")
        gates.check("fresh_services", pid not in pids, f"{cid}: service PID {pid} reused from another cell")
        pids.add(pid)
    engines = {r["role"]: r for r in deployment["roles"]}
    kv = {role: {"kv_gib": r["engine_log"]["startlux-engine"]["available_kv_cache_gib"][-1],
                 "max_concurrency": r["engine_log"]["startlux-engine"]["max_concurrency"][-1],
                 "preemptions": sum(v.get("preemption_mentions", 0) for v in r["engine_log"].values()),
                 "failure_mentions": sum(sum(v.get("failure_mentions", {}).values()) for v in r["engine_log"].values()),
                 "startup_seconds": r["startup_seconds"], "driver": r["runtime"]["gpu"][0]["driver"]} for role, r in engines.items()}
    gates.check("engine_logs", all(v["preemptions"] == 0 and v["failure_mentions"] == 0 for v in kv.values())
                and not any(r["startup_failed"] for r in engines.values()), f"{cid}: engine preemption/failure mentions {kv}")
    gates.check("fresh_services", shares == MEMORY[cell["condition"]] and set(engines) == set(MEMORY[cell["condition"]])
                and deployment["started_at"] < deployment["ready_at"] < deployment["stopped_at"]
                and all(v["ok"] for v in health["roles"].values()), f"{cid}: deployment {shares}")
    warm = jsonl(folder / "warmup/rows.jsonl")
    gates.check("warmup", len(warm) == 30 and all(r.get("status") == "ok" for r in warm), f"{cid}: warmup rows")
    samples = jsonl(folder / "resources.jsonl")
    gpus = [g for s in samples for g in (s.get("gpu") or {}).get("gpus") or []]
    gates.check("gpu_samples", gpus and all((s.get("gpu") or {}).get("status") == "ok" for s in samples), f"{cid}: GPU sampling")
    occupancy = jsonl(folder / "occupancy.jsonl")
    workers = max(e["active_workers"] for e in occupancy)
    gates.check("worker_bound", workers <= WORKERS, f"{cid}: {workers} active workers")
    facts = load(folder / "facts.json")
    return {"allocation": accepted["allocation"]["slurm_job_id"], "host": accepted["allocation"]["hostname"],
            "deployment_started": deployment["started_at"], "deployment_ready": deployment["ready_at"],
            "deployment_stopped": deployment["stopped_at"], "plan_created": plan["created_at"],
            "gpu_cards": sorted({g["uuid"] for g in gpus}), "gpu_used_mib_max": max(g["used_mib"] for g in gpus),
            "gpu_used_mib_mean": statistics.fmean(g["used_mib"] for g in gpus), "gpu_util_mean": statistics.fmean(g["utilization_percent"] for g in gpus),
            "gpu_after_start_mib": sum(p["used_memory_mib"] for p in deployment["gpu_after_start"]),
            "max_active_workers": workers, "engines": kv,
            "kv_gib_4b": kv.get("startlux4b", {}).get("kv_gib"), "kv_gib_9b": kv.get("startlux9b", {}).get("kv_gib"),
            "max_concurrency_4b": kv.get("startlux4b", {}).get("max_concurrency"),
            "max_concurrency_9b": kv.get("startlux9b", {}).get("max_concurrency"), "mean_active_workers": facts["sum_worker_seconds"] / facts["drained_elapsed_seconds"],
            "drained_elapsed_seconds": facts["drained_elapsed_seconds"], "stop_seconds": stop["seconds"], "facts_ledger": facts["ledger"]}


def compare_official(mine, official, cid, gates):
    m = official["metrics"]
    pairs = [("offered", m["offered"]), ("admitted", m["admitted"]), ("client_rejected", m["client_rejected"]),
             ("successful", m["successful"]), ("errors", m["errors"]), ("deadlines", m["deadlines"]), ("correct", m["correct"]),
             ("accuracy_successful", m["accuracy_successful"]), ("correct_per_offer", m["correct_per_offer"]),
             ("startlux9b_attempts", m["model_attempts"]["startlux9b"]), ("startlux9b_attempts_per_offer", m["startlux9b_attempts_per_offer"]),
             ("final_source", m["final_source"])]
    for limit in SLOS:
        pairs += [(f"timely_correct_{limit}", m["timely_correct"][str(limit)]),
                  (f"timely_correct_per_second_{limit}", m["timely_correct_per_second"][str(limit)]),
                  (f"late_successful_{limit}", m["late_successful"][str(limit)])]
    if "routing" in m:
        pairs += [("candidates", m["routing"]["candidates"]), ("budget_granted", m["routing"]["budget_granted"]),
                  ("budget_denied", m["routing"]["budget_denied"]), ("live_pairs", m["front_fallback_pairs"]["applicable"]),
                  ("rescues", m["front_fallback_pairs"]["rescue"]), ("harms", m["front_fallback_pairs"]["harm"])]
    for key, value in pairs:
        gates.check("official_metrics_reproduced", mine[key] == value, f"{cid}.{key}: {mine[key]} vs {value}")
    for q in (50, 95, 99):
        for mine_key, official_value in ((f"latency_p{q}_ms", m["latency_ms_admitted"][f"p{q}"]), (f"client_queue_p{q}_ms", m["client_queue_ms"][f"p{q}"])):
            gates.check("official_metrics_reproduced", abs(mine[mine_key] - official_value) <= 1e-9 * max(1.0, abs(official_value)),
                        f"{cid}.{mine_key}")


def check_preflights(root, examples, picked, gates):
    """Preflight traffic uses the 90 development inputs, so routing checks read their states."""
    development = load(root / "inputs/development.json")
    gates.check("preflights", len(development) == 90 and not {r["sample_id"] for r in development} & set(examples), "development inputs")
    examples = {**examples, **{r["sample_id"]: r for r in development}}
    out = {}
    for name in ("direct4b", "direct9b", "pair"):
        doc = load(root / f"preflight/{name}.json")
        folder = root / doc["attempt"]
        stop, supervised = load(folder / "parent-stop.json"), load(root / doc["attempt"] / "supervised.json") if (folder / "supervised.json").exists() else None
        ok = (doc["status"] == "PASS" and doc["problems"] == [] and doc["serial"]["ok"] == 90 and doc["serial"]["failures"] == 0
              and stop["gpu_compute_processes"] == [] and stop["observed_owned_processes"] == [] and stop["signals"] == []
              and (supervised is None or (supervised["status"] == "COMPLETE" and supervised["returncode"] == 0)))
        serial = jsonl(folder / "serial/rows.jsonl")
        concurrent = jsonl(folder / "concurrent/traces.jsonl")
        ok_rows = lambda rows: all(not r["rejected"] and r["status"] == "ok" for r in rows)
        gates.check("preflights", ok and len(serial) == 90 and all(r.get("status") == "ok" for r in serial) and ok_rows(concurrent),
                    f"preflight {name}: status/stop/serial/concurrent")
        smokes = {}
        for smoke in sorted(p.name.removeprefix("smoke-") for p in folder.glob("smoke-*")):
            rows = sorted(jsonl(folder / f"smoke-{smoke}/traces.jsonl"), key=lambda r: r["offer_id"])
            flags = regenerate_flags("preflight-smoke", len(rows)) if smoke == "random" else None
            if flags is not None:
                gates.check("random_flags", load(root / "preflight/flags/smoke.json")["flags"] == flags, "preflight smoke flags")
            for row in rows:
                check_row(row, smoke, examples, picked, flags, gates, f"preflight-{name}-{smoke}")
            ledger = replay_ledger(jsonl(folder / f"smoke-{smoke}/ledger.jsonl"), jsonl(folder / f"smoke-{smoke}/fallback.jsonl"),
                                   rows, smoke, gates, f"preflight-{name}-{smoke}")
            gates.check("preflights", ok_rows(rows), f"preflight {name} smoke {smoke}: failures")
            smokes[smoke] = {"offers": len(rows), "reserved": ledger["reserved"], "denied": ledger["denied"],
                             "startlux9b_http_starts": ledger["startlux9b_http_starts"]}
        out[name] = {"status": doc["status"], "serial_rows": len(serial), "concurrent_offers": len(concurrent),
                     "stop_seconds": stop["seconds"], "smokes": smokes}
    tokens = load(root / "preflight/tokens.json")
    gates.check("preflights", tokens["status"] == "PASS" and tokens["examples"] == 1827, "token report")
    selftests = [load(p) for p in sorted((root / "ownership-selftest").glob("*/receipt.json"))]
    gates.check("preflights", bool(selftests) and all(s.get("status") == "PASS" for s in selftests), "native ownership self-test")
    out["tokens_examples"], out["ownership_selftests"] = tokens["examples"], len(selftests)
    return out


SUMMARY_KEYS = ("timely_correct_per_second_500", "timely_correct_per_second_1000", "accuracy_successful", "correct_per_offer",
                "client_rejected", "errors", "deadlines", "startlux9b_attempts_per_offer", "latency_p95_ms")


def summarize(cells):
    out = []
    for condition in CONDITIONS:
        for rate in RATES:
            chosen = sorted((c for c in cells if c["condition"] == condition and c["rate"] == rate), key=lambda c: c["repeat"])
            row = {"condition": condition, "rate": rate}
            for key in SUMMARY_KEYS:
                values = [c[key] for c in chosen]
                row[key] = {"median": float(np.median(values)), "min": min(values), "max": max(values), "values": values}
            out.append(row)
    return out


CONTRASTS = (("budget", "threshold"), ("budget", "random"), ("budget", "direct4b"), ("budget", "direct9b"),
             ("threshold", "direct4b"), ("threshold", "direct9b"), ("direct9b", "direct4b"), ("random", "direct4b"))
PAIRED_KEYS = ("timely_correct_per_second_500", "timely_correct_per_second_1000", "accuracy_successful",
               "correct_per_offer", "startlux9b_attempts_per_offer", "latency_p95_ms")


def paired_effects(cells):
    by = {(c["condition"], c["repeat"], c["rate"]): c for c in cells}
    rows = []
    for a, b in CONTRASTS:
        for rate in RATES:
            for key in PAIRED_KEYS:
                values = [by[(a, r, rate)][key] - by[(b, r, rate)][key] for r in range(REPEATS)]
                rows.append({"contrast": f"{a} - {b}", "rate": rate, "metric": key, "r0": values[0], "r1": values[1], "r2": values[2],
                             "median": float(np.median(values)), "min": min(values), "max": max(values),
                             "same_sign_all_repeats": all(v > 0 for v in values) or all(v < 0 for v in values)})
    return rows


def report_rows(summary):
    """The node REPORT.md table, re-rendered from independently recomputed values."""
    fmt = lambda s, scale=1.0, digits=2: f"{scale * s['median']:.{digits}f} [{scale * s['min']:.{digits}f}, {scale * s['max']:.{digits}f}]"
    return [f"| {r['condition']} | {r['rate']} | {fmt(r['timely_correct_per_second_500'])} | {fmt(r['timely_correct_per_second_1000'])} | "
            f"{fmt(r['accuracy_successful'], 100)} | {fmt(r['correct_per_offer'], 100)} | {fmt(r['client_rejected'], digits=0)} | "
            f"{fmt(r['errors'], digits=0)} | {fmt(r['deadlines'], digits=0)} | {fmt(r['startlux9b_attempts_per_offer'], digits=3)} | "
            f"{fmt(r['latency_p95_ms'], digits=0)} |" for r in summary]


def write_csv(path, rows, fields):
    with Path(path).open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: (f"{v:.12g}" if isinstance(v, float) else v) for k, v in row.items()})


CELL_FIELDS = ["cell_id", "repeat", "rate", "condition", "offered", "admitted", "client_rejected", "successful", "errors", "deadlines",
               "correct", "accuracy_successful", "correct_per_offer", "timely_correct_500", "timely_correct_per_second_500",
               "timely_correct_1000", "timely_correct_per_second_1000", "late_successful_500", "late_successful_1000",
               "startlux9b_attempts", "startlux9b_attempts_per_offer", "candidates", "budget_granted", "budget_denied",
               "ledger_reserved", "ledger_cap_final", "ledger_min_cap_slack", "unused_reservations", "live_pairs", "rescues", "harms",
               "latency_p50_ms", "latency_p95_ms", "latency_p99_ms", "client_queue_p50_ms", "client_queue_p95_ms", "mean_worker_ms",
               "mean_active_workers", "max_active_workers", "inflight_peak", "inflight_min_at_rejection", "inflight_timestamp_excess_events",
               "gpu_used_mib_max",
               "gpu_used_mib_mean", "gpu_util_mean", "gpu_after_start_mib", "kv_gib_4b", "kv_gib_9b", "max_concurrency_4b",
               "max_concurrency_9b", "deployment_started", "deployment_stopped", "stop_seconds"]


def audit(root, zip_path, study4, output):
    started, gates = time.time(), Gates()
    integrity, _ = check_integrity(root, zip_path, gates)
    examples, gold, picked, inputs = check_inputs(root, study4, gates)
    study, results = load(root / "study.json"), load(root / "evaluation/results.json")
    official = {c["cell_id"]: c for c in results["cells"]}
    cells, pids = [], set()
    for cell in study["order"]:
        cid = cell["cell_id"]
        accepted = load(root / f"cells/{cid}/accepted.json")
        folder = root / accepted["attempt"]
        rows = sorted(jsonl(folder / "traces.jsonl"), key=lambda r: r["offer_id"])
        schedule = load(root / cell["schedule_file"])
        check_schedule(rows, schedule, examples, gates, cid)
        flags = None
        if cell["condition"] == "random":
            label = f"r{cell['repeat']}-rate{cell['rate']}"
            flags = regenerate_flags(label, len(schedule))
            doc = load(root / cell["flags_file"])
            gates.check("random_flags", doc["flags"] == flags and doc["seed_label"] == f"{SEED}:random-candidates:{label}", f"{cid}: flags")
        for row in rows:
            check_row(row, cell["condition"], examples, picked, flags, gates, cid)
        ledger = replay_ledger(jsonl(folder / "ledger.jsonl"), jsonl(folder / "fallback.jsonl"), rows, cell["condition"], gates, cid)
        metrics = cell_metrics(rows, gold, cell["condition"])
        compare_official(metrics, official[cid], cid, gates)
        life = check_lifecycle(root, cell, accepted["attempt"], accepted, gates, pids)
        facts = life.pop("facts_ledger")
        gates.check("ledger_replay", (facts["offered_received"], facts["reserved"], facts["denied"], facts["enforced"])
                    == (ledger["offered"], ledger["reserved"], ledger["denied"], cell["condition"] in CAPPED), f"{cid}: facts ledger")
        inflight = inflight_at_rejections(rows)
        gates.check("admission_bound", inflight["unexplained_excess_events"] == 0 and inflight["peak"] <= INFLIGHT + 1
                    and (inflight["min_at_rejection"] is None or inflight["min_at_rejection"] >= INFLIGHT - 1), f"{cid}: in-flight {inflight}")
        cells.append({**cell, **metrics, **{f"ledger_{k}": v for k, v in ledger.items()}, **life,
                      "unused_reservations": ledger["unused_reservations"], "inflight_peak": inflight["peak"],
                      "inflight_min_at_rejection": inflight["min_at_rejection"], "inflight_max_at_rejection": inflight["max_at_rejection"],
                      "inflight_timestamp_excess_events": inflight["timestamp_excess_events"]})
        print(f"{time.strftime('%H:%M:%S')} {cid}: offered {metrics['offered']} timely500 {metrics['timely_correct_500']}", file=sys.stderr, flush=True)
    gates.check("totals", len(cells) == CELLS and sum(c["offered"] for c in cells) == OFFERS == results["offers_total"], "cells/offers")
    preflight = check_preflights(root, examples, picked, gates)
    summary, paired = summarize(cells), paired_effects(cells)
    names = {"timely_correct_per_second_500": "timely_correct_per_second_500ms", "timely_correct_per_second_1000": "timely_correct_per_second_1000ms",
             "latency_p95_ms": "latency_p95_ms_admitted"}
    for mine, theirs in zip(summary, results["summaries"]):
        for key in SUMMARY_KEYS:
            stat = theirs["metrics"][names.get(key, key)]
            gates.check("official_summaries", (mine["condition"], mine["rate"]) == (theirs["condition"], theirs["rate"])
                        and all(abs(mine[key][k] - stat[k]) <= 1e-9 * max(1.0, abs(stat[k])) for k in ("median", "min", "max")),
                        f"{mine['condition']}@{mine['rate']}.{key}")
    official_pairs = {(d["difference"], d["rate"]): d["metrics"] for d in results["paired_differences"]}
    for row in paired:
        a, b = row["contrast"].split(" - ")
        key, sign = (f"{a} - {b}", 1) if CONDITIONS.index(a) > CONDITIONS.index(b) else (f"{b} - {a}", -1)
        stat = official_pairs[(key, row["rate"])][names.get(row["metric"], row["metric"])]
        gates.check("official_paired_differences", all(abs(sign * stat["values"][r] - row[f"r{r}"]) <= 1e-9 * max(1.0, abs(row[f"r{r}"]))
                    for r in range(REPEATS)), f"{row['contrast']}@{row['rate']}.{row['metric']}")
    node_rows = [line for line in (root / "REPORT.md").read_text(encoding="utf-8").splitlines()
                 if line.startswith("| ") and not line.startswith("| Condition")]
    gates.check("node_report_reproduced", node_rows == report_rows(summary), "REPORT.md table differs from independent values")
    timeline = sorted((c["deployment_started"], c["deployment_stopped"]) for c in cells)
    session = load(root / "runtime/session.json")
    output.mkdir(parents=True)
    write_csv(output / "cells.csv", sorted(cells, key=lambda c: (c["repeat"], c["rate"], CONDITIONS.index(c["condition"]))), CELL_FIELDS)
    flat = [{"condition": r["condition"], "rate": r["rate"], **{f"{k}_{s}": r[k][s] for k in SUMMARY_KEYS for s in ("median", "min", "max")}}
            for r in summary]
    write_csv(output / "summary.csv", flat, list(flat[0]))
    write_csv(output / "paired.csv", paired, list(paired[0]))
    receipt = {"schema_version": 1, "status": "PASS_INDEPENDENT_SERVING_AUDIT" if gates.failures() == 0 else "FAIL_INDEPENDENT_SERVING_AUDIT",
               "integrity": integrity, "inputs": inputs, "preflights": preflight,
               "allocation": {"jobs": sorted({c["allocation"] for c in cells}), "hosts": sorted({c["host"] for c in cells}),
                              "gpu_cards": sorted({u for c in cells for u in c["gpu_cards"]}),
                              "first_deployment_start": timeline[0][0], "last_deployment_stop": timeline[-1][1],
                              "session_deadline_epoch": session["deadline_epoch"]},
               "totals": {"cells": len(cells), "offers": sum(c["offered"] for c in cells),
                          "client_rejected": sum(c["client_rejected"] for c in cells), "errors": sum(c["errors"] for c in cells),
                          "deadlines": sum(c["deadlines"] for c in cells), "unused_reservations": sum(c["unused_reservations"] for c in cells)},
               "report_rows_reproduced": len(node_rows), "gates": gates.summary(), "elapsed_seconds": time.time() - started}
    (output / "receipt.json").write_text(json.dumps(receipt, indent=1, sort_keys=True, allow_nan=False) + "\n")
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--extracted", type=Path, required=True, help="Read-only extraction of the returned archive")
    parser.add_argument("--zip", type=Path, help="Joined archive, for its SHA-256")
    parser.add_argument("--study4-root", type=Path, help="Study 4 overlay/extraction for workload, gold and policy cross-checks")
    parser.add_argument("--output", type=Path, required=True, help="New output directory")
    args = parser.parse_args(argv)
    if not (args.extracted / "BUNDLE_MANIFEST.json").is_file():
        print(f"PREREQUISITE: no extracted archive at {args.extracted}", file=sys.stderr)
        return 2
    if args.output.exists():
        print(f"PREREQUISITE: output exists: {args.output}", file=sys.stderr)
        return 2
    try:
        receipt = audit(args.extracted.resolve(), args.zip, args.study4_root, args.output.resolve())
    except (AuditError, OSError, ValueError, KeyError, TypeError) as exc:
        print(f"FAIL: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"status": receipt["status"], "failing_gates": {k: v for k, v in receipt["gates"].items() if v["status"] != "PASS"}}, indent=1))
    return 0 if receipt["status"].startswith("PASS") else 1


if __name__ == "__main__":
    sys.exit(main())
