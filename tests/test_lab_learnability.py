"""Guards for the portable ANLI learnability evidence and its two Decision Lab pages.

Expected numbers are typed from the accepted sources (reports/learnability-2026-11-15/results.json and
the accepted report, the learnability fitting audit, records/anli-learnability-2026-11-15-acceptance.json) and
from paper Table 2, independently of the implementation. Tampered copies live in temporary
directories only; no tracked artifact is modified.
"""
import hashlib
import itertools
import json
import re
import shutil
from pathlib import Path

import pytest

from decision_study.common import StudyError, canonical
from decision_study.lab import learnability as lab

REPO = Path(__file__).resolve().parents[1]
PORTABLE = REPO / "reports/decision-lab-learnability-2026-11-15"
RESULTS = "reports/learnability-2026-11-15/results.json"
ACCEPTANCE = "records/anli-learnability-2026-11-15-acceptance.json"
DIRECT_ACCEPTANCE = "records/direct-matrix-formal-2026-11-11-acceptance.json"

# (correct, deferred, rescues, harms) typed from results.json; quota handoffs are floor(0.1 N).
QUOTA = {
    "eligible_dev": {"qwen9b/n1800/front": (1234, 173, 4, 33), "qwen9b/n1800/text": (1250, 173, 17, 30),
                     "qwen9b/n6000/front": (1223, 173, 4, 44), "qwen9b/n6000/text": (1244, 173, 18, 37),
                     "qwen9b/n18000/front": (1233, 173, 7, 37), "qwen9b/n18000/text": (1249, 173, 14, 28),
                     "startlux9b/n1800/front": (1286, 173, 36, 13), "startlux9b/n1800/text": (1265, 173, 10, 8),
                     "startlux9b/n6000/front": (1287, 173, 37, 13), "startlux9b/n6000/text": (1266, 173, 10, 7),
                     "startlux9b/n18000/front": (1290, 173, 39, 12), "startlux9b/n18000/text": (1272, 173, 18, 9)},
    "train_holdout": {"qwen9b/n1800/front": (1598, 180, 2, 13), "qwen9b/n1800/text": (1597, 180, 6, 18),
                      "qwen9b/n6000/front": (1610, 180, 6, 5), "qwen9b/n6000/text": (1591, 180, 5, 23),
                      "qwen9b/n18000/front": (1602, 180, 0, 7), "qwen9b/n18000/text": (1591, 180, 8, 26),
                      "startlux9b/n1800/front": (1621, 180, 18, 6), "startlux9b/n1800/text": (1616, 180, 9, 2),
                      "startlux9b/n6000/front": (1622, 180, 20, 7), "startlux9b/n6000/text": (1612, 180, 5, 2),
                      "startlux9b/n18000/front": (1623, 180, 22, 8), "startlux9b/n18000/text": (1612, 180, 7, 4)},
}
THRESHOLD = {
    "eligible_dev": {"qwen9b/n1800/front": (1263, 0, 0, 0), "qwen9b/n1800/text": (1263, 11, 1, 1),
                     "qwen9b/n6000/front": (1263, 0, 0, 0), "qwen9b/n6000/text": (1263, 0, 0, 0),
                     "qwen9b/n18000/front": (1263, 0, 0, 0), "qwen9b/n18000/text": (1256, 64, 4, 11),
                     "startlux9b/n1800/front": (1267, 38, 9, 5), "startlux9b/n1800/text": (1263, 0, 0, 0),
                     "startlux9b/n6000/front": (1287, 250, 42, 18), "startlux9b/n6000/text": (1266, 107, 8, 5),
                     "startlux9b/n18000/front": (1291, 438, 58, 30), "startlux9b/n18000/text": (1273, 156, 17, 7)},
    "train_holdout": {"qwen9b/n1800/front": (1609, 0, 0, 0), "qwen9b/n1800/text": (1609, 5, 0, 0),
                      "qwen9b/n6000/front": (1609, 0, 0, 0), "qwen9b/n6000/text": (1609, 0, 0, 0),
                      "qwen9b/n18000/front": (1609, 0, 0, 0), "qwen9b/n18000/text": (1600, 82, 3, 12),
                      "startlux9b/n1800/front": (1615, 22, 6, 0), "startlux9b/n1800/text": (1609, 0, 0, 0),
                      "startlux9b/n6000/front": (1623, 126, 20, 6), "startlux9b/n6000/text": (1610, 104, 2, 1),
                      "startlux9b/n18000/front": (1623, 188, 22, 8), "startlux9b/n18000/text": (1614, 184, 9, 4)},
}
# Frozen deployment thresholds: handoffs out of the 900 selection inputs (fitting audit, cells_summary).
SELECTION_DEFERRED = {"qwen9b/n1800/front": 0, "qwen9b/n1800/text": 11, "qwen9b/n6000/front": 0, "qwen9b/n6000/text": 0,
                      "qwen9b/n18000/front": 0, "qwen9b/n18000/text": 32, "startlux9b/n1800/front": 14,
                      "startlux9b/n1800/text": 0, "startlux9b/n6000/front": 66, "startlux9b/n6000/text": 87,
                      "startlux9b/n18000/front": 87, "startlux9b/n18000/text": 87}
DIRECT = {"eligible_dev": {"startlux4b": 1263, "qwen9b": 1072, "startlux9b": 1295},
          "train_holdout": {"startlux4b": 1609, "qwen9b": 1456, "startlux9b": 1643}}
N = {"eligible_dev": 1737, "train_holdout": 1800}
# Paper Table 2 (tab:direct), † = retrospective. Columns: CLINC, S1, S2, ANLI test.
TABLE2 = {
    "Kev-4B": ["77.50", "81.35", "80.55†", "54.09†"],
    "StartLux-4B": ["93.50", "91.25", "91.78", "74.19"],
    "StartLux-9B": ["95.83†", "92.15†", "93.65†", "76.69†"],
    "Qwen3.5-4B": ["88.00", "86.00", "85.95", "55.41"],
    "Qwen3.5-9B": ["93.00†", "86.65†", "87.60†", "66.22"],
    "TF-IDF + LR (400)": ["73.83†", "52.90†", "54.15†", "34.25†"],
    "TF-IDF + LR (1,600)": ["84.50†", "52.65†", "57.40†", "36.00†"],
    "MiniLM + LR (400)": ["90.67†", "55.50†", "52.10†", "35.06†"],
    "MiniLM + LR (1,600)": ["93.17†", "56.85†", "59.05†", "35.25†"],
}
MATRIX_CORRECT = {"kev4b": (465, 1627, 3222, 1731), "startlux4b": (561, 1825, 3671, 2374),
                  "startlux9b": (575, 1843, 3746, 2454), "qwen4b": (528, 1720, 3438, 1773),
                  "qwen9b": (558, 1733, 3504, 2119), "tfidf400": (443, 1058, 2166, 1096),
                  "tfidf1600": (507, 1053, 2296, 1152), "minilm400": (544, 1110, 2084, 1122),
                  "minilm1600": (559, 1137, 2362, 1128)}
FROZEN_LAB_BUNDLES = {
    "reports/decision-lab-2026-11-02/lab.json": "927d6d3b253b0f43d5990b067cc12ff56bb911000d9ea8eaf0b4b597eb5c5b3c",
    "reports/decision-lab-2026-11-02/manifest.json": "a4606ed31ea5b45bc2a81abf027b4d59c8258c64d80d7386b8267634f5c6767d",
    "reports/decision-lab-2026-11-04/manifest.json": "8e203be607304430e119f2d30d15eb60b838a0609951342aa8759b6d6f1aec00",
    "reports/decision-lab-2026-11-04/study.json": "49c19f7907b15c3cb6752f86885ba66023ececa36630e67ee71906e075b9c94a",
    "reports/decision-lab-followups-2026-11-10/followups.json": "430fcbedf64157fa29ada0f4e13cd970002e71aa5a3899ce6a3724ba6a79c7a0",
    "reports/decision-lab-followups-2026-11-10/manifest.json": "fe7b7d741cd352545d8c69cf6701830d24a34dafa7ee454707141a6afc03fb59",
}


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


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


def _rewrite_payload(directory: Path, mutate) -> Path:
    data = json.loads((directory / "learnability.json").read_text())
    mutate(data)
    (directory / "learnability.json").write_bytes(canonical(data) + b"\n")
    return _rehash(directory)


def _repo_copy(tmp_path) -> Path:
    """A minimal clean source tree holding only the tracked files the builder reads."""
    from decision_study.lab import followups
    root = tmp_path / "repo"
    needed = {path for path, _ in lab.RECORDS.values()} | {source for source, *_ in lab.INPUTS.values()}
    needed |= {lab.STATISTICS_AUDIT, lab.PROTOCOL, followups.FOLLOWUP_MANIFEST[0], followups.SIZE_EVALUATION}
    for relative in needed:
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO / relative, target)
    return root


# Accepted content --------------------------------------------------------------------------------

def test_primary_and_secondary_estimates_match_the_acceptance_record(recorded):
    accepted = json.loads((REPO / ACCEPTANCE).read_text())["primary"]
    p = recorded["primary"]
    assert (p["population"], p["fallback"], p["labels"], p["mode"]) == ("eligible_dev", "qwen9b", 18000, "quota")
    assert p["difference_pp"] == pytest.approx(0.921128382268277, abs=1e-12) == pytest.approx(accepted["accuracy_difference_pp"])
    assert p["ci95_pp"] == pytest.approx([-0.11396499238964992, 1.881819621363276], abs=1e-12)
    assert p["ci95_pp"] == pytest.approx(accepted["ci95_pp"], abs=1e-12)
    assert (p["text"]["correct"], p["front"]["correct"], p["direct_front_model"]["correct"], p["n"]) == (1249, 1233, 1263, 1737)
    assert p["difference_correct"] == 16 and (p["replicates"], p["seed"], p["premise_groups"]) == (2000, 20261113, 1540)
    s = p["secondary"]
    assert s["population"] == "train_holdout" and (s["text"]["correct"], s["front"]["correct"], s["n"]) == (1591, 1602, 1800)
    assert s["difference_pp"] == pytest.approx(-0.6111111111, abs=1e-9)
    assert s["ci95_pp"] == pytest.approx([-1.2115256426280049, 0.2200524255965418], abs=1e-12)


@pytest.mark.parametrize("mode, table", [("quota", QUOTA), ("threshold", THRESHOLD)])
@pytest.mark.parametrize("population", ["eligible_dev", "train_holdout"])
def test_every_result_cell_matches_the_accepted_counts(recorded, population, mode, table):
    cells = recorded["populations"][population]["cells"]
    assert set(cells) == set(table[population])
    for key, (correct, deferred, rescues, harms) in table[population].items():
        r = cells[key][mode]
        assert (r["correct"], r["deferred"], r["rescues"], r["harms"]) == (correct, deferred, rescues, harms), key
        assert r["accuracy"] == correct / N[population] and r["defer_fraction"] == deferred / N[population]
        assert r["net_correct_vs_front"] == correct - DIRECT[population]["startlux4b"]


def test_direct_baselines_and_reference_routes(recorded):
    for population, models in DIRECT.items():
        assert {m: d["correct"] for m, d in recorded["populations"][population]["direct"].items()} == models
    refs = recorded["populations"]["eligible_dev"]["references"]
    assert [(refs["qwen9b"][k]["correct"], refs["qwen9b"][k]["rescues"], refs["qwen9b"][k]["harms"])
            for k in ("confidence", "random", "oracle_hindsight")] == [(1255, 28, 36), (1250, 13, 26), (1399, 136, 0)]
    assert refs["startlux9b"]["oracle_hindsight"]["correct"] == 1392


def test_offline_quota_and_selection_thresholds(recorded):
    assert recorded["populations"]["eligible_dev"]["quota"] == {"deferred": 173, "fraction": 173 / 1737}
    assert recorded["populations"]["train_holdout"]["quota"] == {"deferred": 180, "fraction": 0.1}
    for key, deferred in SELECTION_DEFERRED.items():
        t = recorded["configurations"][key]["threshold"]
        assert (t["selection_deferred"], t["selection_n"], t["selection_cap"]) == (deferred, 900, 90), key
        assert (t["value"] is None) == (deferred == 0)
    worst = recorded["populations"]["eligible_dev"]["cells"]["startlux9b/n18000/front"]["threshold"]
    assert (worst["deferred"], round(100 * worst["defer_fraction"], 2)) == (438, 25.22)


def test_only_one_primary_comparison_and_one_secondary_interval(recorded):
    roles = {(pop, key): (c["role"], c["interval"] is not None)
             for pop, data in recorded["populations"].items() for key, c in data["comparisons"].items()}
    assert len(roles) == 12
    assert {k for k, (role, _) in roles.items() if role == "primary"} == {("eligible_dev", "qwen9b/n18000")}
    assert {k for k, (role, _) in roles.items() if role == "secondary"} == {("train_holdout", "qwen9b/n18000")}
    assert {k for k, (_, has) in roles.items() if has} == {("eligible_dev", "qwen9b/n18000"), ("train_holdout", "qwen9b/n18000")}
    # Qwen with 1,800 labels has the same +16 point difference but stays descriptive, without an interval.
    same = recorded["populations"]["eligible_dev"]["comparisons"]["qwen9b/n1800"]
    assert (same["difference_correct"], same["role"], same["interval"]) == (16, "descriptive", None)


def test_copies_are_the_tracked_bytes_fixed_by_their_acceptance_records():
    copies = {"accepted/learnability-results.json": (RESULTS, ACCEPTANCE, ("selected_evidence", RESULTS)),
              "accepted/learnability-fitting-audit.json": ("reports/learnability-2026-11-15/audit/fitting.json", ACCEPTANCE,
                                                           ("selected_evidence", "reports/learnability-2026-11-15/audit/fitting.json")),
              "accepted/direct-matrix.csv": ("reports/direct-matrix-2026-11-11/matrix.csv", DIRECT_ACCEPTANCE,
                                             ("evidence_sha256", "matrix.csv")),
              "accepted/cpu-matrix.csv": ("reports/cpu-matrix-2026-11-11/matrix.csv", "records/cpu-matrix-2026-11-11-acceptance.json",
                                          ("evidence_sha256", "matrix.csv")),
              "accepted/clinc-cpu-baselines.csv": ("reports/cheap-baselines-2026-11-04/summary.csv",
                                                   "records/cheap-baselines-acceptance-2026-11-04.json",
                                                   ("report_files_sha256", "reports/cheap-baselines-2026-11-04/summary.csv"))}
    manifest = json.loads((PORTABLE / "manifest.json").read_text())
    assert set(manifest["files"]) == set(copies) | {"learnability.json"}
    for name, (source, record, (field, entry)) in copies.items():
        data = (PORTABLE / name).read_bytes()
        assert data == (REPO / source).read_bytes(), name
        assert _sha(data) == json.loads((REPO / record).read_text())[field][entry] == manifest["files"][name]["sha256"]


def test_bundle_holds_no_raw_text_gold_or_machine_details():
    for path in PORTABLE.rglob("*"):
        if path.is_file() and path.name != ".DS_Store":
            text = path.read_text(encoding="utf-8")
            assert path.stat().st_size < 64_000, path
            for forbidden in ("/Users/", "/home/", "zhanj289", "sc1ns", "slurm", "hostname", "sample_id", '"anli:', "127.0.0.1"):
                assert forbidden not in text, (path, forbidden)
    assert json.loads((PORTABLE / "learnability.json").read_text())["model_calls"] == 0


def test_matrix_keeps_accepted_cells_and_retrospective_scope(recorded):
    m = recorded["matrix"]
    datasets = ("clinc", "squad1", "squad2", "anli")
    assert [(d["id"], d["n"]) for d in m["datasets"]] == [("clinc", 600), ("squad1", 2000), ("squad2", 4000), ("anli", 3200)]
    assert {f"{s}/{d}": m["cells"][f"{s}/{d}"]["correct"] for s in MATRIX_CORRECT for d in datasets} == \
        {f"{s}/{d}": c for s, counts in MATRIX_CORRECT.items() for d, c in zip(datasets, counts)}
    retro = {k for k, c in m["cells"].items() if c["retrospective"]}
    llm_retro = {"startlux9b/clinc", "qwen9b/clinc", "startlux9b/squad1", "qwen9b/squad1", "kev4b/squad2",
                 "startlux9b/squad2", "qwen9b/squad2", "kev4b/anli", "startlux9b/anli"}
    cpu = {f"{s}/{d}" for s in ("tfidf400", "tfidf1600", "minilm400", "minilm1600") for d in datasets}
    assert retro == llm_retro | cpu and len(m["cells"]) == 36
    assert m["cells"]["startlux9b/anli"]["origin"] == "size_control"
    # The learnability populations never replace the official ANLI test column.
    assert all(c["n"] == 3200 for k, c in m["cells"].items() if k.endswith("/anli"))
    assert not any(c["n"] in (1737, 1800) for c in m["cells"].values())


def test_frozen_lab_bundles_are_byte_unchanged():
    assert {path: _sha((REPO / path).read_bytes()) for path in FROZEN_LAB_BUNDLES} == FROZEN_LAB_BUNDLES


# Portable tamper guards --------------------------------------------------------------------------

def test_changed_payload_bytes_fail_the_checksum(tmp_path):
    directory = _copy(tmp_path)
    path = directory / "learnability.json"
    path.write_bytes(path.read_bytes().replace(b'"correct":1249', b'"correct":1250', 1))
    with pytest.raises(StudyError, match="hash/size mismatch: learnability.json"):
        lab.load_bundle(directory)


@pytest.mark.parametrize("name, message", [("accepted/cpu-matrix.csv", "Portable file missing: accepted/cpu-matrix.csv"),
                                           ("learnability.json", "Portable file missing: learnability.json"),
                                           ("manifest.json", "manifest missing")])
def test_missing_portable_file_is_named(tmp_path, name, message):
    directory = _copy(tmp_path)
    (directory / name).unlink()
    with pytest.raises(StudyError, match=message):
        lab.load_bundle(directory)


def test_changed_accepted_copy_is_rejected_even_after_rehashing(tmp_path):
    directory = _copy(tmp_path)
    copy = directory / "accepted/learnability-results.json"
    copy.write_bytes(copy.read_bytes().replace(b'"correct":1249', b'"correct":1250', 1))
    assert copy.read_bytes() != (REPO / RESULTS).read_bytes()
    with pytest.raises(StudyError, match="Accepted input copy differs from the accepted bytes: accepted/learnability-results.json"):
        lab.load_bundle(_rehash(directory))


@pytest.mark.parametrize("mutate, where", [
    (lambda d: d["primary"]["ci95_pp"].__setitem__(0, 0.05), r"\$\.primary\.ci95_pp\[0\]"),
    (lambda d: d["populations"]["eligible_dev"]["cells"]["qwen9b/n18000/text"]["quota"].__setitem__("correct", 1263),
     r"\$\.populations\.eligible_dev\.cells\.qwen9b/n18000/text\.quota\.correct"),
    (lambda d: d["populations"]["eligible_dev"]["comparisons"]["qwen9b/n1800"].__setitem__(
        "interval", d["populations"]["eligible_dev"]["comparisons"]["qwen9b/n18000"]["interval"]),
     r"\$\.populations\.eligible_dev\.comparisons\.qwen9b/n1800\.interval"),
    (lambda d: d["populations"]["train_holdout"]["comparisons"]["qwen9b/n18000"].__setitem__("role", "primary"),
     r"\$\.populations\.train_holdout\.comparisons\.qwen9b/n18000\.role"),
    (lambda d: d["populations"]["eligible_dev"]["cells"]["startlux9b/n18000/front"]["threshold"].__setitem__("deferred", 173),
     r"\$\.populations\.eligible_dev\.cells\.startlux9b/n18000/front\.threshold\.deferred"),
    (lambda d: d["design"]["fitting_labels"].append(12000), r"\$\.design\.fitting_labels"),
    (lambda d: d["matrix"]["cells"]["startlux4b/anli"].__setitem__("n", 1737), r"\$\.matrix\.cells\.startlux4b/anli\.n"),
    (lambda d: d["matrix"]["cells"]["qwen9b/anli"].__setitem__("retrospective", True), r"\$\.matrix\.cells\.qwen9b/anli\.retrospective"),
    (lambda d: d.__setitem__("model_calls", 1), r"\$\.model_calls"),
])
def test_rehashed_view_tampering_is_rejected(tmp_path, mutate, where):
    directory = _rewrite_payload(_copy(tmp_path), mutate)
    with pytest.raises(StudyError, match="Portable view differs from the accepted results at " + where):
        lab.load_bundle(directory)


def test_unsupported_schema_and_manifest_are_rejected(tmp_path):
    directory = _rewrite_payload(_copy(tmp_path), lambda d: d.__setitem__("kind", "decision-study-learnability-lab-v2"))
    with pytest.raises(StudyError, match="Unsupported learnability evidence schema"):
        lab.load_bundle(directory)
    other = _copy(tmp_path / "second")
    manifest = json.loads((other / "manifest.json").read_text())
    manifest["files"]["accepted/extra.json"] = {"sha256": "0" * 64, "bytes": 0}
    (other / "manifest.json").write_bytes(canonical(manifest) + b"\n")
    with pytest.raises(StudyError, match="Invalid portable learnability manifest"):
        lab.load_bundle(other)


def test_symlinked_copy_is_rejected(tmp_path):
    directory = _copy(tmp_path)
    target = directory / "accepted/direct-matrix.csv"
    target.unlink()
    target.symlink_to(REPO / "reports/direct-matrix-2026-11-11/matrix.csv")
    with pytest.raises(StudyError, match="Symlink"):
        lab.load_bundle(directory)


# Tracked-source provenance -----------------------------------------------------------------------

def test_clean_source_copy_rebuilds_the_bundle_byte_for_byte(tmp_path):
    repo = _repo_copy(tmp_path)
    built = lab.build(repo, tmp_path / "rebuilt").parent
    names = {p.relative_to(PORTABLE).as_posix() for p in PORTABLE.rglob("*") if p.is_file() and p.name != ".DS_Store"}
    assert names == {p.relative_to(built).as_posix() for p in built.rglob("*") if p.is_file()}
    for name in names:
        assert (built / name).read_bytes() == (PORTABLE / name).read_bytes(), name
    assert set(lab.verify_sources(PORTABLE, repo)) == {source for source, *_ in lab.INPUTS.values()}


def test_changed_or_missing_tracked_source_fails_build_and_check(tmp_path):
    repo = _repo_copy(tmp_path)
    source = repo / RESULTS
    source.write_bytes(source.read_bytes().replace(b'"correct":1249', b'"correct":1250', 1))
    with pytest.raises(StudyError, match=f"Accepted source changed: {re.escape(RESULTS)}"):
        lab.build(repo, tmp_path / "out")
    with pytest.raises(StudyError, match="Accepted source changed"):
        lab.verify_sources(PORTABLE, repo)
    source.unlink()
    with pytest.raises(StudyError, match=f"Accepted source missing: {re.escape(RESULTS)}"):
        lab.verify_sources(PORTABLE, repo)


def _repin(monkeypatch, repo: Path, key: str, edit):
    """Edit an acceptance record and pin its new hash, so only the semantic cross-check can object."""
    path, _ = lab.RECORDS[key]
    record = json.loads((repo / path).read_text())
    edit(record)
    data = json.dumps(record, indent=2).encode()
    (repo / path).write_bytes(data)
    monkeypatch.setitem(lab.RECORDS, key, (path, _sha(data)))


def test_accepted_summary_mismatch_survives_repinning(tmp_path, monkeypatch):
    repo = _repo_copy(tmp_path)
    _repin(monkeypatch, repo, "learnability", lambda r: r["primary"]["ci95_pp"].__setitem__(0, -0.2))
    with pytest.raises(StudyError, match="Accepted summary mismatch"):
        lab.build(repo, tmp_path / "out")


def test_matrix_acceptance_mismatch_names_the_cell(tmp_path, monkeypatch):
    repo = _repo_copy(tmp_path)
    _repin(monkeypatch, repo, "direct_matrix", lambda r: r["matrix"]["startlux4b-squad2"].__setitem__("correct", 3672))
    with pytest.raises(StudyError, match="Accepted summary mismatch: direct matrix cell startlux4b/squad2"):
        lab.build(repo, tmp_path / "out")


def test_record_must_fix_the_pinned_input(tmp_path, monkeypatch):
    repo = _repo_copy(tmp_path)
    _repin(monkeypatch, repo, "learnability", lambda r: r["selected_evidence"].__setitem__(RESULTS, "0" * 64))
    with pytest.raises(StudyError, match=f"does not fix {re.escape(RESULTS)}"):
        lab.build(repo, tmp_path / "out")


def test_build_refuses_existing_or_source_directory_output(tmp_path):
    existing = tmp_path / "existing"
    existing.mkdir()
    with pytest.raises(StudyError, match="already exists"):
        lab.build(REPO, existing)
    with pytest.raises(StudyError, match="outside the accepted source directories"):
        lab.build(REPO, REPO / "reports/learnability-2026-11-15/lab-bundle-must-not-exist")
    assert not (REPO / "reports/learnability-2026-11-15/lab-bundle-must-not-exist").exists()


def test_build_script_writes_and_verifies_a_new_bundle(tmp_path, capsys):
    import importlib.util
    spec = importlib.util.spec_from_file_location("build_lab_learnability", REPO / "scripts/build_lab_learnability.py")
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    assert script.main(["--bundle", str(tmp_path / "bundle")]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "built_and_verified" and report["model_calls"] == 0
    assert (tmp_path / "bundle/learnability.json").read_bytes() == (PORTABLE / "learnability.json").read_bytes()


# Selections and rendering ------------------------------------------------------------------------

view = pytest.importorskip("decision_study.lab.learnability_view")


def _plain(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def test_changing_each_control_updates_the_numbers(recorded):
    default = _plain(view.render_selection(recorded, *view.DEFAULT))
    for text in ("71.91%", "1,249 of 1,737 correct", "Handed to Qwen3.5-9B 173", "9.96% of inputs", "Rescued 14", "Harmed 28"):
        assert text in default
    changes = {
        ("eligible_dev", "qwen9b", 18000, "front", "quota"): ("70.98%", "1,233 of 1,737 correct", "Rescued 7", "Harmed 37"),
        ("eligible_dev", "qwen9b", 1800, "text", "quota"): ("71.96%", "1,250 of 1,737 correct", "Rescued 17", "Harmed 30"),
        ("eligible_dev", "startlux9b", 18000, "text", "quota"): ("73.23%", "1,272 of 1,737 correct", "Handed to StartLux-9B 173"),
        ("eligible_dev", "qwen9b", 18000, "text", "threshold"): ("72.31%", "1,256 of 1,737 correct", "3.68% of inputs",
                                                                 "32 of 900 (3.56%)"),
        ("train_holdout", "qwen9b", 18000, "text", "quota"): ("88.39%", "1,591 of 1,800 correct", "10.00% of inputs", "Harmed 26"),
    }
    for choice, texts in changes.items():
        html = _plain(view.render_selection(recorded, *choice))
        assert html != default
        for text in texts:
            assert text in html, (choice, text)


def test_primary_interval_and_label_appear_only_on_the_primary_arms(recorded):
    design = recorded["design"]
    for choice in itertools.product(design["populations"], design["fallbacks"], design["fitting_labels"],
                                    design["features"], design["modes"]):
        population, fallback, labels, _, mode = choice
        html = view.render_selection(recorded, *choice)
        primary = (population, fallback, labels, mode) == ("eligible_dev", "qwen9b", 18000, "quota")
        secondary = (population, fallback, labels, mode) == ("train_holdout", "qwen9b", 18000, "quota")
        assert ("−0.114 to +1.882 pp" in html) is primary, choice
        assert ("Arm of the prespecified primary comparison" in html) is primary, choice
        assert ("−1.212 to +0.220 pp" in html) is secondary, choice
        assert ("95% CI" in html) is (primary or secondary), choice


def test_same_point_difference_elsewhere_is_labelled_descriptive(recorded):
    html = _plain(view.render_selection(recorded, "eligible_dev", "qwen9b", 1800, "text", "quota"))
    assert "Text − front: +0.921 pp (point difference)" in html and "has no interval" in html
    assert "Descriptive configuration" in html and "95% CI" not in html


def test_threshold_mode_reports_selection_and_observed_handoffs(recorded):
    html = _plain(view.render_selection(recorded, "eligible_dev", "startlux9b", 18000, "front", "threshold"))
    assert "handed off 87 (9.67%) under a cap of 90 (10%)" in html
    assert "it handed off 438 of 1,737 (25.22%)" in html and "Above 10% on new inputs" in html
    assert "Deployment-threshold reference · descriptive" in html and "95% CI" not in html
    budget = _plain(view.render_budget(recorded, "eligible_dev", "startlux9b", 18000, "front", "threshold"))
    assert "173 of 1,737 here (9.96%)" in budget and "between 0.00% and 25.22% of inputs" in budget
    assert "87 of 900 handoffs (9.67%) on the selection set and 438 of 1,737 (25.22%) on eligible dev" in budget
    holdout = _plain(view.render_budget(recorded, "train_holdout", "qwen9b", 18000, "text", "quota"))
    assert "180 of 1,800 here (10.00%)" in holdout and "188 of 1,800 (10.44%)" in holdout
    none = _plain(view.render_selection(recorded, "eligible_dev", "qwen9b", 18000, "front", "threshold"))
    assert "hands off nothing" in none and "72.71%" in none


def test_quota_mode_always_hands_off_floor_of_ten_percent(recorded):
    for population, (count, share) in {"eligible_dev": ("173", "9.96%"), "train_holdout": ("180", "10.00%")}.items():
        for fallback, labels, features in itertools.product(("qwen9b", "startlux9b"), (1800, 6000, 18000), ("front", "text")):
            html = _plain(view.render_selection(recorded, population, fallback, labels, features, "quota"))
            assert f"Handed to {'Qwen3.5-9B' if fallback == 'qwen9b' else 'StartLux-9B'} {count} {share} of inputs" in html


@pytest.mark.parametrize("choice", [
    ("eligible_dev", "qwen9b", 12000, "text", "quota"), ("eligible_dev", "qwen9b", 0, "text", "quota"),
    ("eligible_dev", "qwen9b", 18000.5, "text", "quota"), ("eligible_dev", "qwen9b", "18000x", "text", "quota"),
    ("eligible_dev", "qwen9b", True, "text", "quota"), ("eligible_dev", "qwen9b", None, "text", "quota"),
    ("eligible_dev", "qwen4b", 18000, "text", "quota"), ("eligible_dev", "qwen9b", 18000, "both", "quota"),
    ("eligible_dev", "qwen9b", 18000, "text", "online"), ("official_dev", "qwen9b", 18000, "text", "quota"),
    ("selection", "qwen9b", 18000, "text", "threshold"),
])
def test_unmeasured_selection_is_rejected_without_interpolation(recorded, choice):
    with pytest.raises(ValueError, match="No accepted result for this selection"):
        view.show(recorded, *choice)


def test_learning_curve_plots_only_the_measured_points(recorded):
    html = view.render_curve(recorded, "eligible_dev", "qwen9b", 18000, "text", "quota")
    chart = html[html.index("<svg"):html.index("</svg>")]
    for value in ("71.96", "71.62", "71.91", "71.04", "70.41", "70.98"):
        assert f">{value}</text>" in chart
    assert chart.count('<rect x=') == 1 + 3  # one legend swatch and three text-router points
    assert "<polyline" not in chart and "<path" not in chart
    assert "no value between them is implied" in html
    assert "hands off 173 of 1,737 inputs (9.96%)" in _plain(html)
    threshold = view.render_curve(recorded, "eligible_dev", "startlux9b", 18000, "front", "threshold")
    assert "Handoff rate of each frozen threshold" in threshold and ">25.22%</text>" in threshold


def test_overview_states_the_primary_result_and_its_limits(recorded):
    text = _plain(view.render_overview(recorded))
    assert "+0.921 pp" in text and "95% CI −0.114 to +1.882 pp" in text
    assert "1,249 of 1,737 correctly (71.91%)" in text and "14 fewer than direct StartLux-4B (1,263, 72.71%)" in text
    assert "does not establish a reliable gain" in text and "no equivalence test was run" in text
    assert "−0.611 pp, 95% CI −1.212 to +0.220 pp" in text
    # Frozen front features (learnability/modeling.py RECIPE): 3 probabilities, predicted-label one-hot, log1p_state_chars.
    assert ("The front router sees StartLux-4B's three class probabilities, its predicted label and the log of the input's "
            "character length." in text and "only the front model" not in text)
    limits = _plain(view.render_limits(recorded))
    for phrase in ("1,737 of the 3,200 official ANLI dev inputs", "conditional on the fitted models",
                   "omitted the 176 frozen embedding matrices", "replays no training", "are descriptive"):
        assert phrase in limits


def test_overview_tab_pointer_reports_the_primary_estimate_and_its_scope(recorded):
    # results.json, eligible_dev qwen9b/n18000: text 1,249 and direct StartLux-4B 1,263 of 1,737; +0.921 pp [−0.114, +1.882].
    text = _plain(view.render_study4_overview(recorded))
    assert "On 1,737 eligible ANLI dev inputs" in text and "fitted on 18,000 labels" in text
    assert "+0.921 pp" in text and "95% CI −0.114 to +1.882 pp" in text and "Qwen3.5-9B fallback" in text
    assert "71.91% correctly" in text and "StartLux-4B 72.71%" in text
    assert "does not establish a gain" in text
    # The scope sentence follows the interval rather than a fixed string.
    excluding = {**recorded, "primary": {**recorded["primary"], "ci95_pp": [0.2, 1.9]}}
    shifted = _plain(view.render_study4_overview(excluding))
    assert "excludes zero" in shifted and "does not establish a gain" not in shifted


def test_matrix_renders_paper_table_values(recorded):
    html = view.render_matrix(recorded)
    rows = {}
    for row in re.findall(r"<tr>(.*?)</tr>", html):
        cells = [_plain(c).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", row)]
        if len(cells) == 5:
            rows[cells[0]] = [c.replace(" ", "") for c in cells[1:]]
    assert rows == TABLE2
    assert "official 3,200-input test" in html and "eligible dev (1,737)" in html


def test_matrix_column_selector_uses_accepted_columns_only(recorded):
    anli = _plain(view.render_matrix_column(recorded, "anli"))
    assert anli.index("StartLux-9B") < anli.index("StartLux-4B") < anli.index("TF-IDF + LR (400)")
    assert "2,454 / 3,200 76.69%" in anli and "StartLux-9B size control, retrospective" in anli
    assert "3,671 / 4,000 91.78%" in _plain(view.render_matrix_column(recorded, "squad2"))
    for bad in ("anli_dev", "eligible_dev", None, 3):
        with pytest.raises(ValueError, match="No accepted accuracy column"):
            view.render_matrix_column(recorded, bad)


def test_trace_points_to_the_accepted_result_path(recorded):
    trace = view.show(recorded, "train_holdout", "startlux9b", 6000, "text", "threshold")[4]
    assert trace["accepted_result"].endswith('train_holdout.cells["startlux9b/n6000/text"].deployment_threshold_result')
    assert trace["frozen_choices"]["selected_l2"] == 1.0 and trace["model_calls"] == 0
    assert trace["frozen_choices"]["threshold"]["selection_deferred"] == 87


def test_threshold_trace_never_labels_the_quota_interval_as_threshold_inference(recorded):
    design = recorded["design"]
    for choice in itertools.product(design["populations"], design["fallbacks"], design["fitting_labels"],
                                    design["features"], ["threshold"]):
        trace = view.show(recorded, *choice)[4]
        nested = trace["text_minus_front"]
        assert (trace["handoff_rule"], nested["handoff_rule"]) == ("threshold", "quota"), choice
        assert not {"interval_pp", "difference_correct", "role"} & set(nested), choice
        assert nested["scope"].startswith("Defined only at the offline exact quota"), choice
    primary_pair = json.dumps(view.show(recorded, "eligible_dev", "qwen9b", 18000, "text", "threshold")[4])
    assert "0.11396" not in primary_pair and "1.88181" not in primary_pair
    quota = view.show(recorded, "eligible_dev", "qwen9b", 18000, "text", "quota")[4]["text_minus_front"]
    assert (quota["handoff_rule"], quota["role"], quota["difference_correct"]) == ("quota", "primary", 16)
    assert quota["interval_pp"] == pytest.approx([-0.11396499238964992, 1.881819621363276], abs=1e-12)


# App and CLI integration -------------------------------------------------------------------------

def _hero(built, gr) -> str:
    return next(b.value for b in built.blocks.values() if isinstance(b, gr.HTML) and "ds-hero" in str(b.value))


def test_app_adds_learnability_tabs_and_keeps_the_old_header_without_them(recorded):
    gr = pytest.importorskip("gradio")
    from decision_study.lab import app
    old = (REPO / "reports/decision-lab-2026-11-04", REPO / "reports/decision-lab-2026-11-02",
           REPO / "reports/decision-lab-followups-2026-11-10")
    built = app.create_app(*old, PORTABLE)
    tabs = [b.label for b in built.blocks.values() if isinstance(b, gr.Tab)]
    assert tabs.index("Follow-ups") < tabs.index("ANLI learnability") < tabs.index("Direct accuracy") < tabs.index("V1 replay")
    fns = {fn.api_name: fn for fn in built.fns.values() if fn.api_name}
    assert {"learnability_view", "learnability_primary", "direct_accuracy_column"} <= set(fns)
    outputs = fns["learnability_view"].fn("eligible_dev", "startlux9b", 18000, "front", "threshold")
    assert "438" in outputs[0] and outputs[4]["handoff_rule"] == "threshold"
    assert fns["learnability_primary"].fn() == view.DEFAULT
    assert "learnability evidence" in _hero(built, gr)
    plain = app.create_app(*old)
    assert "ANLI learnability" not in [b.label for b in plain.blocks.values() if isinstance(b, gr.Tab)]
    hero = _hero(plain, gr)
    assert "across three completed experiments and their follow-ups.</p>" in hero
    assert "Recorded V1–V3 and follow-up evidence. CPU only. No model calls." in hero


def test_cli_check_verifies_learnability_with_zero_model_calls(capsys):
    from decision_study.lab import cli
    assert cli.main(["check"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "verified" and report["model_calls"] == 0
    learn = report["learnability"]
    assert learn["populations"] == {"eligible_dev": 1737, "train_holdout": 1800}
    assert (learn["configurations"], learn["result_cells"], learn["accepted_sources_rechecked"]) == (12, 48, 5)
    assert learn["direct_matrix_cells"] == {"llm": 20, "cpu": 16}
    assert learn["primary"]["ci95_pp"] == pytest.approx([-0.11396499238964992, 1.881819621363276])


def test_cli_check_fails_when_a_tracked_source_changed(tmp_path, capsys):
    from decision_study.lab import cli
    repo = _repo_copy(tmp_path)
    source = repo / "reports/cpu-matrix-2026-11-11/matrix.csv"
    source.write_bytes(source.read_bytes().replace(b"1058", b"1059", 1))
    with pytest.raises(SystemExit) as stopped:
        cli.main(["check", "--repo-root", str(repo)])
    assert stopped.value.code == 2
    assert "Accepted source changed: reports/cpu-matrix-2026-11-11/matrix.csv" in capsys.readouterr().err
