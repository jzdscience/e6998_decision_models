"""CLI lifecycle tests for cpu-matrix-v1 on artificial fixtures; only the encoder/model boundary is faked.

The module fixture runs the real ``prepare``, ``preflight``, ``encode`` and ``fit`` commands once while watching
every ZIP member read and every open of the prepared directories' sealed holdout gold. Tests then work on copies.
"""
import contextlib
import io
import json
from pathlib import Path
import re
import shutil
import zipfile

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("scipy")
pytest.importorskip("sklearn", reason="Use the isolated cheap-baseline environment")

from decision_study.common import fingerprint  # noqa: E402
from decision_study.cpu_matrix import cli, data, features, model, protocol as P, study  # noqa: E402
from test_cpu_matrix_support import (build_world, input_args, install_fakes, repin_outer,  # noqa: E402
                                     rewrite_bundle_member, split_state, squad_row)


def invoke(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main([str(a) for a in args])
    return code, (json.loads(out.getvalue()) if code == 0 else None), err.getvalue()


@pytest.fixture(scope="module")
def frozen(tmp_path_factory):
    mp = pytest.MonkeyPatch()
    root = tmp_path_factory.mktemp("cpu-matrix")
    world = build_world(root)
    world.sessions = []
    world.tokenizer = install_fakes(mp, world.sessions)
    world.sealed_reads, world.forbidden_opens = [], []
    original_read, original_open = zipfile.ZipFile.read, Path.open
    forbidden = {(world.v2 / "sealed/holdout_gold.json").resolve(), (world.v3 / "sealed/holdout_gold.json").resolve()}

    def watched_read(self, name, pwd=None):
        if str(name).startswith("sealed/"):
            world.sealed_reads.append(name)
        return original_read(self, name, pwd)

    def watched_open(self, *args, **kwargs):
        if self.resolve() in forbidden:
            world.forbidden_opens.append(str(self))
        return original_open(self, *args, **kwargs)

    mp.setattr(zipfile.ZipFile, "read", watched_read)
    mp.setattr(Path, "open", watched_open)
    world.out, world.results = root / "frozen", {}
    for stage in ("prepare", "preflight", "encode", "fit"):
        code, result, error = invoke(stage, "--output-dir", world.out, *(input_args(world) if stage == "prepare" else []))
        assert code == 0, error
        world.results[stage] = result
    mp.setattr(zipfile.ZipFile, "read", original_read)
    mp.setattr(Path, "open", original_open)
    yield world
    mp.undo()


def copy_run(world, tmp_path, name="run"):
    target = tmp_path / name
    shutil.copytree(world.out, target, symlinks=True)
    return target


def guard_gold(monkeypatch, run):
    reads, original = [], zipfile.ZipFile.read

    def guarded(self, name, pwd=None):
        if str(name).startswith("sealed/"):
            assert (run / "freeze.json").is_file() and (run / "evaluation-access.json").is_file(), \
                f"sealed member {name} read before freeze/access"
            reads.append(name)
        return original(self, name, pwd)

    monkeypatch.setattr(zipfile.ZipFile, "read", guarded)
    return reads


def snapshot(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in sorted(root.rglob("*"))
            if p.is_file() and p.name != ".cpu-matrix.lock"}


def deterministic_files(root):
    return {name: value for name, value in snapshot(root).items()
            if name.split("/")[0] in ("prepared", "preflight", "features", "fit")
            and Path(name).name not in ("run.json", "timing.json")}


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def task_of(dataset):
    return "anli" if dataset == "anli" else "squad"


# ---------------------------------------------------------------- the normal path

def test_cli_freezes_before_any_gold_then_scores_audits_and_bundles(frozen, tmp_path, monkeypatch):
    assert frozen.sealed_reads == [] and frozen.forbidden_opens == []
    assert frozen.results["fit"]["status"] == "FROZEN" and frozen.results["fit"]["predictions"] == 616
    run = copy_run(frozen, tmp_path)
    reads = guard_gold(monkeypatch, run)
    for stage in ("evaluate", "audit", "bundle"):
        code, _, error = invoke(stage, "--output-dir", run)
        assert code == 0, error
    gold_members = ["sealed/squad1-gold.json", "sealed/squad2-gold.json", "sealed/anli-gold.json"]
    assert reads == gold_members * 2  # evaluate, then the audit's re-score
    protocol = json.loads(frozen.protocol_path.read_text())
    evaluation = json.loads((run / "evaluation/evaluation.json").read_text())
    correct = {}
    for cell, value in evaluation["cells"].items():
        recipe, dataset = cell.split("-")
        rows = read_jsonl(run / f"fit/{task_of(dataset)}-{recipe}/predictions-{dataset}.jsonl")
        gold = frozen.gold[dataset]
        correct[(recipe, dataset)] = sum(r["predicted_label"] == gold[r["sample_id"]] for r in rows)
        assert value["correct"] == correct[(recipe, dataset)] and value["n"] == len(rows) == len(frozen.formal[dataset])
        assert sum(map(sum, value["confusion_matrix"])) == value["n"]
        assert {k: v["support"] for k, v in value["per_label"].items()} == {
            label: list(gold.values()).count(label) for label in value["confusion_label_order"]}
        if dataset == "anli":
            assert sum(r["n"] for r in value["per_round"].values()) == value["n"]
    for cell, value in evaluation["reference_cells"].items():
        assert value["correct"] == protocol["references"][cell]["accepted_correct"]
        correct[tuple(cell.split("-"))] = value["correct"]
    assert evaluation["reference_cells"]["startlux4b-squad2"]["failures"] == 1
    comparisons = evaluation["comparisons_descriptive"]
    # Canonical JSON stores keys sorted; membership must equal the 36 predeclared IDs exactly.
    assert set(comparisons) == {c["id"] for c in protocol["evaluation"]["comparisons"]} and len(comparisons) == 36
    assert set(evaluation["cells"]) == set(P.CELLS)
    for item in comparisons.values():
        n = len(frozen.formal[item["dataset"]])
        expected = (correct[(item["candidate"], item["dataset"])] - correct[(item["reference"], item["dataset"])]) / n
        assert item["estimate"] == pytest.approx(expected, abs=1e-12)
        assert item["cluster_count"] == protocol["evaluation_sets"][item["dataset"]]["groups"]
        assert (item["replicates"], item["seed"]) == (2000, 6998) and item["lower"] <= item["estimate"] <= item["upper"]
    assert json.loads((run / "audit/audit.json").read_text())["status"] == "PASS"
    with zipfile.ZipFile(run / "exports/cpu_matrix_bundle.zip") as archive:
        manifest = json.loads(archive.read("bundle_manifest.json"))
        names = set(archive.namelist())
        assert names == set(manifest["files"]) | {"bundle_manifest.json"}
        assert {"freeze.json", "evaluation-access.json", "evaluation/evaluation.json", "audit/audit.json"} <= names
        assert not any(n.startswith("sealed/") or "-gold" in n for n in names)
        for name, entry in manifest["files"].items():
            assert P.sha256_bytes(archive.read(name)) == entry["sha256"]
    before = snapshot(run)
    reruns = [("prepare", *input_args(frozen)), ("preflight",), ("encode",), ("fit",), ("evaluate",), ("audit",),
              ("bundle",)]
    for stage, *extra in reruns:
        code, result, error = invoke(stage, "--output-dir", run, *extra)
        assert code == 0 and result["status"] == "VERIFIED_EXISTING", error
    assert snapshot(run) == before


def test_frozen_fits_share_rows_models_and_features_as_declared(frozen):
    out = frozen.out
    summaries = {fit: json.loads((out / "fit" / fit / "model.json").read_text()) for fit in P.FITS}
    pools = {"squad": frozen.squad_pool, "anli": frozen.anli_pool}
    def rowtok(sid):
        return "rowtok" + str(int(re.search(r"(\d+)$", sid).group(1)))
    for task in ("squad", "anli"):
        for budget in (400, 1600):
            tfidf, minilm = summaries[f"{task}-tfidf{budget}"], summaries[f"{task}-minilm{budget}"]
            assert tfidf["training"] == minilm["training"] and tfidf["training"]["count"] == budget
            assert tfidf["training"]["ids_fingerprint"] == fingerprint(frozen.selection[task][budget])
            assert tfidf["features"]["fit_documents"] == 2 * budget
        assert summaries[f"squad-tfidf{400}"]["training"]["label_counts"] == {"answerable": 200, "unanswerable": 200}
        assert summaries[f"{task}-minilm400"]["features"] == summaries[f"{task}-minilm1600"]["features"]
        vocab = {b: set(json.loads((out / f"fit/{task}-tfidf{b}/vocabulary.json").read_text())) for b in (400, 1600)}
        small, large = set(frozen.selection[task][400]), set(frozen.selection[task][1600])
        everything = {r["sample_id"] for r in pools[task]}
        assert {rowtok(s) for s in small} <= vocab[400] and not {rowtok(s) for s in large - small} & vocab[400]
        assert {rowtok(s) for s in large} <= vocab[1600] and not {rowtok(s) for s in everything - large} & vocab[1600]
        for words in vocab.values():
            assert not {"evalonlymarker", "instructiononlymarker", "criterionmarker", "answerable", "unanswerable",
                        "entailment", "neutral", "contradiction"} & words
    assert summaries["anli-tfidf400"]["classes"] == ["contradiction", "entailment", "neutral"]
    assert summaries["anli-tfidf400"]["label_order"] == ["entailment", "neutral", "contradiction"]
    assert summaries["squad-minilm400"]["coef_shape"][0] == 1 and summaries["anli-minilm400"]["coef_shape"][0] == 3
    for recipe in P.RECIPES:
        assert list(summaries[f"squad-{recipe}"]["predictions"]) == ["squad1", "squad2"]  # one classifier, both sets
        assert list(summaries[f"anli-{recipe}"]["predictions"]) == ["anli"]
    assert frozen.tokenizer.seen and not any("instructiononlymarker" in t or "criterionmarker" in t
                                             for t in frozen.tokenizer.seen)
    assert all(rows <= 32 and width <= 256 for s in frozen.sessions for rows, width in s.shapes)
    features_manifest = json.loads((out / "features/manifest.json").read_text())
    assert features_manifest["shape"] == [frozen.results["preflight"]["global"]["unique_fields"], 384]
    assert frozen.results["preflight"]["global"]["multi_chunk_fields"] > 0
    freeze = json.loads((out / "freeze.json").read_text())
    stage_files = {name for name in snapshot(out) if name.split("/")[0] in ("prepared", "preflight", "features", "fit")}
    assert set(freeze["artifacts"]) == stage_files and freeze["total_predictions"] == 616
    assert not (out / "evaluation-access.json").exists()


# ---------------------------------------------------------------- tamper, drift and order guards

def _flip_last_byte(path):
    raw = bytearray(path.read_bytes())
    raw[-1] ^= 1
    path.write_bytes(bytes(raw))


def _replace(path, old, new):
    text = path.read_text()
    assert old in text
    path.write_text(text.replace(old, new, 1))


TAMPER = {
    "appended_prediction_line": lambda run: (run / "fit/squad-tfidf400/predictions-squad2.jsonl").open("ab").write(b"\n"),
    "coefficients": lambda run: _flip_last_byte(run / "fit/anli-minilm1600/coef.npy"),
    "feature_matrix": lambda run: _flip_last_byte(run / "features/minilm-fields.npy"),
    "prepared_training_text": lambda run: _replace(run / "prepared/training-squad.jsonl", "rowtok", "rowtak"),
    "preflight_manifest": lambda run: _replace(run / "preflight/manifest.json", '"gold_read": false', '"gold_read": true'),
    "fit_manifest": lambda run: _replace(run / "fit/manifest.json", "each SQuAD recipe", "each SQuAD model"),
    "extra_file_in_fit": lambda run: (run / "fit/squad-tfidf400/extra.txt").write_text("unreviewed"),
    "missing_freeze": lambda run: (run / "freeze.json").unlink(),
    "edited_freeze": lambda run: _replace(run / "freeze.json", '"total_predictions": 616', '"total_predictions": 617'),
    "stale_copied_predictions": lambda run: shutil.copyfile(run / "fit/anli-tfidf400/predictions-anli.jsonl",
                                                            run / "fit/anli-tfidf1600/predictions-anli.jsonl"),
}


@pytest.mark.parametrize("name", sorted(TAMPER))
def test_tampered_or_extra_evidence_blocks_evaluation_before_any_gold(frozen, tmp_path, monkeypatch, name):
    run = copy_run(frozen, tmp_path)
    TAMPER[name](run)
    reads = guard_gold(monkeypatch, run)
    code, _, error = invoke("evaluate", "--output-dir", run)
    assert code == 2 and error.startswith("BLOCKED")
    assert reads == [] and not (run / "evaluation-access.json").exists() and not (run / "evaluation").exists()


@pytest.mark.parametrize("kind,message", [("source", "source files changed"), ("environment", "identity changed"),
                                          ("protocol", "Protocol file changed")])
def test_identity_drift_blocks_evaluation(frozen, tmp_path, monkeypatch, kind, message):
    run = copy_run(frozen, tmp_path)
    reads = guard_gold(monkeypatch, run)
    original_protocol = frozen.protocol_path.read_bytes()
    if kind == "source":
        files = {**P.source_files(), "decision_study/cpu_matrix/model.py": "0" * 64}
        monkeypatch.setattr(study, "source_files", lambda: files)
    elif kind == "environment":
        current = study.check_environment
        monkeypatch.setattr(study, "check_environment", lambda protocol: {**current(protocol), "python": "0.0.0"})
    else:
        frozen.protocol_path.write_bytes(original_protocol + b"\n")
    try:
        code, _, error = invoke("evaluate", "--output-dir", run)
    finally:
        frozen.protocol_path.write_bytes(original_protocol)
    assert code == 2 and message in error
    assert reads == [] and not (run / "evaluation-access.json").exists()


def test_failed_scoring_after_access_is_preserved_and_blocks_reevaluation(frozen, tmp_path, monkeypatch):
    run = copy_run(frozen, tmp_path)

    def broken(*args, **kwargs):
        raise P.MatrixError("injected scoring failure")

    monkeypatch.setattr(study, "score", broken)
    code, _, error = invoke("evaluate", "--output-dir", run)
    assert code == 2 and "injected scoring failure" in error
    assert (run / "evaluation-access.json").is_file() and not (run / "evaluation").exists()
    failed = list(run.glob("evaluation.failed-*"))
    assert len(failed) == 1 and "injected" in json.loads((failed[0] / "_FAILED.json").read_text())["error"]
    monkeypatch.undo()
    code, _, error = invoke("evaluate", "--output-dir", run)
    assert code == 2 and "without a completed evaluation" in error


def test_failed_fit_is_preserved_rerun_is_bitwise_identical_and_run_stops_at_the_freeze(frozen, tmp_path, monkeypatch):
    out = tmp_path / "second"
    code, result, error = invoke("run", "--output-dir", out, *input_args(frozen), "--stop-after", "encode")
    assert code == 0 and set(result) == {"prepare", "preflight", "encode"}, error
    reads = guard_gold(monkeypatch, out)
    code, _, error = invoke("evaluate", "--output-dir", out)
    assert code == 2 and "No freeze.json" in error and reads == []
    original, calls = model.fit_logistic, []

    def failing(*args, **kwargs):
        calls.append(1)
        if len(calls) == 8:  # anli-minilm1600, the last fit
            raise P.MatrixError("injected convergence failure")
        return original(*args, **kwargs)

    monkeypatch.setattr(model, "fit_logistic", failing)
    code, _, error = invoke("fit", "--output-dir", out)
    assert code == 2 and "injected convergence failure" in error
    failed = list(out.glob("fit.failed-*"))
    assert len(failed) == 1 and (failed[0] / "squad-tfidf400/model.json").is_file()
    assert not (out / "fit").exists() and not (out / "freeze.json").exists()
    monkeypatch.setattr(model, "fit_logistic", original)
    code, result, error = invoke("run", "--output-dir", out, *input_args(frozen), "--stop-after", "fit")
    assert code == 0, error
    assert result["prepare"]["status"] == "VERIFIED_EXISTING" and result["fit"]["status"] == "FROZEN"
    assert not (out / "evaluation-access.json").exists() and reads == []
    assert deterministic_files(out) == deterministic_files(frozen.out)


def test_training_membership_is_checked_behind_the_file_hash(frozen, tmp_path):
    run = copy_run(frozen, tmp_path)
    path = run / "prepared/training-squad.jsonl"
    rows = read_jsonl(path)
    inside = next(r for r in rows if 400 in r["budgets"] and r["label"] == "answerable")
    outside = next(r for r in rows if 400 not in r["budgets"] and r["label"] == "answerable")
    inside["budgets"], outside["budgets"] = [1600], [400, 1600]
    path.write_bytes(P.jsonl_bytes(rows))
    manifest = json.loads((run / "prepared/manifest.json").read_text())
    manifest.pop("manifest_hash")
    manifest["files"]["training-squad.jsonl"] = P.sha256_file(path)
    (run / "prepared/manifest.json").write_bytes(P.json_bytes(P.seal(manifest, "manifest_hash")))
    with pytest.raises(P.MatrixError, match="membership differs"):
        data.load_prepared(run)


def test_a_second_command_on_a_locked_output_is_refused(frozen, tmp_path):
    run = copy_run(frozen, tmp_path)
    with P.output_lock(run, "holder"):
        code, _, error = invoke("evaluate", "--output-dir", run)
    assert code == 2 and "locked" in error and not (run / "evaluation-access.json").exists()


def test_prepare_refuses_outputs_inside_inputs_or_the_checkout(frozen):
    for bad in (frozen.v2 / "cpu-matrix-out", P.PROJECT / "results" / "cpu-matrix-out-test"):
        code, _, error = invoke("prepare", "--output-dir", bad, *input_args(frozen))
        assert code == 2 and "overlaps" in error and not bad.exists()


def test_encoder_identity_drift_blocks_preflight(frozen, tmp_path, monkeypatch):
    out = tmp_path / "third"
    code, _, error = invoke("prepare", "--output-dir", out, *input_args(frozen))
    assert code == 0, error
    monkeypatch.setattr(features, "verify_model", lambda model_dir, protocol: {"repository": "another/encoder"})
    code, _, error = invoke("preflight", "--output-dir", out)
    assert code == 2 and "Encoder identity changed" in error and not (out / "preflight").exists()


def test_token_inventory_must_match_its_protocol_expectation(tmp_path, monkeypatch):
    install_fakes(monkeypatch)
    world = build_world(tmp_path / "world")
    protocol = json.loads(world.protocol_path.read_text())
    protocol["preflight_expectations"]["chunk_count"] += 1
    world.protocol_path.write_text(json.dumps(protocol))
    out = tmp_path / "out"
    assert invoke("prepare", "--output-dir", out, *input_args(world))[0] == 0
    code, _, error = invoke("preflight", "--output-dir", out)
    assert code == 2 and "Token/chunk inventory differs" in error
    assert not (out / "preflight").exists() and len(list(out.glob("preflight.failed-*"))) == 1


# ---------------------------------------------------------------- preparation leakage and silent input changes

def _rename_s1_article(world):
    for row in world.s1:
        if row["group_id"] == "squad:article:DevArticle0":
            row["group_id"] = "squad:article:PoolArticle0"


def _copy_pool_context(world):
    passage = split_state(world.squad_pool[0])[0]
    question = split_state(world.s1[0])[1]
    sid = world.s1[0]["sample_id"].split(":", 1)[1]
    world.s1[0] = squad_row(sid, "test", "dev", "DevArticle0", "  " + passage.upper().replace(" ", "   ") + " ", question)


def _copy_pool_input(world):
    passage, question = split_state(world.squad_pool[1])
    world.s2[0] = squad_row("hold-copy", "holdout", "train", "HoldArticle0", passage, question)


def _reuse_pool_id(world):
    world.s2[0] = {**world.s2[0], "sample_id": world.squad_pool[0]["sample_id"]}


def _duplicate_pool_input(world):
    passage, question = split_state(world.squad_pool[0])
    row = world.squad_pool[1]
    world.squad_pool[1] = squad_row(row["sample_id"].split(":", 1)[1], row["split"], "train",
                                    row["group_id"].split(":", 2)[2], passage, question.upper())


def _cross_check_drift(world):
    first = world.s2[0]
    passage, question = split_state(first)
    changed = squad_row(first["sample_id"].split(":", 1)[1], "holdout", "train", first["group_id"].split(":", 2)[2],
                        passage, question + " changed")
    world.bundle_formal = {**world.formal, "squad2": [changed, *world.s2[1:]]}


def _extra_evaluation_row(world):
    rows = list(world.s1)
    passage = split_state(rows[0])[0]
    rows.append(squad_row("dev-extra", "test", "dev", "DevArticle0", passage, "An extra unpinned question?"))
    rewrite_bundle_member(world, "data/formal/squad1.jsonl",
                          "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows).encode())


def _drop_validation_role(world):
    rows = [r for r in world.squad_pool + world.s2 + world.clinc if not (r["task"] == "squad" and r["split"] == "validation")]
    (world.v2 / "data/examples.jsonl").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))


def _relabel_validation_role(world):
    rows = [dict(r, split="calibration") if r["task"] == "squad" and r["split"] == "validation" else r
            for r in world.squad_pool + world.s2 + world.clinc]
    (world.v2 / "data/examples.jsonl").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))


LEAKS = {
    "article_overlap": (_rename_s1_article, None, "overlap"),
    "relabelled_former_validation_role": (None, _relabel_validation_role, "role/label counts differ"),
    "normalized_context_overlap": (_copy_pool_context, None, "overlap"),
    "input_overlap": (_copy_pool_input, None, "overlap"),
    "sample_id_overlap": (_reuse_pool_id, None, "overlap"),
    "duplicate_pool_input": (_duplicate_pool_input, None, "duplicate normalized input"),
    "formal_differs_from_prepared_source": (_cross_check_drift, None, "differ from the pinned prepared"),
    "extra_evaluation_row": (None, _extra_evaluation_row, "count or unique IDs differ"),
    "dropped_validation_role": (None, _drop_validation_role, "pool has 1000 rows"),
}


@pytest.mark.parametrize("name", sorted(LEAKS))
def test_prepare_refuses_leakage_and_silent_input_changes(tmp_path, monkeypatch, name):
    before, after, message = LEAKS[name]
    install_fakes(monkeypatch)
    world = build_world(tmp_path / "world", mutate=before)
    if after:
        after(world)
        repin_outer(world)  # only the outer file/ZIP pins move; the inner invariant must still catch it
    out = tmp_path / "out"
    code, _, error = invoke("prepare", "--output-dir", out, *input_args(world))
    assert code == 2 and message in error, error
    assert not (out / "prepared").exists() and {p.name for p in out.iterdir()} <= {".cpu-matrix.lock"}


def test_interrupted_export_leaves_no_final_zip_and_hidden_staging_evidence_is_exported(frozen, tmp_path, monkeypatch):
    run = copy_run(frozen, tmp_path)
    for stage in ("evaluate", "audit"):
        assert invoke(stage, "--output-dir", run)[0] == 0
    interrupted = run / ".fit.staging-19700101T000000000000Z-1"  # what a SIGKILL during a stage leaves behind
    interrupted.mkdir()
    (interrupted / "partial.txt").write_text("interrupted fixture evidence")
    status = invoke("status", "--output-dir", run)[1]
    assert status["interrupted_stages"] == [interrupted.name] and status["failed_stages"] == []
    original, written = zipfile.ZipFile.writestr, []

    def failing(self, info, payload, *args, **kwargs):
        written.append(info)
        if len(written) == 3:
            raise OSError("injected disk failure during export")
        return original(self, info, payload, *args, **kwargs)

    monkeypatch.setattr(zipfile.ZipFile, "writestr", failing)
    code, _, error = invoke("bundle", "--output-dir", run)
    assert code == 2 and "injected disk failure" in error
    assert not (run / "exports/cpu_matrix_bundle.zip").exists()
    assert len(list((run / "exports").glob(".cpu_matrix_bundle.zip.partial-*"))) == 1
    monkeypatch.setattr(zipfile.ZipFile, "writestr", original)
    code, result, error = invoke("bundle", "--output-dir", run)
    assert code == 0 and result["status"] == "COMPLETE", error
    with zipfile.ZipFile(run / "exports/cpu_matrix_bundle.zip") as archive:
        names = set(archive.namelist())
    assert f"{interrupted.name}/partial.txt" in names and ".cpu-matrix.lock" not in names
    assert any(n.startswith("code/decision_study/cpu_matrix/") for n in names)


# ---------------------------------------------------------------- layer-specific guards behind redundant controls

def _reseal_fit_chain(run, fit):
    directory = run / "fit" / fit
    summary = json.loads((directory / "model.json").read_text())
    summary["files"] = {name: P.sha256_file(directory / name) for name in summary["files"]}
    (directory / "model.json").write_bytes(P.json_bytes(summary))
    manifest = json.loads((run / "fit/manifest.json").read_text())
    manifest.pop("manifest_hash")
    manifest["fits"][fit]["model_sha256"] = P.sha256_file(directory / "model.json")
    (run / "fit/manifest.json").write_bytes(P.json_bytes(P.seal(manifest, "manifest_hash")))


def test_saved_model_replay_catches_a_reforged_prediction_chain(frozen, tmp_path):
    run = copy_run(frozen, tmp_path)
    path = run / "fit/anli-tfidf400/predictions-anli.jsonl"
    rows = read_jsonl(path)
    values = rows[0]["probabilities"]
    high, low = values.index(max(values)), values.index(min(values))
    values[high], values[low] = values[high] - 1e-7, values[low] + 1e-7  # argmax and normalization still valid
    path.write_bytes(P.jsonl_bytes(rows))
    _reseal_fit_chain(run, "anli-tfidf400")
    ctx = study.context(run)
    minilm = study._load_minilm(ctx)
    study._verify_fit_dir(ctx, minilm, replay=False)  # every hash and row rule accepts the forged chain
    with pytest.raises(P.MatrixError, match="replayed probabilities differ"):
        study._verify_fit_dir(ctx, minilm, replay=True)


def test_fit_hash_layer_refuses_a_changed_coefficient_without_the_freeze(frozen, tmp_path):
    run = copy_run(frozen, tmp_path)
    (run / "freeze.json").unlink()  # only the per-fit hash layer can catch the change now
    _flip_last_byte(run / "fit/squad-minilm400/coef.npy")
    ctx = study.context(run)
    with pytest.raises(P.MatrixError, match="changed artifact coef.npy"):
        study._verify_fit_dir(ctx, study._load_minilm(ctx), replay=False)


def test_a_different_matrix_zip_is_refused_before_any_gold_read(frozen, tmp_path, monkeypatch):
    run = copy_run(frozen, tmp_path)
    reads = guard_gold(monkeypatch, run)
    original = frozen.bundle.read_bytes()
    frozen.bundle.write_bytes(original + b"\0")
    try:
        code, _, error = invoke("evaluate", "--output-dir", run)
    finally:
        frozen.bundle.write_bytes(original)
    assert code == 2 and "Matrix bundle differs" in error
    assert reads == [] and not (run / "evaluation-access.json").exists()


def test_reference_scores_must_equal_their_accepted_counts(tmp_path, monkeypatch):
    install_fakes(monkeypatch)
    world = build_world(tmp_path / "world")
    protocol = json.loads(world.protocol_path.read_text())
    protocol["references"]["startlux9b-anli"]["accepted_correct"] += 1  # e.g. a misaligned gold or reference
    world.protocol_path.write_text(json.dumps(protocol))
    out = tmp_path / "out"
    code, _, error = invoke("run", "--output-dir", out, *input_args(world), "--stop-after", "evaluate")
    assert code == 2 and "re-scores" in error
    assert (out / "freeze.json").is_file() and (out / "evaluation-access.json").is_file()
    assert not (out / "evaluation").exists() and len(list(out.glob("evaluation.failed-*"))) == 1


@pytest.mark.parametrize("pin", ["gold", "reference"])
def test_gold_and_reference_pins_are_checked_when_read(frozen, pin):
    run_protocol = json.loads(frozen.protocol_path.read_text())
    prepared = data.load_prepared(frozen.out)
    if pin == "gold":
        run_protocol["gold"]["anli"]["subset_fingerprint"] = "0" * 64
    else:
        run_protocol["references"]["startlux4b-squad1"]["compact_predictions_hash"] = "0" * 64
    with data.open_bundle(frozen.bundle, run_protocol["sources"]["matrix_bundle"]) as archive:
        with pytest.raises(P.MatrixError, match="pinned fingerprint" if pin == "gold" else "differ from pin"):
            (study.read_gold if pin == "gold" else study.load_references)(archive, run_protocol, prepared)
