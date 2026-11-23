"""Focused gates of the Study 4 refit reproduction; synthetic data, plus an optional real-run receipt check."""
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import zipfile

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("learnability_refit", REPO / "scripts/reproduce_learnability_refit.py")
r = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(r)


def npy_bytes(array):
    buffer = io.BytesIO()
    np.save(buffer, array, allow_pickle=False)
    return buffer.getvalue()


def test_npy_parser_accepts_only_little_endian_float32_c_order_of_the_declared_shape():
    good = np.ones((3, r.DIMENSION), dtype=np.float32) / math.sqrt(r.DIMENSION)
    assert r.parse_npy_float32(npy_bytes(good), 3).shape == (3, r.DIMENSION)
    bad = [npy_bytes(good.astype(np.float64)), npy_bytes(np.asfortranarray(good)), npy_bytes(good[:2]),
           npy_bytes(good) + b"\0", npy_bytes(np.where(np.arange(r.DIMENSION) == 0, np.nan, good).astype(np.float32))]
    for data in bad:
        with pytest.raises(r.ReproductionError):
            r.parse_npy_float32(data, 3)
    with pytest.raises(r.ReproductionError):
        r.check_array_bytes(npy_bytes(good * 2), r.sha256_bytes(npy_bytes(good * 2)), 3, 1e-5)  # rows not unit norm


@pytest.mark.parametrize("name", ["../x", "a/../b", "/abs", "a\\b", "a//b", "./a", ""])
def test_unsafe_member_names_are_rejected(name):
    with pytest.raises(r.ReproductionError):
        r.safe_member_name(name)


def test_receipt_order_gate_rejects_swapped_ids():
    order = [f"s{i}" for i in range(5)]
    r.check_receipt({"start": 0, "count": 5, "identity_hash": "h", "ids": order}, 0, 5, "h", order)
    with pytest.raises(r.ReproductionError):
        r.check_receipt({"start": 0, "count": 5, "identity_hash": "h", "ids": ["s1", "s0", *order[2:]]}, 0, 5, "h", order)


def test_overlay_adds_declared_arrays_and_never_replaces_different_bytes(tmp_path):
    root, archive = tmp_path / "root", tmp_path / "s.zip"
    r.write_new(root / "keep.json", b"same\n")
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("keep.json", b"same\n")
        z.writestr("chunks/a.npy", b"array")
    declared = {"chunks/a.npy": {"sha256": r.sha256_bytes(b"array"), "bytes": 5}}
    assert r.overlay_supplement(archive, root, declared) == {"identical_existing": 1, "added": 1}
    other = tmp_path / "other"
    r.write_new(other / "keep.json", b"different\n")
    with pytest.raises(r.ReproductionError, match="replace different bytes"):
        r.overlay_supplement(archive, other, declared)
    with pytest.raises(r.ReproductionError, match="undeclared"):
        r.overlay_supplement(archive, tmp_path / "empty", {})


def test_quota_matches_protocol_floor_and_breaks_ties_by_sample_id():
    assert all(n // 10 == math.floor(0.1 * n) for n in range(1, 20001))
    scores = np.array([0.5, 0.9, 0.9, 0.9] + [0.0] * 16)  # three tied scores compete for k=2 slots
    ids = ["d", "c", "b", "a"] + [f"z{i:02d}" for i in range(16)]
    assert np.flatnonzero(r.quota_mask(scores, ids)).tolist() == [2, 3]  # IDs "b" and "a" win the tie
    forced = np.zeros(20, bool)
    forced[0] = True
    assert np.flatnonzero(r.quota_mask(scores, ids, forced)).tolist() == [0, 3]


def brute_threshold(gain, front, back, k):
    best = {"threshold": None, "net_correct": 0, "deferred": 0}
    for value in sorted({float(x) for x in gain if x > 0}, reverse=True):
        mask = gain >= value
        if mask.sum() > k:
            continue
        net = int(np.sum(back[mask]) - np.sum(front[mask]))
        if net > best["net_correct"]:
            best = {"threshold": value, "net_correct": net, "deferred": int(mask.sum())}
    return best


@pytest.mark.parametrize("seed", range(25))
def test_threshold_search_matches_brute_force_with_ties_and_positive_cutoffs_only(seed):
    rng = np.random.default_rng(seed)
    gain = np.round(rng.normal(0, 0.05, 300), 2)  # rounding creates ties
    front, back = rng.random(300) < 0.7, rng.random(300) < 0.75
    assert r.best_threshold(gain, front, back) == brute_threshold(gain, front, back, 30)


def synthetic_problem(seed=0, n=400, d=12, l2=0.01):
    rng = np.random.default_rng(seed)
    x = rng.normal(size=(n, d))
    y = (rng.random(n) < 1 / (1 + np.exp(-(x[:, 0] - 0.5 * x[:, 1])))).astype(float)
    mean, scale = x.mean(0), x.std(0)
    return x, (x - mean) / scale, mean, scale, y, l2


def test_independent_gradient_matches_finite_differences_and_newton_certifies_optimum():
    _, xs, _, _, y, l2 = synthetic_problem()
    beta = np.random.default_rng(1).normal(scale=0.3, size=xs.shape[1] + 1)
    value, gradient, _ = r.penalized_logistic(beta, xs, y, l2)
    numeric = [(r.penalized_logistic(beta + e, xs, y, l2)[0] - r.penalized_logistic(beta - e, xs, y, l2)[0]) / 2e-6
               for e in np.eye(len(beta)) * 1e-6]
    assert np.max(np.abs(np.asarray(numeric) - gradient)) < 1e-7
    star, info = r.newton_solve(xs, y, l2, 1e-10, 100)
    assert info["gradient_inf_norm"] <= 1e-10 and r.penalized_logistic(star, xs, y, l2)[0] <= value


def head_from(beta, xs, mean, scale, y, l2):
    value, gradient, _ = r.penalized_logistic(beta, xs, y, l2)
    return {"kind": "logistic", "n": len(y), "positives": int(y.sum()), "l2": l2, "mean": mean.tolist(),
            "scale": scale.tolist(), "coefficients": beta.tolist(), "objective": value,
            "gradient_inf_norm": float(np.max(np.abs(gradient))), "iterations": 7}


def test_certification_accepts_converged_heads_and_rejects_coefficient_or_label_mutants():
    _, xs, mean, scale, y, l2 = synthetic_problem()
    star, _ = r.newton_solve(xs, y, l2, 1e-12, 100)
    head = head_from(star, xs, mean, scale, y, l2)
    gates = r.Gates()
    r.certify_heads("ok", xs, mean, scale, y, l2, {"saved": head, "replayed": head}, gates)
    assert gates.failures() == 0
    for mutate in ("coefficient", "label"):
        gates, labels, bad = r.Gates(), y.copy(), json.loads(json.dumps(head))
        if mutate == "coefficient":
            bad["coefficients"][3] += 1e-3
        else:
            labels[0] = 1 - labels[0]
        r.certify_heads("m", xs, mean, scale, labels, l2, {"saved": bad}, gates)
        assert gates.entries["gradient_at_coefficients"]["failures"] == 1


def test_cli_reports_missing_prerequisites_with_exit_two(tmp_path):
    code = r.main(["--bundle-zip", str(tmp_path / "missing.zip"), "--supplement-dir", str(tmp_path),
                   "--output", str(tmp_path / "out")])
    assert code == 2 and not (tmp_path / "out").exists()


VALIDATION_ROOT = Path(os.environ.get("DECISION_VALIDATION_ROOT", REPO.parent / "materials/archive/validation-2026-11-22"))
RUN = Path(os.environ.get("LEARNABILITY_REFIT_RUN", VALIDATION_ROOT / "budget-return-2026-11-18/learnability-refit/run-05"))


@pytest.mark.skipif(not (RUN / "summary.json").is_file(), reason="accepted local refit run is not available")
def test_accepted_run_passes_every_gate_and_matches_the_tracked_summary():
    summary = json.loads((RUN / "summary.json").read_text())
    assert summary["status"] == "PASS_FULL_TEXT_REFIT_REPRODUCED"
    assert all(g["status"] == "PASS" for g in summary["gates"].values()) and all(m["caught"] for m in summary["mutants"])
    assert summary["tolerances_sha256"] == r.TOLERANCES_SHA256
    tracked = REPO / "reports/learnability-refit-2026-11-18/refit-summary.json"
    if tracked.is_file():
        assert tracked.read_bytes() == (RUN / "summary.json").read_bytes()


def test_replay_radius_must_be_a_certified_finite_entry():
    problems = {("text", 1800, 0.1, "qwen9b"): {"saved_vs_replayed": {"radius_bound": 1e-6}},
                ("text", 1800, 0.1, "startlux4b"): {"replayed_vs_saved": {"radius_bound": 1e-6}},
                ("text", 1800, 0.1, "startlux9b"): {"saved_vs_replayed": {"radius_bound": math.inf}}}
    gates = r.Gates()
    assert r.radius(problems, "text", 1800, 0.1, "qwen9b", gates) == 1e-6 and gates.failures() == 0
    for target in ("startlux4b", "startlux9b", "missing"):
        assert r.radius(problems, "text", 1800, 0.1, target, gates) == 0.0
    assert gates.entries["coefficient_radius_available"]["failures"] == 3


def test_segment_curvature_guard_rejects_endpoints_far_from_the_newton_point():
    _, xs, mean, scale, y, l2 = synthetic_problem()
    star, _ = r.newton_solve(xs, y, l2, 1e-12, 100)
    near, far = head_from(star, xs, mean, scale, y, l2), head_from(star + 0.5, xs, mean, scale, y, l2)
    gates = r.Gates()
    detail, _ = r.certify_heads("guard", xs, mean, scale, y, l2, {"saved": near, "replayed": far}, gates)
    assert gates.entries["segment_curvature_guard"] == {"checks": 2, "failures": 1, "examples": [gates.entries["segment_curvature_guard"]["examples"][0]]}
    assert detail["saved"]["max_logit_displacement_from_newton"] < 1e-6 < math.log(2) < detail["replayed"]["max_logit_displacement_from_newton"]
