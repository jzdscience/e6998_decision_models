"""Guards for the portable budget-serving evidence and its Decision Lab page.

Expected numbers are typed from the accepted report (reports/budget-serving-2026-11-18/, its main
table and repeat-wise difference table, summary.csv and paired.csv), the refit report and the two acceptance records, independently
of the implementation. Tampered copies live in temporary directories only; no tracked artifact is modified.
"""
import copy
import csv
import hashlib
import io
import json
import re
import shutil
from html import unescape
from pathlib import Path

import pytest

from decision_study.common import StudyError, canonical
from decision_study.lab import serving_budget as lab
from decision_study.lab import serving_budget_view as view

REPO = Path(__file__).resolve().parents[1]
PORTABLE = REPO / "reports/decision-lab-budget-serving-2026-11-18"
CONDITIONS = ("direct4b", "direct9b", "threshold", "budget", "random")
RATES = (10, 20, 40, 80)

# Main table of the accepted report (summary.csv): median timely-correct answers per second within 500 ms and 1,000 ms, accuracy of
# answered requests (%) and StartLux-9B attempts per offer, by deployment and rate.
TC500 = {"direct4b": (6.90, 14.41, 28.91, 55.86), "direct9b": (7.18, 14.88, 29.63, 0.27),
         "threshold": (7.10, 14.79, 28.82, 0.31), "budget": (6.97, 14.52, 29.11, 0.31),
         "random": (6.89, 14.42, 29.00, 0.46)}
TC1000 = {"direct4b": (6.90, 14.41, 28.91, 58.32), "direct9b": (7.18, 14.88, 29.64, 0.61),
          "threshold": (7.10, 14.79, 29.54, 0.72), "budget": (6.97, 14.52, 29.11, 8.86),
          "random": (6.89, 14.42, 29.00, 31.68)}
ACCURACY = {"direct4b": (72.26, 72.51, 72.64, 72.68), "direct9b": (74.45, 74.59, 74.77, 74.67),
            "threshold": (74.28, 74.37, 74.37, 74.45), "budget": (72.89, 73.29, 73.38, 73.04),
            "random": (72.35, 72.78, 72.79, 72.79)}
ATTEMPTS = {"direct4b": (0.000, 0.000, 0.000, 0.000), "direct9b": (1.000, 1.000, 1.000, 0.618),
            "threshold": (0.259, 0.253, 0.250, 0.149), "budget": (0.099, 0.100, 0.100, 0.100),
            "random": (0.092, 0.094, 0.094, 0.079)}
REJECTED_80 = {"direct4b": 0.0, "direct9b": 38.2, "threshold": 39.6, "budget": 29.3, "random": 20.5}
# Repeat-wise differences at 500 ms (r0, r1, r2) from 10 to 40 requests/s (paired.csv).
PAIRED_500 = {("budget - direct4b", 20): (0.11, 0.21, 0.18), ("budget - direct4b", 40): (0.29, 0.20, 0.26),
              ("budget - direct9b", 20): (-0.36, -0.20, -0.33), ("budget - direct9b", 40): (-0.55, -0.53, -0.58),
              ("budget - random", 20): (0.10, 0.13, 0.16), ("budget - random", 40): (0.20, 0.11, 0.26),
              ("budget - threshold", 20): (-0.28, -0.16, -0.22), ("budget - threshold", 40): (0.19, 0.53, 0.18),
              ("direct9b - direct4b", 20): (0.47, 0.41, 0.51), ("direct9b - direct4b", 40): (0.84, 0.73, 0.84)}
# Live rescues/harms at 40 requests/s from the report's budget-control and live rescue/harm table (cells.csv).
RESCUE_HARM_40 = {"threshold": ((160, 82), (164, 84), (168, 86)), "budget": ((63, 27), (64, 41), (64, 33)),
                  "random": ((39, 28), (36, 24), (34, 33))}


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _plain(html: str) -> str:
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", html))).strip()


@pytest.fixture(scope="module")
def recorded():
    return lab.load_bundle(PORTABLE)


def _copy(tmp_path) -> Path:
    target = tmp_path / "portable"
    shutil.copytree(PORTABLE, target, ignore=shutil.ignore_patterns(".DS_Store"))
    return target


def _rehash(directory: Path) -> Path:
    """Recompute the manifest for whatever bytes are on disk, as someone editing the bundle would."""
    manifest = json.loads((directory / "manifest.json").read_text())
    for name in manifest["files"]:
        data = (directory / name).read_bytes()
        manifest["files"][name] = {"sha256": _sha(data), "bytes": len(data)}
    (directory / "manifest.json").write_bytes(canonical(manifest) + b"\n")
    return directory


def _repo_copy(tmp_path, *, learnability: bool = False) -> Path:
    """A minimal clean source tree holding only the tracked files the builders read."""
    root = tmp_path / "repo"
    needed = {path for path, _ in lab.RECORDS.values()} | {source for source, *_ in lab.INPUTS.values()} | {lab.PROTOCOL[0]}
    if learnability:
        from decision_study.lab import followups, learnability as learn
        needed |= {path for path, _ in learn.RECORDS.values()} | {source for source, *_ in learn.INPUTS.values()}
        needed |= {learn.STATISTICS_AUDIT, learn.PROTOCOL, followups.FOLLOWUP_MANIFEST[0], followups.SIZE_EVALUATION}
    for relative in needed:
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO / relative, target)
    return root


def _parsed() -> dict:
    copies = {name: (REPO / source).read_bytes() for name, (source, *_) in lab.INPUTS.items()}
    return lab._parse(copies)


# Accepted content --------------------------------------------------------------------------------

def test_totals_match_the_acceptance_record(recorded):
    accepted = json.loads((REPO / "records/budget-serving-return-2026-11-18-acceptance.json").read_text())
    totals = recorded["totals"]
    assert {k: totals[k] for k in accepted["independent_audit"]["totals"]} == accepted["independent_audit"]["totals"]
    assert (totals["cells"], totals["offers"], totals["client_rejected"]) == (60, 269195, 36559)
    assert totals["rejecting_rates"] == [80] and len(totals["rejecting_cells"]) == 12
    assert recorded["model_calls"] == 0 and recorded["audit"]["checks"] == 1856775 and recorded["audit"]["gates"] == 33
    for cell in recorded["cells"].values():
        assert cell["in_flight_at_rejection"] == (64 if cell["client_rejected"] else None)


def test_every_median_matches_the_report_table(recorded):
    for c in CONDITIONS:
        for i, rate in enumerate(RATES):
            s = recorded["summary"][c][str(rate)]
            assert round(s["timely_correct_per_second_500"]["median"], 2) == pytest.approx(TC500[c][i]), (c, rate)
            assert round(s["timely_correct_per_second_1000"]["median"], 2) == pytest.approx(TC1000[c][i]), (c, rate)
            assert round(100 * s["accuracy_successful"]["median"], 2) == pytest.approx(ACCURACY[c][i]), (c, rate)
            assert round(s["startlux9b_attempts_per_offer"]["median"], 3) == pytest.approx(ATTEMPTS[c][i]), (c, rate)
        assert round(100 * recorded["summary"][c]["80"]["client_rejected_fraction"]["median"], 1) == REJECTED_80[c]


def test_one_arrival_trace_per_repeat_and_rate(recorded):
    offers = {}
    for cell in recorded["cells"].values():
        offers.setdefault((cell["repeat"], cell["rate"]), set()).add(cell["offered"])
    assert len(offers) == 12 and all(len(v) == 1 for v in offers.values())
    assert {offers[(r, 10)].pop() for r in range(3)} == {1127, 1147, 1197}  # traces differ between repeats


def test_repeat_wise_differences_match_the_report(recorded):
    for (contrast, rate), expected in PAIRED_500.items():
        values = recorded["paired"][contrast][str(rate)]["timely_correct_per_second_500"]["repeats"]
        # The report rounds exact differences half-up (15/120 = 0.125 prints as +0.13); allow that half-unit.
        assert all(abs(v - e) <= 0.005 + 1e-9 for v, e in zip(values, expected)), (contrast, rate, values)


def test_budget_accounting_matches_the_ledger_summary(recorded):
    acct = recorded["accounting"]
    budget_cells = [acct["budget"][str(r)] for r in RATES]
    assert sum(a["granted_at_cap"] for a in budget_cells) == 10  # two 20/s repeats ended one permit short
    assert acct["budget"]["20"]["granted_at_cap"] == 1
    assert [c - g for c, g in zip(acct["budget"]["20"]["cap_final"], acct["budget"]["20"]["granted"])] == [1, 0, 1]
    assert all(a["attempts"] == a["granted"] and all(g <= c for g, c in zip(a["granted"], a["cap_final"])) for a in budget_cells)
    lows = min(a["attempts_per_offer"]["min"] for a in budget_cells)
    highs = max(a["attempts_per_offer"]["max"] for a in budget_cells)
    assert (round(lows, 5), round(highs, 5)) == (0.09928, 0.09996)
    random_cells = [acct["random"][str(r)] for r in RATES]
    assert all(g < c for a in random_cells for g, c in zip(a["granted"], a["cap_final"]))  # random never fills its cap
    assert round(min(a["attempts_per_offer"]["min"] for a in random_cells), 3) == 0.077
    assert round(max(a["attempts_per_offer"]["max"] for a in random_cells), 3) == 0.097
    shares = [s for r in RATES for s in acct["threshold"][str(r)]["candidate_fraction_of_admitted"]["repeats"]]
    assert (round(100 * min(shares), 1), round(100 * max(shares), 1)) == (24.6, 26.3)
    denied = [s for r in (10, 20, 40) for s in acct["budget"][str(r)]["denied_fraction_of_candidates"]["repeats"]]
    assert 0.59 < min(denied) and max(denied) < 0.63
    denied80 = acct["budget"]["80"]["denied_fraction_of_candidates"]
    assert (round(100 * denied80["min"], 1), round(100 * denied80["max"], 1)) == (43.5, 46.5)
    for c, expected in RESCUE_HARM_40.items():
        assert tuple(zip(acct[c]["40"]["rescues"], acct[c]["40"]["harms"])) == expected
    for c in ("direct4b", "direct9b", "threshold"):
        assert all(acct[c][str(r)]["cap_applies"] is False and acct[c][str(r)]["cap_final"] is None for r in RATES)


def test_refit_status_matches_the_refit_acceptance(recorded):
    accepted = json.loads((REPO / "records/learnability-embeddings-refit-2026-11-18-acceptance.json").read_text())
    refit = recorded["refit"]
    assert refit["status"] == accepted["status"] == "PASS_FULL_TEXT_REFIT_REPRODUCED"
    assert (refit["arrays"], refit["rows"], refit["configurations"], refit["candidate_pairs"], refit["unique_problems"]) == \
        (176, 22437, 12, 36, 54)
    assert refit["max_abs_coefficient_difference"] == accepted["historical_replay"]["max_abs_coefficient_difference"]
    assert refit["primary_difference_pp"] == pytest.approx(0.921128382268277, abs=1e-12)
    assert refit["primary_ci95_pp"] == pytest.approx([-0.11396499238964992, 1.881819621363276], abs=1e-12)
    assert refit["supplement_sha256"].startswith("b1db99604470") and refit["bitwise_identical_score_vectors"] == 0
    assert any("MiniLM weights is outside this check" in s for s in refit["limitations"])


# Portable bundle integrity -----------------------------------------------------------------------

def test_tracked_bundle_rebuilds_byte_for_byte(tmp_path):
    built = lab.build(REPO, tmp_path / "rebuilt")
    for path in sorted(p for p in PORTABLE.rglob("*") if p.is_file() and p.name != ".DS_Store"):
        rel = path.relative_to(PORTABLE)
        assert (built.parent / rel).read_bytes() == path.read_bytes(), rel
    assert lab.verify_sources(PORTABLE, REPO) == {source: digest for source, digest, *_ in lab.INPUTS.values()}


def test_edited_copy_with_rehashed_manifest_is_rejected(tmp_path):
    bundle = _copy(tmp_path)
    cells = bundle / "accepted/budget-serving-cells.csv"
    cells.write_bytes(cells.read_bytes().replace(b",6.875,", b",6.975,", 1))
    with pytest.raises(StudyError, match="Accepted input copy differs from the accepted bytes"):
        lab.load_bundle(_rehash(bundle))


def test_edited_view_with_rehashed_manifest_is_rejected(tmp_path):
    bundle = _copy(tmp_path)
    data = json.loads((bundle / "budget_serving.json").read_text())
    data["summary"]["budget"]["40"]["timely_correct_per_second_500"]["median"] = 30.5
    (bundle / "budget_serving.json").write_bytes(canonical(data) + b"\n")
    with pytest.raises(StudyError, match="Portable view differs from the accepted results at .*budget.*median"):
        lab.load_bundle(_rehash(bundle))


def test_missing_or_unlisted_files_and_stale_hashes_are_rejected(tmp_path):
    bundle = _copy(tmp_path)
    (bundle / "accepted/budget-serving-paired.csv").unlink()
    with pytest.raises(StudyError, match="Portable file missing: accepted/budget-serving-paired.csv"):
        lab.load_bundle(bundle)
    bundle = _copy(tmp_path / "second")
    view_file = bundle / "budget_serving.json"
    view_file.write_bytes(view_file.read_bytes() + b" ")
    with pytest.raises(StudyError, match="Portable file hash/size mismatch: budget_serving.json"):
        lab.load_bundle(bundle)
    bundle = _copy(tmp_path / "third")
    manifest = json.loads((bundle / "manifest.json").read_text())
    manifest["files"]["extra.json"] = {"sha256": "0" * 64, "bytes": 0}
    (bundle / "manifest.json").write_bytes(canonical(manifest) + b"\n")
    with pytest.raises(StudyError, match="Invalid portable budget-serving manifest"):
        lab.load_bundle(bundle)


def test_changed_or_missing_tracked_source_fails_the_rebuild(tmp_path):
    repo = _repo_copy(tmp_path)
    assert lab.verify_sources(PORTABLE, repo)  # the minimal tree is complete
    paired = repo / "reports/budget-serving-2026-11-18/paired.csv"
    paired.write_bytes(paired.read_bytes().replace(b"-0.075", b"-0.076", 1))
    with pytest.raises(StudyError, match="Accepted source changed: reports/budget-serving-2026-11-18/paired.csv"):
        lab.verify_sources(PORTABLE, repo)
    paired.unlink()
    with pytest.raises(StudyError, match="Accepted source missing: reports/budget-serving-2026-11-18/paired.csv"):
        lab.verify_sources(PORTABLE, repo)


def test_changed_acceptance_record_or_protocol_is_not_re_pinned(tmp_path):
    repo = _repo_copy(tmp_path)
    record = repo / "records/learnability-embeddings-refit-2026-11-18-acceptance.json"
    record.write_bytes(record.read_bytes().replace(b'"PASS"', b'"FAIL"', 1))
    with pytest.raises(StudyError, match="Accepted source changed: records/learnability-embeddings-refit"):
        lab.build(repo, tmp_path / "out")
    repo = _repo_copy(tmp_path / "second")
    protocol = repo / "configs/budget_serving_protocol.json"
    protocol.write_bytes(protocol.read_bytes().replace(b'"workers": 16', b'"workers": 32', 1))
    with pytest.raises(StudyError, match="Accepted source changed: configs/budget_serving_protocol.json"):
        lab.build(repo, tmp_path / "out2")


def test_build_refuses_existing_or_source_directories(tmp_path):
    existing = tmp_path / "existing"
    existing.mkdir()
    with pytest.raises(StudyError, match="Output already exists"):
        lab.build(REPO, existing)
    repo = _repo_copy(tmp_path)
    with pytest.raises(StudyError, match="outside the accepted source directories"):
        lab.build(repo, repo / "reports/budget-serving-2026-11-18/new-bundle")


@pytest.mark.parametrize("mutate, message", [
    (lambda p: p["cells"][0].update(offered=str(int(p["cells"][0]["offered"]) + 1)), "do not add up"),
    (lambda p: [r.update(budget_granted=str(int(r["budget_granted"]) + 1), budget_denied=str(int(r["budget_denied"]) - 1),
                         startlux9b_attempts=str(int(r["startlux9b_attempts"]) + 1), ledger_reserved=str(int(r["ledger_reserved"]) + 1))
                for r in p["cells"] if r["cell_id"] == "r1-rate40-budget"], "ratio disagrees|within floor"),
    (lambda p: [r.update(timely_correct_per_second_500="nan") for r in p["cells"] if r["cell_id"] == "r0-rate10-random"],
     "not a finite"),
    (lambda p: [r.update(inflight_min_at_rejection="63") for r in p["cells"] if r["cell_id"] == "r0-rate80-budget"],
     "below 64 in flight"),
    (lambda p: p["summary"][0].update(timely_correct_per_second_500_median="6.95"), "summary direct4b/10"),
    (lambda p: p["paired"][0].update(r0="-0.085"), "paired budget - threshold at 10/s"),
    (lambda p: p["paired"][0].update(same_sign_all_repeats="False"), "sign flag"),
    (lambda p: p["cells"].pop(), "exactly the 60 accepted cells"),
    (lambda p: p["audit"]["gates"]["budget_cap"].update(failures=1), "PASS with zero failures"),
    (lambda p: p["refit"]["mutants"][0].update(caught=False), "mutant must be rejected"),
])
def test_semantic_guards_reject_internally_inconsistent_inputs(mutate, message):
    parsed = _parsed()
    mutate(parsed)
    with pytest.raises(StudyError, match=message):
        lab.derive(parsed)


def test_a_grant_beyond_the_cap_is_rejected_even_when_every_ratio_agrees():
    parsed = _parsed()
    row = next(r for r in parsed["cells"] if r["cell_id"] == "r0-rate80-budget")
    assert int(row["budget_granted"]) == int(row["offered"]) // 10  # this cell ended exactly at its cap
    for key in ("budget_granted", "startlux9b_attempts", "ledger_reserved"):
        row[key] = str(int(row[key]) + 1)
    row["budget_denied"] = str(int(row["budget_denied"]) - 1)
    row["startlux9b_attempts_per_offer"] = repr(int(row["startlux9b_attempts"]) / int(row["offered"]))
    with pytest.raises(StudyError, match=r"within floor\(offered / 10\)"):
        lab.derive(parsed)


def test_unequal_offers_across_deployments_are_rejected():
    parsed = _parsed()
    row = next(r for r in parsed["cells"] if r["cell_id"] == "r2-rate20-threshold")
    for key, delta in (("offered", 1), ("admitted", 1), ("successful", 1)):
        row[key] = str(int(row[key]) + delta)
    row["ledger_cap_final"] = str(int(row["offered"]) // 10)
    row["accuracy_successful"] = repr(int(row["correct"]) / int(row["successful"]))
    row["correct_per_offer"] = repr(int(row["correct"]) / int(row["offered"]))
    row["startlux9b_attempts_per_offer"] = repr(int(row["startlux9b_attempts"]) / int(row["offered"]))
    with pytest.raises(StudyError, match="did not share one arrival trace"):
        lab.derive(parsed)


# Page --------------------------------------------------------------------------------------------

def test_every_measured_rate_and_slo_renders(recorded):
    for rate in RATES:
        for slo in (500, 1000):
            out = view.show(recorded, rate, slo)
            assert all(isinstance(part, str) and part.startswith("<section") for part in out[:4])
            assert out[4]["selection"] == {"offered_rate_per_second": rate, "slo_ms": slo} and out[4]["model_calls"] == 0
            assert len(out[4]["cells"]) == 15
            assert re.search(r"\d+\.\d{3}/s", out[0])  # three-decimal rates: count/120 never ties


@pytest.mark.parametrize("rate", [30, 40.5, float("nan"), float("inf"), True, None, "fast", -10, 0])
def test_unmeasured_or_nonfinite_rates_are_rejected(recorded, rate):
    with pytest.raises(ValueError, match="No measured result for this selection"):
        view.show(recorded, rate, 500)


@pytest.mark.parametrize("slo", [750, 0, float("nan"), "fast", False])
def test_unmeasured_slos_are_rejected(recorded, slo):
    with pytest.raises(ValueError, match="No measured result for this selection"):
        view.show(recorded, 40, slo)


def test_selected_load_page_states_measured_values_and_scope(recorded):
    text = _plain(view.render_rate(recorded, 40, 500))
    assert "Direct StartLux-9B had the highest median, 29.633 timely-correct answers per second within 500 ms" in text
    assert "+0.292, +0.200, +0.258 per second relative to direct StartLux-4B" in text
    assert "−0.550, −0.525, −0.583 relative to direct StartLux-9B" in text
    assert "are not confidence intervals" in text and "a rejected offer adds no latency value" in text
    saturated = _plain(view.render_rate(recorded, 80, 500))
    assert "Capacity-bound at 80 requests/s" in saturated and "rejected 19.7% to 39.8% of offers" in saturated
    assert "64 requests already in flight" in saturated and "Direct StartLux-4B rejected none" in saturated
    assert "does not separate their contributions" in saturated and "200 ms per request" in saturated
    assert "55.858" in saturated
    for html in (view.render_rate(recorded, r, s) for r in RATES for s in (500, 1000)):
        lowered = _plain(html).lower()
        assert "meets the slo" not in lowered and "met the slo" not in lowered and "dollar" not in lowered


def test_accounting_distinguishes_threshold_budget_and_random(recorded):
    html = view.render_accounting(recorded, 20)
    text = _plain(html)
    assert "permits reached the final cap in 1 of 3 repeats" in text
    assert "not matched in realised calls" in text and "10% cap, budget and random only" in text
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", html)
    threshold_rows = [r for r in rows if "Threshold cascade · r" in r]
    assert len(threshold_rows) == 3 and all("not capped" in r for r in threshold_rows)
    assert "no cap" in html and "cap applies" in html
    saturated = _plain(view.render_accounting(recorded, 80))
    assert "Rejected offers raise the cap but produce no StartLux-4B answer to flag" in saturated
    assert "0.607–0.631 attempts per offer" in saturated


def test_all_rates_table_and_overview_use_measured_medians(recorded):
    secondary = _plain(view.render_all_rates(recorded, 1000, 80))
    assert "80/s (selected)" in secondary and "31.675" in secondary and "8.858" in secondary
    overview = _plain(view.render_budget_overview(recorded))
    numbers = [float(x) for x in re.findall(r"\d+\.\d{3}", overview)]
    for c in CONDITIONS:
        assert all(any(abs(n - v) <= 0.005 + 1e-9 for n in numbers) for v in TC500[c]), c


def test_refit_status_and_learnability_limits_are_additive(recorded):
    from decision_study.lab import learnability as learn, learnability_view as learn_view
    data = learn.load_bundle(REPO / "reports/decision-lab-learnability-2026-11-15")
    old = _plain(learn_view.render_limits(data))
    assert "cannot be replayed from this evidence" in old  # unchanged without the 11/18 evidence
    new = _plain(learn_view.render_limits(data, recorded["refit"]))
    assert "omitted the 176 frozen embedding matrices" in new and "replays no training" in new
    assert "cannot be replayed" not in new and "were not regenerated from model weights" in new
    status = _plain(learn_view.render_refit_status(recorded["refit"]))
    assert "PASS_FULL_TEXT_REFIT_REPRODUCED" in status and "+0.921 pp" in status
    assert "95% CI −0.114 to +1.882 pp" in status and "not regenerated from the MiniLM weights" in status


# App and CLI integration -------------------------------------------------------------------------

OLD = (REPO / "reports/decision-lab-2026-11-04", REPO / "reports/decision-lab-2026-11-02",
       REPO / "reports/decision-lab-followups-2026-11-10", REPO / "reports/decision-lab-learnability-2026-11-15")


def test_app_adds_the_budget_tab_and_keeps_old_tabs(recorded):
    gr = pytest.importorskip("gradio")
    from decision_study.lab import app
    built = app.create_app(*OLD, PORTABLE)
    tabs = [b.label for b in built.blocks.values() if isinstance(b, gr.Tab)]
    assert tabs.index("ANLI learnability") < tabs.index("Budget serving") < tabs.index("Direct accuracy") < tabs.index("V1 replay")
    assert {"Overview", "V2 · SQuAD", "V3 · ANLI", "Follow-ups"} <= set(tabs)
    fns = {fn.api_name: fn for fn in built.fns.values() if fn.api_name}
    assert {"budget_serving_view", "learnability_view", "followup_serving_rate", "direct_accuracy_column"} <= set(fns)
    out = fns["budget_serving_view"].fn(1000, 80)
    assert "31.675" in out[3] and out[4]["selection"] == {"offered_rate_per_second": 80, "slo_ms": 1000}
    html = " ".join(str(b.value) for b in built.blocks.values() if isinstance(b, gr.HTML))
    assert "Reproducibility update · full text-router refit" in html and "Online budget follow-up" in html
    hero = next(b.value for b in built.blocks.values() if isinstance(b, gr.HTML) and "ds-hero" in str(b.value))
    assert "Recorded V1–V3, follow-up, learnability and budget-serving evidence." in hero
    without = app.create_app(*OLD)
    assert "Budget serving" not in [b.label for b in without.blocks.values() if isinstance(b, gr.Tab)]
    old_html = " ".join(str(b.value) for b in without.blocks.values() if isinstance(b, gr.HTML))
    assert "Reproducibility update" not in old_html and "cannot be replayed from this evidence" in old_html


def test_cli_check_reports_budget_serving_and_refit_with_zero_model_calls(capsys):
    from decision_study.lab import cli
    assert cli.main(["check"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "verified" and report["model_calls"] == 0
    budget = report["budget_serving"]
    assert (budget["cells"], budget["offers"], budget["client_rejected"], budget["accepted_sources_rechecked"]) == (60, 269195, 36559, 5)
    assert budget["rates_per_second"] == list(RATES) and budget["slos_ms"] == [500, 1000]
    assert budget["independent_audit"] == {"status": "PASS_INDEPENDENT_SERVING_AUDIT", "gates": 33, "checks": 1856775}
    refit = report["study4_refit"]
    assert refit["status"] == "PASS_FULL_TEXT_REFIT_REPRODUCED" and refit["embeddings_regenerated_from_model_weights"] is False
    assert (refit["configurations"], refit["distinct_fitting_problems"]) == (12, 54)


def test_cli_check_fails_when_a_budget_source_changed(tmp_path, capsys):
    from decision_study.lab import cli
    repo = _repo_copy(tmp_path, learnability=True)
    source = repo / "reports/budget-serving-2026-11-18/summary.csv"
    source.write_bytes(source.read_bytes().replace(b"6.9,", b"6.8,", 1))
    with pytest.raises(SystemExit) as stopped:
        cli.main(["check", "--repo-root", str(repo)])
    assert stopped.value.code == 2
    assert "Accepted source changed: reports/budget-serving-2026-11-18/summary.csv" in capsys.readouterr().err


def test_cli_build_writes_a_new_bundle_only(tmp_path, capsys):
    from decision_study.lab import cli
    target = tmp_path / "bundle"
    assert cli.main(["build-budget-serving", "--bundle", str(target)]) == 0
    assert (target / "budget_serving.json").read_bytes() == (PORTABLE / "budget_serving.json").read_bytes()
    with pytest.raises(SystemExit) as stopped:
        cli.main(["build-budget-serving", "--bundle", str(target)])
    assert stopped.value.code == 2 and "Output already exists" in capsys.readouterr().err
