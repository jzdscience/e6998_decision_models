"""Gates of the independent budget-serving audit on synthetic records, plus an optional real-run check."""
import copy
import importlib.util
import json
import os
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("serving_audit", REPO / "scripts/audit_budget_serving_return.py")
a = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(a)


def ledger_for(permits, offers=25):
    """Offers 0..offers-1 then permit requests at given offer counts: list of (after_offers, offer_id)."""
    events, offered, reserved, denied, seq = [], 0, 0, 0, 0
    pending = sorted(permits)
    for offer_id in range(offers):
        offered += 1
        seq += 1
        events.append({"type": "offer", "seq": seq, "offer_id": offer_id, "offered_received": offered, "reserved": reserved,
                       "denied": denied, "slots": offered // 10})
        while pending and pending[0][0] == offered:
            _, who = pending.pop(0)
            seq += 1
            grant = reserved < offered // 10
            kind = "reserve" if grant else "deny"
            before = reserved
            reserved += grant
            denied += not grant
            events.append({"type": kind, "seq": seq, "offer_id": who, "offered_at_reservation": offered, "reserved_before": before,
                           "reserved_after": reserved, "denied_after": denied, "slots": offered // 10})
    return events


def rows_for(events, offers=25):
    grants = {e["offer_id"]: e for e in events if e["type"] == "reserve"}
    denials = {e["offer_id"] for e in events if e["type"] == "deny"}
    rows = []
    for i in range(offers):
        route = {"budget_granted": True if i in grants else (False if i in denials else None), "budget_denied": i in denials or None,
                 "reservation_sequence": grants[i]["seq"] if i in grants else None,
                 "offered_at_reservation": grants[i]["offered_at_reservation"] if i in grants else None,
                 "fallback_step": i in grants, "fallback_attempted": i in grants}
        stages = [{"role": "startlux4b", "http_started": True}] + ([{"role": "startlux9b", "http_started": True}] if i in grants else [])
        rows.append({"offer_id": i, "rejected": False, "result": {"route": route, "stages": stages}})
    journal = [{"seq": k + 1, "offer_id": oid, "reservation_sequence": grants[oid]["seq"], "fallback_attempted": True}
               for k, oid in enumerate(sorted(grants, key=lambda o: grants[o]["seq"]))]
    return rows, journal


def test_ledger_replay_accepts_a_causal_cap_and_rejects_cap_breaches_and_route_mismatch():
    events = ledger_for([(10, 3), (12, 5), (15, 9), (20, 11), (21, 14)])
    rows, journal = rows_for(events)
    gates = a.Gates()
    out = a.replay_ledger(events, journal, rows, "budget", gates, "ok")
    assert gates.failures() == 0 and out["reserved"] == 2 and out["denied"] == 3 and out["min_cap_slack"] == 0
    breach = copy.deepcopy(events)
    deny = next(e for e in breach if e["type"] == "deny")
    deny["type"] = "reserve"  # a permit beyond floor(offered/10)
    gates = a.Gates()
    a.replay_ledger(breach, journal, rows, "budget", gates, "breach")
    assert gates.entries["budget_cap"]["failures"] >= 1
    wrong = copy.deepcopy(rows)
    wrong[3]["result"]["route"]["budget_granted"] = False
    gates = a.Gates()
    a.replay_ledger(events, journal, wrong, "budget", gates, "route")
    assert gates.entries["ledger_routes"]["failures"] == 1


def test_quantile_is_numpy_linear_interpolation():
    values = list(np.random.default_rng(3).exponential(size=101))
    for q in (0.5, 0.95, 0.99):
        assert abs(a.quantile(values, q) - float(np.quantile(values, q))) < 1e-12


def test_live_gain_uses_seven_front_features_and_standardized_heads():
    head = {"mean": [0.3] * 7, "scale": [0.5] * 7, "coefficients": [0.1, 1, -1, 0.5, 0.2, -0.3, 0.4, 0.05]}
    picked = {"local_head": head, "fallback_head": {**head, "coefficients": [-0.2, 0.3, 0.1, -0.4, 0.0, 0.2, -0.1, 0.02]}}
    probs = {"entailment": 0.6, "neutral": 0.3, "contradiction": 0.1}
    x = (np.array([0.6, 0.3, 0.1, 1, 0, 0, np.log1p(17)]) - 0.3) / 0.5
    sig = lambda c: 1 / (1 + np.exp(-(c[0] + x @ np.asarray(c[1:]))))
    expected = sig(picked["fallback_head"]["coefficients"]) - sig(head["coefficients"])
    assert abs(a.live_gain(picked, "x" * 17, "entailment", probs) - expected) < 1e-15


def admitted_row(**changes):
    row = {"offer_id": 0, "sample_id": "s", "rejected": False, "status": "ok", "arrival_seconds": 1.0, "dispatch_seconds": 1.0,
           "worker_start_seconds": 1.1, "completion_seconds": 1.3, "deadline_seconds": 31.1, "arrival_to_completion_ms": 300.0,
           "client_queue_ms": 100.0, "worker_ms": 200.0,
           "result": {"status": "ok", "prediction": "neutral", "final_source": "startlux4b", "route": None,
                      "stages": [{"role": "startlux4b", "status": "ok", "http_status": 200, "prediction": "neutral", "late": False,
                                  "error": None, "attempts": 1, "http_started": True, "started_ms": 0.0, "ended_ms": 200.0}]}}
    row.update(changes)
    return row


@pytest.mark.parametrize("mutate,gate", [
    (lambda r: r.update(arrival_to_completion_ms=250.0), "timing_consistency"),
    (lambda r: r["result"].update(prediction="entailment"), "final_answer"),
    (lambda r: r["result"]["stages"][0].update(late=True), "stage_structure"),
])
def test_row_checks_reject_isolated_timing_answer_and_stage_mutants(mutate, gate):
    gates = a.Gates()
    a.check_row(admitted_row(), "direct4b", {"s": {"state": "x"}}, None, None, gates, "c")
    assert gates.failures() == 0
    row = admitted_row()
    mutate(row)
    gates = a.Gates()
    a.check_row(row, "direct4b", {"s": {"state": "x"}}, None, None, gates, "c")
    assert gates.entries[gate]["failures"] >= 1


def test_inflight_excess_is_explained_only_by_a_completion_inside_the_dispatch_to_start_window():
    rows = [{"rejected": False, "dispatch_seconds": 0.0, "worker_start_seconds": 0.0, "completion_seconds": 1.0}] * 64
    late = {"rejected": False, "dispatch_seconds": 0.999, "worker_start_seconds": 1.0005, "completion_seconds": 2.0}
    assert a.inflight_at_rejections(rows + [late])["unexplained_excess_events"] == 0
    early = {**late, "worker_start_seconds": 0.9995}
    assert a.inflight_at_rejections(rows + [early])["unexplained_excess_events"] == 1


def test_random_flags_follow_the_released_seed_definition():
    flags = a.regenerate_flags("r0-rate10", 2000)
    assert flags == a.regenerate_flags("r0-rate10", 2000) and 150 < sum(flags) < 250
    assert flags != a.regenerate_flags("r1-rate10", 2000)


VALIDATION_ROOT = Path(os.environ.get("DECISION_VALIDATION_ROOT", REPO.parent / "materials/archive/validation-2026-11-22"))
RUN = Path(os.environ.get("BUDGET_SERVING_AUDIT_RUN", VALIDATION_ROOT / "budget-return-2026-11-18/serving-audit/run-06"))


@pytest.mark.skipif(not (RUN / "receipt.json").is_file(), reason="local serving audit run is not available")
def test_accepted_serving_audit_passes_and_matches_tracked_tables():
    receipt = json.loads((RUN / "receipt.json").read_text())
    assert receipt["status"] == "PASS_INDEPENDENT_SERVING_AUDIT" and receipt["totals"]["offers"] == a.OFFERS
    assert all(g["status"] == "PASS" for g in receipt["gates"].values()) and receipt["report_rows_reproduced"] == 20
    tracked = REPO / "reports/budget-serving-2026-11-18"
    for name in ("cells.csv", "summary.csv", "paired.csv"):
        if (tracked / name).is_file():
            assert (tracked / name).read_bytes() == (RUN / name).read_bytes()
