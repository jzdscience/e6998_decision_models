"""Lifecycle for cpu-matrix-v1: prepare, preflight, encode, fit + freeze, evaluate, audit, bundle.

Gold boundary for THIS run: no stage before ``evaluate`` opens a ``sealed/`` member. ``evaluate`` re-verifies the
freeze (every artifact hash and identity), writes ``evaluation-access.json`` and only then reads the pinned gold
subsets from the accepted matrix ZIP. The test sets themselves were evaluated in earlier studies, so isolation is
claimed for this run only.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime
import json
import os
from pathlib import Path
import time
import zipfile

import numpy as np

from ..common import fingerprint
from ..direct_matrix import stats
from . import data, features, model
from .protocol import (BUDGETS, CELLS, DATASET_TASK, DATASETS, FITS, LABELS, PROJECT, PROTOCOL_ID, RECIPES, REFERENCE_CELLS,
                       REFERENCE_MODELS, TASK_DATASETS, TASKS, MatrixError, blas_info, check_environment, check_output_location,
                       check_seal, comparisons, git_state, json_bytes, jsonl_bytes, load_protocol, normal, output_lock,
                       read_json_file, read_jsonl_file, require, safe_path, seal, sha256_bytes, sha256_file,
                       source_files, split_recipe, stage_directory, tree_hashes, utc_now, write_json_once, write_once)

STAGE_ORDER = ("prepare", "preflight", "encode", "fit", "evaluate", "audit", "bundle")
FROZEN_STAGES = ("prepared", "preflight", "features", "fit")
SMOKE_TOLERANCE = 1e-5
REPLAY_TOLERANCE = 1e-12
REFIT_TOLERANCE = 1e-10
ENCODER_SPOT_TOLERANCE = 1e-5
SMOKE_TEXTS = (
    "The harbour ferry leaves at seven and returns before noon on weekdays.",
    "When does the harbour ferry return on weekdays?",
    " ".join(f"Inspection {i}: the river authority walked levee {i} after the spring floods, recorded minor erosion "
             f"near the northern bank and scheduled repairs before the summer rains." for i in range(1, 31)),
)


def _input_roots(inputs):
    """Input locations the output may neither sit inside nor contain (the ZIP itself, not its whole parent)."""
    return [inputs["v2_dir"], inputs["v3_dir"], inputs["model_dir"], inputs["matrix_bundle"]]


def _run_record(started, **extra):
    return {"created_at": utc_now(), "elapsed_seconds": time.perf_counter() - started,
            "git": git_state(list(source_files())), "blas": blas_info(), **extra}


def _sealed_manifest(root, label):
    return check_seal(read_json_file(root / "manifest.json", f"{label}/manifest.json"), "manifest_hash",
                      f"{label} manifest")


def _check_inventory(root, expected, label):
    present = {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file() or p.is_symlink()}
    require(present == set(expected), f"{label} file inventory differs: {sorted(present ^ set(expected))}")


def context(output):
    """Verified preparation plus current identities; refuses drift from what prepare recorded."""
    output = normal(output)
    prepared = data.load_prepared(output)
    manifest, protocol = prepared["manifest"], prepared["protocol"]
    require(source_files() == manifest["source_identity"]["files"],
            "Experiment source files changed after prepare; keep this run and start a new output directory")
    environment = check_environment(protocol)
    require(environment == manifest["environment"], "Python/platform/package identity changed after prepare")
    check_output_location(output, _input_roots(manifest["inputs"]))
    return {"output": output, "prepared": prepared, "protocol": protocol, "manifest": manifest,
            "inputs": manifest["inputs"]}


def _check_model(ctx):
    identity = features.verify_model(ctx["inputs"]["model_dir"], ctx["protocol"])
    require(identity == ctx["manifest"]["model_identity"], "Encoder identity changed after prepare")
    return identity


def field_inventory(prepared):
    """Unique field texts (SHA-256 order) and per-role field references: train400/1600 and every evaluation set."""
    roles = {f"{task}_train{budget}": data.training_rows(prepared, task, budget) for task in TASKS for budget in BUDGETS}
    roles.update({f"{dataset}_evaluation": prepared["evaluation"][dataset] for dataset in DATASETS})
    unique, refs = {}, {}
    for role, rows in roles.items():
        refs[role] = {"field_a": [], "field_b": []}
        for row in rows:
            for side in ("field_a", "field_b"):
                key = features.text_sha(row[side])
                require(unique.setdefault(key, row[side]) == row[side], "SHA-256 collision between field texts")
                refs[role][side].append(key)
    keys = sorted(unique)
    return keys, [unique[k] for k in keys], refs


# ---------------------------------------------------------------- prepare

def _prepare(output, *, v2_dir, v3_dir, matrix_bundle, model_dir, protocol_path=None):
    started = time.perf_counter()
    protocol, identity = load_protocol(protocol_path)
    protocol_bytes = Path(identity["path"]).read_bytes()
    require(sha256_bytes(protocol_bytes) == identity["sha256"], "Protocol file changed while being read")
    environment = check_environment(protocol)
    inputs = {"v2_dir": str(normal(v2_dir)), "v3_dir": str(normal(v3_dir)),
              "matrix_bundle": str(normal(matrix_bundle)), "model_dir": str(normal(model_dir))}
    output = check_output_location(output, _input_roots(inputs))
    if (output / "prepared").exists():
        manifest = context(output)["manifest"]
        require(manifest["inputs"] == inputs and manifest["protocol_identity"] == identity,
                "Existing preparation used different inputs or another protocol file")
        payloads, _ = data.build(protocol, inputs["v2_dir"], inputs["v3_dir"], inputs["matrix_bundle"])
        for name, payload in payloads.items():
            require(sha256_bytes(payload) == manifest["files"][name], f"Rebuilt {name} differs from the existing preparation")
        return {"status": "VERIFIED_EXISTING", "manifest_hash": manifest["manifest_hash"]}
    identities = {"source_identity": {"files": source_files()}, "environment": environment,
                  "model_identity": features.verify_model(inputs["model_dir"], protocol)}
    manifest = data.prepare(output, protocol, identity, protocol_bytes, inputs, identities,
                            lambda: _run_record(started))
    return {"status": "COMPLETE", "manifest_hash": manifest["manifest_hash"],
            "selection": {task: {b: v["ids_fingerprint"] for b, v in manifest["selection"][task].items()} for task in TASKS},
            "leakage_audit": manifest["leakage_audit"]}


# ---------------------------------------------------------------- preflight

def _token_stats(keys, refs, lengths, chunk_lengths):
    length, chunks = dict(zip(keys, lengths)), dict(zip(keys, chunk_lengths))
    roles = {}
    for role, sides in refs.items():
        roles[role] = {"rows": len(sides["field_a"]),
                       "field_a": features.summarize(sides["field_a"], length, chunks),
                       "field_b": features.summarize(sides["field_b"], length, chunks),
                       "unique_both_fields": features.summarize(sorted(set(sides["field_a"] + sides["field_b"])),
                                                                length, chunks)}
    by_task = {}
    for task in TASKS:
        occurrences = [k for role in (f"{task}_train{BUDGETS[-1]}", *(f"{d}_evaluation" for d in TASK_DATASETS[task]))
                       for side in ("field_a", "field_b") for k in refs[role][side]]
        by_task[task] = {"without_exact_text_dedup": features.summarize(occurrences, length, chunks),
                         "with_exact_text_dedup": features.summarize(sorted(set(occurrences)), length, chunks)}
    return {"roles": roles, "by_task": by_task, "global": features.summarize(keys, length, chunks)}


def encoder_smoke(ctx):
    """Label-free hand-authored smoke: one-chunk fields equal the legacy pooling; a multi-chunk field is covered."""
    texts = list(SMOKE_TEXTS)
    vectors, report = features.encode_texts(texts, ctx["inputs"]["model_dir"], ctx["protocol"])
    chunks = report["chunk_lengths"]
    single = [i for i, plan in enumerate(chunks) if len(plan) == 1]
    require(single and any(len(plan) > 1 for plan in chunks), "Smoke texts must cover one-chunk and multi-chunk fields")
    reference = np.asarray(features.legacy_encode([texts[i] for i in single], ctx["inputs"]["model_dir"],
                                                  ctx["protocol"]), dtype=np.float32)
    difference = float(np.max(np.abs(vectors[single] - reference)))
    require(difference <= SMOKE_TOLERANCE, f"One-chunk smoke differs from legacy pooling by {difference:.3e}")
    return ({"texts": len(texts), "chunk_lengths": chunks, "single_chunk_tolerance": SMOKE_TOLERANCE, "passed": True},
            {"single_chunk_max_abs_diff_vs_legacy": difference, "timing": report["timing"]})


def _verify_preflight(ctx):
    root = safe_path(ctx["output"], "preflight")
    manifest = _sealed_manifest(root, "preflight")
    _check_inventory(root, {"manifest.json", "run.json"}, "preflight")
    keys, _, _ = field_inventory(ctx["prepared"])
    require(manifest["protocol_fingerprint"] == ctx["prepared"]["protocol_identity"]["fingerprint"]
            and manifest["model_identity"] == ctx["manifest"]["model_identity"]
            and manifest["texts_fingerprint"] == fingerprint(keys)
            and manifest["prepared_manifest_hash"] == ctx["manifest"]["manifest_hash"], "Preflight identity differs")
    return manifest


def _preflight(output):
    started = time.perf_counter()
    ctx = context(output)
    if (ctx["output"] / "preflight").exists():
        return {"status": "VERIFIED_EXISTING", "manifest_hash": _verify_preflight(ctx)["manifest_hash"]}
    identity = _check_model(ctx)
    keys, texts, refs = field_inventory(ctx["prepared"])
    with stage_directory(ctx["output"], "preflight") as staging:
        tick = time.perf_counter()
        lengths, chunk_lengths = features.tokenize_inventory(texts, ctx["inputs"]["model_dir"], ctx["protocol"])
        tokenize_seconds = time.perf_counter() - tick
        token_stats = _token_stats(keys, refs, lengths, chunk_lengths)
        expected = ctx["protocol"]["preflight_expectations"]
        observed = {key: token_stats["global"][key] for key in expected}
        require(observed == expected, f"Token/chunk inventory differs from the protocol expectation: {observed}")
        smoke, smoke_detail = encoder_smoke(ctx)
        manifest = seal({"schema_version": 1, "protocol": PROTOCOL_ID,
                         "protocol_fingerprint": ctx["prepared"]["protocol_identity"]["fingerprint"],
                         "prepared_manifest_hash": ctx["manifest"]["manifest_hash"], "model_identity": identity,
                         "aggregation": ctx["protocol"]["minilm_aggregation"], "texts_fingerprint": fingerprint(keys),
                         "content_lengths_fingerprint": fingerprint(lengths),
                         "chunk_plan_fingerprint": fingerprint(chunk_lengths), "token_stats": token_stats,
                         "expectations_met": True, "smoke": smoke, "gold_read": False,
                         "scope": "Label-free tokenizer/chunk coverage over every unique field and a hand-authored "
                                  "encoder smoke; no classifier, no evaluation input encoding."}, "manifest_hash")
        write_json_once(staging / "manifest.json", manifest)
        write_json_once(staging / "run.json", _run_record(started, tokenize_seconds=tokenize_seconds, smoke=smoke_detail))
    return {"status": "COMPLETE", "manifest_hash": manifest["manifest_hash"], "global": token_stats["global"],
            "smoke_single_chunk_max_abs_diff": smoke_detail["single_chunk_max_abs_diff_vs_legacy"]}


# ---------------------------------------------------------------- encode

def _load_minilm(ctx):
    root = safe_path(ctx["output"], "features")
    manifest = _sealed_manifest(root, "features")
    _check_inventory(root, {"manifest.json", "run.json", "minilm-fields.npy", "texts.jsonl"}, "features")
    for name, sha in manifest["files"].items():
        require(sha256_file(safe_path(root, name)) == sha, f"Changed feature artifact: {name}")
    matrix = model.load_npy(root / "minilm-fields.npy")
    texts = read_jsonl_file(root / "texts.jsonl")
    keys = [row["text_sha256"] for row in texts]
    current, _, _ = field_inventory(ctx["prepared"])
    dimension = ctx["protocol"]["encoder"]["embedding_dimension"]
    require(keys == current and manifest["texts_fingerprint"] == fingerprint(keys), "Feature rows differ from the fields")
    require(matrix.shape == (len(keys), dimension) and matrix.dtype == np.float32 and np.isfinite(matrix).all()
            and np.allclose(np.linalg.norm(matrix, axis=1), 1.0, rtol=0, atol=2e-5),
            "Feature matrix shape, dtype, finiteness or normalization invalid")
    require(manifest["model_identity"] == ctx["manifest"]["model_identity"]
            and manifest["protocol_fingerprint"] == ctx["prepared"]["protocol_identity"]["fingerprint"],
            "Feature identity differs")
    return {"manifest": manifest, "matrix": matrix, "index": {k: i for i, k in enumerate(keys)}, "texts": texts}


def _encode(output):
    started = time.perf_counter()
    ctx = context(output)
    preflight = _verify_preflight(ctx)
    if (ctx["output"] / "features").exists():
        return {"status": "VERIFIED_EXISTING", "manifest_hash": _load_minilm(ctx)["manifest"]["manifest_hash"]}
    identity = _check_model(ctx)
    keys, texts, _ = field_inventory(ctx["prepared"])
    with stage_directory(ctx["output"], "features") as staging:
        vectors, report = features.encode_texts(texts, ctx["inputs"]["model_dir"], ctx["protocol"])
        require(fingerprint(report["content_lengths"]) == preflight["content_lengths_fingerprint"]
                and fingerprint(report["chunk_lengths"]) == preflight["chunk_plan_fingerprint"],
                "Encoding token plan differs from preflight")
        rows = [{"text_sha256": k, "content_tokens": n, "chunk_lengths": c}
                for k, n, c in zip(keys, report["content_lengths"], report["chunk_lengths"])]
        files = {"minilm-fields.npy": write_once(staging / "minilm-fields.npy", model.npy_bytes(vectors)),
                 "texts.jsonl": write_once(staging / "texts.jsonl", jsonl_bytes(rows))}
        manifest = seal({"schema_version": 1, "protocol": PROTOCOL_ID,
                         "protocol_fingerprint": ctx["prepared"]["protocol_identity"]["fingerprint"],
                         "preflight_manifest_hash": preflight["manifest_hash"], "model_identity": identity,
                         "encoder": ctx["protocol"]["encoder"], "aggregation": ctx["protocol"]["minilm_aggregation"],
                         "files": files, "shape": list(vectors.shape), "dtype": "float32",
                         "texts_fingerprint": fingerprint(keys), "chunk_count": report["chunk_count"],
                         "batches": report["batches"], "max_model_tokens": report["max_model_tokens"],
                         "discarded_content_tokens": 0,
                         "scope": "One frozen encoding of every unique field text, shared by all MiniLM recipes, "
                                  "budgets and tasks; its cost is reported once."}, "manifest_hash")
        write_json_once(staging / "manifest.json", manifest)
        write_json_once(staging / "run.json", _run_record(started, timing=report["timing"]))
    return {"status": "COMPLETE", "manifest_hash": manifest["manifest_hash"], "shape": list(vectors.shape),
            "chunk_count": report["chunk_count"], "timing": report["timing"]}


# ---------------------------------------------------------------- fit and freeze

def _fit_files(task, family):
    names = {"model.json", "coef.npy", "intercept.npy", "timing.json",
             *(f"predictions-{dataset}.jsonl" for dataset in TASK_DATASETS[task])}
    if family == "tfidf":
        names |= {"vocabulary.json", "idf.npy", "fields-index.json", "fields.data.npy", "fields.indices.npy",
                  "fields.indptr.npy"}
    return names


def _design(rows, lookup, source, pair):
    first = [lookup[features.text_sha(row["field_a"])] for row in rows]
    second = [lookup[features.text_sha(row["field_b"])] for row in rows]
    return pair(source[first], source[second])


def _fit_one(ctx, directory, task, recipe, minilm):
    protocol, prepared = ctx["protocol"], ctx["prepared"]
    family, budget = split_recipe(recipe)
    labels = list(LABELS[task])
    train = data.training_rows(prepared, task, budget)
    evaluation = {dataset: prepared["evaluation"][dataset] for dataset in TASK_DATASETS[task]}
    directory.mkdir()
    timing, files = {}, {}
    if family == "tfidf":
        tick = time.perf_counter()
        vectorizer, terms, idf, documents = features.fit_tfidf([r["field_a"] for r in train],
                                                               [r["field_b"] for r in train], protocol)
        timing["vectorizer_fit_seconds"] = time.perf_counter() - tick
        needed = {features.text_sha(row[side]): row[side] for rows in (train, *evaluation.values())
                  for row in rows for side in ("field_a", "field_b")}
        keys = sorted(needed)
        tick = time.perf_counter()
        source = features.tfidf_fields(vectorizer, [needed[k] for k in keys])
        timing["field_transform_seconds"] = time.perf_counter() - tick
        files["vocabulary.json"] = write_once(directory / "vocabulary.json", json_bytes(terms))
        files["idf.npy"] = write_once(directory / "idf.npy", model.npy_bytes(idf))
        files["fields-index.json"] = write_once(directory / "fields-index.json", json_bytes(keys))
        for part in ("data", "indices", "indptr"):
            files[f"fields.{part}.npy"] = write_once(directory / f"fields.{part}.npy",
                                                     model.npy_bytes(getattr(source, part)))
        lookup, pair = {k: i for i, k in enumerate(keys)}, features.pair_sparse
        feature_info = {"kind": "tfidf", "vocabulary_size": len(terms), "fit_documents": documents,
                        "options": protocol["tfidf"]["options"], "fields_shape": list(source.shape),
                        "fields_nnz": int(source.nnz), "zero_field_texts": features.zero_rows(source)}
    else:
        lookup, source, pair = minilm["index"], minilm["matrix"], features.pair_dense
        feature_info = {"kind": "minilm", "features_manifest_hash": minilm["manifest"]["manifest_hash"],
                        "matrix_sha256": minilm["manifest"]["files"]["minilm-fields.npy"],
                        "dimension": int(source.shape[1])}
    tick = time.perf_counter()
    train_matrix = _design(train, lookup, source, pair)
    timing["train_descriptor_seconds"] = time.perf_counter() - tick
    classifier, fitted = model.fit_logistic(train_matrix, [r["label"] for r in train], labels, protocol["classifier"])
    timing["classifier_fit_seconds"] = fitted["fit_seconds"]
    zero = {"train": features.zero_rows(train_matrix)} if family == "tfidf" else {}
    predictions = {}
    for dataset, rows in evaluation.items():
        tick = time.perf_counter()
        matrix = _design(rows, lookup, source, pair)
        probabilities = model.sklearn_probabilities(classifier, matrix, labels)
        timing[f"predict_{dataset}_seconds"] = time.perf_counter() - tick
        prediction = model.prediction_rows([r["sample_id"] for r in rows], probabilities, labels)
        model.compare_replay(prediction, model.replay_probabilities(fitted["classes"], fitted["coef"],
                                                                    fitted["intercept"], matrix, labels),
                             labels, f"{task}-{recipe}/{dataset}", REPLAY_TOLERANCE)
        name = f"predictions-{dataset}.jsonl"
        files[name] = write_once(directory / name, jsonl_bytes(prediction))
        predictions[dataset] = {"file": name, "count": len(prediction),
                                "ids_fingerprint": fingerprint([r["sample_id"] for r in rows]),
                                "predicted_label_counts": dict(sorted(Counter(r["predicted_label"] for r in prediction).items()))}
        if family == "tfidf":
            zero[dataset] = features.zero_rows(matrix)
    files["coef.npy"] = write_once(directory / "coef.npy", model.npy_bytes(fitted["coef"]))
    files["intercept.npy"] = write_once(directory / "intercept.npy", model.npy_bytes(fitted["intercept"]))
    rules = protocol["classifier_rules"]
    summary = {"schema_version": 1, "fit": f"{task}-{recipe}", "task": task, "recipe": recipe, "family": family,
               "budget": budget, "label_order": labels, "classes": fitted["classes"],
               "decision_rule": rules["binary"] if len(labels) == 2 else rules["multiclass"], "argmax": rules["argmax"],
               "classifier": protocol["classifier"], "n_iter": fitted["n_iter"],
               "coef_shape": list(fitted["coef"].shape), "intercept_shape": list(fitted["intercept"].shape),
               "descriptor": {"formula": protocol["pair_descriptor"]["formula"], "width": int(train_matrix.shape[1]),
                              "zero_rows": zero},
               "features": feature_info,
               "training": {"count": len(train), "ordered_ids_fingerprint": fingerprint([r["sample_id"] for r in train]),
                            "ids_fingerprint": fingerprint(sorted(r["sample_id"] for r in train)),
                            "input_hashes_fingerprint": fingerprint([r["input_hash"] for r in train]),
                            "label_counts": dict(sorted(Counter(r["label"] for r in train).items())),
                            "groups": len({r["group_id"] for r in train})},
               "evaluation_datasets": list(TASK_DATASETS[task]), "predictions": predictions, "files": files}
    model_sha = write_once(directory / "model.json", json_bytes(summary))
    write_json_once(directory / "timing.json", timing)
    return model_sha


def _load_tfidf_fields(directory, summary):
    import scipy.sparse as sp
    keys = read_json_file(directory / "fields-index.json")
    shape = tuple(summary["features"]["fields_shape"])
    parts = {part: model.load_npy(directory / f"fields.{part}.npy") for part in ("data", "indices", "indptr")}
    matrix = sp.csr_matrix((parts["data"], parts["indices"], parts["indptr"]), shape=shape)
    matrix.check_format(full_check=True)
    require(isinstance(keys, list) and len(keys) == shape[0] and keys == sorted(set(keys)), "TF-IDF field index invalid")
    return keys, matrix


def _verify_fit_dir(ctx, minilm, *, replay):
    """Every fit: inventory, hashes, training membership, prediction rows and (optionally) saved-model replay."""
    root = safe_path(ctx["output"], "fit")
    manifest = _sealed_manifest(root, "fit")
    require(set(manifest.get("fits", {})) == set(FITS), "Fit manifest inventory differs")
    expected = {"manifest.json", "run.json"} | {f"{fit}/{name}" for fit in FITS
                                                 for name in _fit_files(fit.split("-", 1)[0],
                                                                        split_recipe(fit.split("-", 1)[1])[0])}
    _check_inventory(root, expected, "fit")
    require(manifest["features_manifest_hash"] == minilm["manifest"]["manifest_hash"]
            and manifest["prepared_manifest_hash"] == ctx["manifest"]["manifest_hash"], "Fit inputs differ")
    predictions, summaries, differences = {}, {}, {}
    for fit in FITS:
        task, recipe = fit.split("-", 1)
        family, budget = split_recipe(recipe)
        directory, labels = root / fit, list(LABELS[task])
        require(sha256_file(directory / "model.json") == manifest["fits"][fit]["model_sha256"], f"{fit}: model.json changed")
        summary = read_json_file(directory / "model.json")
        require(set(summary["files"]) == _fit_files(task, family) - {"model.json", "timing.json"},
                f"{fit}: model file inventory differs")
        for name, sha in summary["files"].items():
            require(sha256_file(directory / name) == sha, f"{fit}: changed artifact {name}")
        train = data.training_rows(ctx["prepared"], task, budget)
        require(summary["training"]["ordered_ids_fingerprint"] == fingerprint([r["sample_id"] for r in train])
                and summary["training"]["count"] == budget and summary["label_order"] == labels
                and summary["classifier"] == ctx["protocol"]["classifier"], f"{fit}: training identity differs")
        coef, intercept = model.load_npy(directory / "coef.npy"), model.load_npy(directory / "intercept.npy")
        require(list(coef.shape) == summary["coef_shape"] and list(intercept.shape) == summary["intercept_shape"]
                and coef.dtype == np.float64 and intercept.dtype == np.float64, f"{fit}: coefficient arrays differ")
        if family == "tfidf":
            keys, source = _load_tfidf_fields(directory, summary)
            lookup, pair = {k: i for i, k in enumerate(keys)}, features.pair_sparse
        else:
            require(summary["features"]["features_manifest_hash"] == minilm["manifest"]["manifest_hash"],
                    f"{fit}: MiniLM feature identity differs")
            lookup, source, pair = minilm["index"], minilm["matrix"], features.pair_dense
        for dataset in TASK_DATASETS[task]:
            rows = ctx["prepared"]["evaluation"][dataset]
            stored = read_jsonl_file(directory / f"predictions-{dataset}.jsonl")
            model.check_prediction_rows(stored, [r["sample_id"] for r in rows], labels, f"{fit}/{dataset}")
            if replay:
                replayed = model.replay_probabilities(summary["classes"], coef, intercept,
                                                      _design(rows, lookup, source, pair), labels)
                differences[f"{fit}/{dataset}"] = model.compare_replay(stored, replayed, labels, f"{fit}/{dataset}",
                                                                       REPLAY_TOLERANCE)
            predictions[(recipe, dataset)] = stored
        summaries[fit] = summary
    return {"manifest": manifest, "predictions": predictions, "summaries": summaries, "replay_differences": differences}


def _freeze_payload(ctx):
    output = ctx["output"]
    artifacts = {f"{stage}/{name}": sha for stage in FROZEN_STAGES
                 for name, sha in tree_hashes(safe_path(output, stage)).items()}
    fit_manifest = _sealed_manifest(output / "fit", "fit")
    return {"schema_version": 1, "protocol": PROTOCOL_ID, "status": "FROZEN",
            "protocol_identity": ctx["prepared"]["protocol_identity"],
            "source_identity": ctx["manifest"]["source_identity"], "environment": ctx["manifest"]["environment"],
            "model_identity": ctx["manifest"]["model_identity"], "inputs": ctx["inputs"],
            "manifest_hashes": {stage: _sealed_manifest(output / stage, stage)["manifest_hash"] for stage in FROZEN_STAGES},
            "fits": fit_manifest["fits"], "cells": list(CELLS),
            "total_predictions": ctx["protocol"]["total_predictions"], "artifacts": artifacts,
            "notice": "All eight classifiers and all twelve prediction sets are frozen before this run's first "
                      "test-label read."}


def _verify_freeze(ctx):
    path = ctx["output"] / "freeze.json"
    require(path.is_file() and not path.is_symlink(), "No freeze.json: fit all eight classifiers first; gold stays unread")
    saved = check_seal(read_json_file(path), "freeze_hash", "freeze")
    payload = _freeze_payload(ctx)
    body = {k: v for k, v in saved.items() if k not in ("created_at", "git", "freeze_hash")}
    if body != payload:
        changed = sorted(k for k in set(body) | set(payload) if body.get(k) != payload.get(k))
        detail = ""
        if "artifacts" in changed:
            a, b = body.get("artifacts", {}), payload["artifacts"]
            detail = f"; artifacts {sorted(n for n in set(a) | set(b) if a.get(n) != b.get(n))[:5]}"
        raise MatrixError(f"Frozen evidence changed in {changed}{detail}; preserve this run")
    return saved


def _fit(output):
    started = time.perf_counter()
    ctx = context(output)
    output = ctx["output"]
    preflight = _verify_preflight(ctx)
    minilm = _load_minilm(ctx)
    if (output / "freeze.json").exists():
        return {"status": "VERIFIED_EXISTING", "freeze_hash": _verify_freeze(ctx)["freeze_hash"]}
    require(not (output / "evaluation-access.json").exists(), "Evaluation access exists without a freeze; preserve the run")
    if not (output / "fit").exists():
        with stage_directory(output, "fit") as staging:
            fits = {fit: {"model_sha256": _fit_one(ctx, staging / fit, *fit.split("-", 1), minilm)} for fit in FITS}
            manifest = seal({"schema_version": 1, "protocol": PROTOCOL_ID, "fits": fits,
                             "prepared_manifest_hash": ctx["manifest"]["manifest_hash"],
                             "preflight_manifest_hash": preflight["manifest_hash"],
                             "features_manifest_hash": minilm["manifest"]["manifest_hash"],
                             "shared_squad_model": "each SQuAD recipe has one classifier scoring both squad1 and squad2"},
                            "manifest_hash")
            write_json_once(staging / "manifest.json", manifest)
            write_json_once(staging / "run.json", _run_record(started))
    verified = _verify_fit_dir(ctx, minilm, replay=True)
    freeze = seal({**_freeze_payload(ctx), "created_at": utc_now(), "git": git_state(list(source_files()))},
                  "freeze_hash")
    write_json_once(output / "freeze.json", freeze)
    return {"status": "FROZEN", "freeze_hash": freeze["freeze_hash"], "fits": len(FITS),
            "predictions": sum(len(rows) for rows in verified["predictions"].values()),
            "max_replay_difference": max(verified["replay_differences"].values())}


# ---------------------------------------------------------------- evaluation inputs (after the freeze only)

def load_references(archive, protocol, prepared):
    """Per-ID StartLux-4B/9B predictions from the accepted matrix ZIP, checked against their pins; no gold."""
    result = {}
    for cell in REFERENCE_CELLS:
        model_name, dataset = cell.split("-", 1)
        spec = protocol["references"][cell]
        ids = [row["sample_id"] for row in prepared["evaluation"][dataset]]
        if spec["kind"] == "historical_reference":
            rows = [json.loads(line) for line in data.read_member(archive, spec["member"]).split(b"\n") if line.strip()]
        else:
            prefix = spec["member_prefix"]
            config_hash = fingerprint(json.loads(data.read_member(archive, prefix + "config.json")))
            require(config_hash == spec["config_hash"], f"{cell}: prediction configuration differs from its pin")
            found = {}
            for name in sorted(n for n in archive.namelist() if n.startswith(prefix + "shard-")):
                shard = json.loads(data.read_member(archive, name))
                require(shard.get("config_hash") == config_hash and fingerprint(shard["rows"]) == shard.get("sha256")
                        and shard.get("count") == len(shard["rows"]), f"{cell}: invalid prediction shard {name}")
                for row in shard["rows"]:
                    require(row.get("config_hash") == config_hash and row.get("model") == "startlux"
                            and row["sample_id"] not in found, f"{cell}: mixed or duplicate prediction in {name}")
                    found[row["sample_id"]] = row
            require(set(found) == set(ids), f"{cell}: predictions do not cover the evaluation set exactly")
            require(fingerprint(sorted(found.values(), key=lambda r: r["sample_id"])) == spec["predictions_hash"],
                    f"{cell}: predictions differ from the accepted completion")
            completion = json.loads(data.read_member(archive, spec["completion_member"]))
            require(completion.get("predictions_hash") == spec["predictions_hash"] and completion.get("count") == len(ids),
                    f"{cell}: completion receipt differs")
            rows = [{"sample_id": sid, "status": found[sid]["status"], "prediction": found[sid]["prediction"]}
                    for sid in ids]
        labels = LABELS[DATASET_TASK[dataset]]
        require([row.get("sample_id") for row in rows] == ids and len(rows) == spec["count"]
                and fingerprint(rows) == spec["compact_predictions_hash"], f"{cell}: per-ID predictions differ from pin")
        require(all(row["status"] in ("ok", "error") and (row["status"] != "ok" or row["prediction"] in labels)
                    for row in rows), f"{cell}: invalid terminal prediction")
        result[cell] = rows
    return result


def read_gold(archive, protocol, prepared):
    """The pinned per-ID gold subsets; called only after the freeze and the access receipt."""
    gold = {}
    for dataset in DATASETS:
        spec = protocol["gold"][dataset]
        values = json.loads(data.read_member(archive, spec["member"]))
        ids = [row["sample_id"] for row in prepared["evaluation"][dataset]]
        labels = set(LABELS[DATASET_TASK[dataset]])
        require(isinstance(values, dict) and set(values) == set(ids) and all(values[s] in labels for s in ids),
                f"Gold for {dataset} does not cover the evaluation inputs with valid labels")
        require(fingerprint(values) == spec["subset_fingerprint"], f"Gold for {dataset} differs from its pinned fingerprint")
        gold[dataset] = values
    return gold


def _diagnostics(examples, rows, gold, labels, task):
    pairs = Counter((gold[r["sample_id"]], r["predicted_label"]) for r in rows)
    support = Counter(gold[r["sample_id"]] for r in rows)
    predicted = Counter(r["predicted_label"] for r in rows)
    per_label = {}
    for label in labels:
        hit = pairs[label, label]
        per_label[label] = {"support": support[label], "predicted": predicted[label],
                            "precision": hit / predicted[label] if predicted[label] else 0.0,
                            "recall": hit / support[label] if support[label] else 0.0,
                            "f1": 2 * hit / (support[label] + predicted[label]) if support[label] + predicted[label] else 0.0}
    result = {"macro_f1": sum(v["f1"] for v in per_label.values()) / len(labels), "per_label": per_label,
              "confusion_label_order": list(labels),
              "confusion_matrix": [[pairs[a, b] for b in labels] for a in labels]}
    if task == "anli":
        by_round = {}
        for example, row in zip(examples, rows):
            entry = by_round.setdefault(example["round"], [0, 0])
            entry[0] += 1
            entry[1] += gold[row["sample_id"]] == row["predicted_label"]
        result["per_round"] = {r: {"n": n, "correct": c, "accuracy": c / n} for r, (n, c) in sorted(by_round.items())}
    return result


def score(protocol, prepared, predictions, references, gold):
    """Pure scoring: 12 CPU cells, 6 verified LLM reference cells and exactly the 36 predeclared differences."""
    cells, reference_cells, outcomes = {}, {}, {}
    for dataset in DATASETS:
        task = DATASET_TASK[dataset]
        labels, examples = list(LABELS[task]), prepared["evaluation"][dataset]
        for recipe in RECIPES:
            rows = predictions[(recipe, dataset)]
            compact = {r["sample_id"]: {"status": "ok", "prediction": r["predicted_label"]} for r in rows}
            metric, outcome = stats.direct(examples, compact, gold[dataset], labels)
            family, budget = split_recipe(recipe)
            cells[f"{recipe}-{dataset}"] = {"recipe": recipe, "family": family, "budget": budget, "dataset": dataset,
                                            "fit": f"{task}-{recipe}", **metric,
                                            **_diagnostics(examples, rows, gold[dataset], labels, task)}
            outcomes[(recipe, dataset)] = outcome
        for model_name in REFERENCE_MODELS:
            cell = f"{model_name}-{dataset}"
            metric, outcome = stats.direct(examples, {r["sample_id"]: r for r in references[cell]}, gold[dataset], labels)
            require(metric["correct"] == protocol["references"][cell]["accepted_correct"],
                    f"{cell} re-scores {metric['correct']}, not its accepted {protocol['references'][cell]['accepted_correct']}")
            reference_cells[cell] = {"model": model_name, "dataset": dataset, **metric,
                                     "kind": protocol["references"][cell]["kind"],
                                     "compact_predictions_hash": protocol["references"][cell]["compact_predictions_hash"]}
            outcomes[(model_name, dataset)] = outcome
    bootstrap, result = protocol["evaluation"]["bootstrap"], {}
    for spec in protocol["evaluation"]["comparisons"]:
        dataset = spec["dataset"]
        difference = stats.paired_difference(prepared["evaluation"][dataset], outcomes[(spec["candidate"], dataset)],
                                             outcomes[(spec["reference"], dataset)], cluster=bootstrap["cluster"],
                                             repetitions=bootstrap["repetitions"], seed=bootstrap["seed"])
        require(difference["cluster_count"] == protocol["evaluation_sets"][dataset]["groups"],
                f"{spec['id']}: cluster count differs from its pin")
        result[spec["id"]] = {**spec, **difference}
    require(list(result) == [c["id"] for c in comparisons()], "Comparison inventory differs")
    return {"status": "complete", "protocol": PROTOCOL_ID, "cells": cells, "reference_cells": reference_cells,
            "comparisons_descriptive": result,
            "gold": {dataset: {"member": protocol["gold"][dataset]["member"],
                               "subset_fingerprint": protocol["gold"][dataset]["subset_fingerprint"],
                               "count": len(gold[dataset]),
                               "label_counts": dict(sorted(Counter(gold[dataset].values()).items()))} for dataset in DATASETS},
            "new_predictions": sum(len(rows) for rows in predictions.values()),
            "multiplicity": protocol["evaluation"]["multiplicity"], "claim_limit": protocol["evaluation"]["claim_limit"],
            "retrospective_notice": protocol["retrospective_notice"]}


def _evaluation_body(value):
    return {k: v for k, v in value.items() if k not in ("created_at", "evaluation_hash", "freeze_hash", "access_hash")}


def _verify_evaluation(ctx, freeze):
    output = ctx["output"]
    access = check_seal(read_json_file(output / "evaluation-access.json", "evaluation-access.json"), "access_hash",
                        "evaluation access")
    root = safe_path(output, "evaluation")
    _check_inventory(root, {"evaluation.json", "run.json"}, "evaluation")
    result = check_seal(read_json_file(root / "evaluation.json"), "evaluation_hash", "evaluation")
    stamps = [datetime.fromisoformat(v["created_at"]) for v in (freeze, access, result)]
    require(all(s.tzinfo is not None for s in stamps) and stamps[0] <= stamps[1] <= stamps[2],
            "Freeze, access and evaluation are out of order")
    require(access["freeze_hash"] == freeze["freeze_hash"] == result["freeze_hash"]
            and result["access_hash"] == access["access_hash"] and result["status"] == "complete"
            and set(result["cells"]) == set(CELLS)
            and set(result["comparisons_descriptive"]) == {c["id"] for c in comparisons()},
            "Evaluation is not bound to this freeze/access or is incomplete")
    return result


def _evaluate(output):
    started = time.perf_counter()
    ctx = context(output)
    output, protocol, prepared = ctx["output"], ctx["protocol"], ctx["prepared"]
    freeze = _verify_freeze(ctx)
    minilm = _load_minilm(ctx)
    predictions = _verify_fit_dir(ctx, minilm, replay=False)["predictions"]
    access_path = output / "evaluation-access.json"
    if (output / "evaluation").exists():
        return {"status": "VERIFIED_EXISTING", "evaluation_hash": _verify_evaluation(ctx, freeze)["evaluation_hash"]}
    require(not access_path.exists(), "evaluation-access.json exists without a completed evaluation; preserve this run "
                                      "for review (test labels may already have been read)")
    with data.open_bundle(ctx["inputs"]["matrix_bundle"], protocol["sources"]["matrix_bundle"]) as archive:
        references = load_references(archive, protocol, prepared)
        access = seal({"schema_version": 1, "protocol": PROTOCOL_ID, "freeze_hash": freeze["freeze_hash"],
                       "freeze_sha256": sha256_file(output / "freeze.json"), "created_at": utc_now(),
                       "matrix_bundle_sha256": protocol["sources"]["matrix_bundle"]["sha256"],
                       "gold": {d: protocol["gold"][d] for d in DATASETS},
                       "reference_hashes": {c: protocol["references"][c]["compact_predictions_hash"] for c in REFERENCE_CELLS},
                       "isolation": "First test-label read of this run, after the freeze. The same test sets were "
                                    "evaluated in earlier studies; no global secrecy is claimed."}, "access_hash")
        write_json_once(access_path, access)
        gold = read_gold(archive, protocol, prepared)
    with stage_directory(output, "evaluation") as staging:
        body = score(protocol, prepared, predictions, references, gold)
        result = seal({**body, "freeze_hash": freeze["freeze_hash"], "access_hash": access["access_hash"],
                       "created_at": utc_now()}, "evaluation_hash")
        write_json_once(staging / "evaluation.json", result)
        write_json_once(staging / "run.json", _run_record(started))
    return {"status": "COMPLETE", "evaluation_hash": result["evaluation_hash"],
            "accuracy": {cell: value["accuracy"] for cell, value in result["cells"].items()}}


# ---------------------------------------------------------------- audit and bundle

def _audit_tfidf_analyzer(ctx, verified, texts):
    differences = {}
    for fit, summary in verified["summaries"].items():
        if summary["family"] != "tfidf":
            continue
        directory = ctx["output"] / "fit" / fit
        keys, saved = _load_tfidf_fields(directory, summary)
        terms, idf = read_json_file(directory / "vocabulary.json"), model.load_npy(directory / "idf.npy")
        options = features.vectorizer_options(ctx["protocol"])
        replayed = features.replay_tfidf([texts[k] for k in keys], terms, idf, options)
        require(np.array_equal(replayed.indptr, saved.indptr) and np.array_equal(replayed.indices, saved.indices),
                f"{fit}: independent TF-IDF analyzer gives a different sparsity pattern")
        difference = float(np.max(np.abs(replayed.data - saved.data))) if saved.nnz else 0.0
        require(difference <= REPLAY_TOLERANCE, f"{fit}: independent TF-IDF values differ by {difference:.3e}")
        differences[fit] = difference
    return differences


def _audit_refit(ctx, verified, minilm, texts):
    result = {}
    for fit, summary in verified["summaries"].items():
        task, recipe = fit.split("-", 1)
        family, budget = split_recipe(recipe)
        directory, labels = ctx["output"] / "fit" / fit, list(LABELS[task])
        train = data.training_rows(ctx["prepared"], task, budget)
        if family == "tfidf":
            vectorizer, terms, idf, _ = features.fit_tfidf([r["field_a"] for r in train], [r["field_b"] for r in train],
                                                           ctx["protocol"])
            keys, saved = _load_tfidf_fields(directory, summary)
            source = features.tfidf_fields(vectorizer, [texts[k] for k in keys])
            require(terms == read_json_file(directory / "vocabulary.json")
                    and np.array_equal(idf, model.load_npy(directory / "idf.npy"))
                    and all(np.array_equal(getattr(source, p), getattr(saved, p)) for p in ("data", "indices", "indptr")),
                    f"{fit}: refitted TF-IDF vocabulary/IDF/fields differ")
            lookup, pair = {k: i for i, k in enumerate(keys)}, features.pair_sparse
        else:
            lookup, source, pair = minilm["index"], minilm["matrix"], features.pair_dense
        _, refit = model.fit_logistic(_design(train, lookup, source, pair), [r["label"] for r in train], labels,
                                      ctx["protocol"]["classifier"])
        coef_diff = float(np.max(np.abs(refit["coef"] - model.load_npy(directory / "coef.npy"))))
        intercept_diff = float(np.max(np.abs(refit["intercept"] - model.load_npy(directory / "intercept.npy"))))
        require(refit["classes"] == summary["classes"] and refit["n_iter"] == summary["n_iter"]
                and max(coef_diff, intercept_diff) <= REFIT_TOLERANCE, f"{fit}: deterministic refit differs")
        result[fit] = {"max_coef_abs_diff": coef_diff, "max_intercept_abs_diff": intercept_diff,
                       "n_iter": refit["n_iter"]}
    return result


def _audit_encoder(ctx, minilm, texts, per_kind=64):
    rows = minilm["texts"]
    multi = [r["text_sha256"] for r in rows if len(r["chunk_lengths"]) > 1][:per_kind]
    single = [r["text_sha256"] for r in rows if len(r["chunk_lengths"]) == 1][:per_kind]
    keys = multi + single
    vectors, _ = features.encode_texts([texts[k] for k in keys], ctx["inputs"]["model_dir"], ctx["protocol"])
    saved = minilm["matrix"][[minilm["index"][k] for k in keys]]
    difference = float(np.max(np.abs(vectors - saved)))
    require(difference <= ENCODER_SPOT_TOLERANCE, f"Re-encoded fields differ from frozen features by {difference:.3e}")
    return {"multi_chunk_fields": len(multi), "single_chunk_fields": len(single), "max_abs_diff": difference,
            "tolerance": ENCODER_SPOT_TOLERANCE}


def _verify_audit(ctx, freeze, evaluation):
    root = safe_path(ctx["output"], "audit")
    _check_inventory(root, {"audit.json", "run.json"}, "audit")
    report = check_seal(read_json_file(root / "audit.json"), "audit_hash", "audit")
    require(report["status"] == "PASS" and report["freeze_hash"] == freeze["freeze_hash"]
            and report["evaluation_hash"] == evaluation["evaluation_hash"], "Audit is not bound to this evaluation")
    return report


def _audit(output):
    started = time.perf_counter()
    ctx = context(output)
    freeze = _verify_freeze(ctx)
    evaluation = _verify_evaluation(ctx, freeze)
    if (ctx["output"] / "audit").exists():
        return {"status": "VERIFIED_EXISTING", "audit_hash": _verify_audit(ctx, freeze, evaluation)["audit_hash"]}
    _check_model(ctx)
    minilm = _load_minilm(ctx)
    keys, values, _ = field_inventory(ctx["prepared"])
    texts = dict(zip(keys, values))
    with stage_directory(ctx["output"], "audit") as staging:
        verified = _verify_fit_dir(ctx, minilm, replay=True)
        checks = {"saved_model_replay_max_abs_diff": verified["replay_differences"],
                  "tfidf_independent_analyzer_max_abs_diff": _audit_tfidf_analyzer(ctx, verified, texts),
                  "deterministic_refit": _audit_refit(ctx, verified, minilm, texts),
                  "encoder_spot_check": _audit_encoder(ctx, minilm, texts)}
        with data.open_bundle(ctx["inputs"]["matrix_bundle"], ctx["protocol"]["sources"]["matrix_bundle"]) as archive:
            references = load_references(archive, ctx["protocol"], ctx["prepared"])
            gold = read_gold(archive, ctx["protocol"], ctx["prepared"])
        body = score(ctx["protocol"], ctx["prepared"], verified["predictions"], references, gold)
        stored = _evaluation_body(evaluation)
        if body != stored:
            changed = sorted(k for k in set(body) | set(stored) if body.get(k) != stored.get(k))
            raise MatrixError(f"Re-scored evaluation differs from evaluation.json in {changed}")
        checks["rescore"] = "12 CPU cells, 6 LLM reference cells and 36 comparisons equal evaluation.json exactly"
        report = seal({"status": "PASS", "protocol": PROTOCOL_ID, "freeze_hash": freeze["freeze_hash"],
                       "evaluation_hash": evaluation["evaluation_hash"], "checks": checks,
                       "tolerances": {"replay": REPLAY_TOLERANCE, "refit": REFIT_TOLERANCE,
                                      "encoder_spot": ENCODER_SPOT_TOLERANCE},
                       "scope": "Self-audit by the implementation; independent acceptance is separate."}, "audit_hash")
        write_json_once(staging / "audit.json", report)
        write_json_once(staging / "run.json", _run_record(started))
    return {"status": "PASS", "audit_hash": report["audit_hash"]}


def _bundle_members(output):
    members = {}
    for path in sorted(output.rglob("*")):
        relative = path.relative_to(output)
        # Interrupted hidden staging directories are evidence too; only the lock and exports are skipped.
        if relative.parts[0] == "exports" or relative.as_posix() == ".cpu-matrix.lock":
            continue
        require(not path.is_symlink(), f"Symlink in output: {path}")
        if path.is_file():
            members[relative.as_posix()] = path.read_bytes()
    return members


def _bundle(output):
    ctx = context(output)
    freeze = _verify_freeze(ctx)
    evaluation = _verify_evaluation(ctx, freeze)
    audit = _verify_audit(ctx, freeze, evaluation)
    members = _bundle_members(ctx["output"])
    # The experiment may run before a Git commit exists; retain the actual frozen source bytes.
    for relative, expected_sha in freeze["source_identity"]["files"].items():
        name = f"code/{relative}"
        require(name not in members, f"Source snapshot member already exists: {name}")
        payload = safe_path(PROJECT, relative).read_bytes()
        require(sha256_bytes(payload) == expected_sha, f"Source changed while exporting: {relative}")
        members[name] = payload
    manifest = {"schema_version": 1, "protocol": PROTOCOL_ID, "freeze_hash": freeze["freeze_hash"],
                "evaluation_hash": evaluation["evaluation_hash"], "audit_hash": audit["audit_hash"],
                "files": {name: {"sha256": sha256_bytes(b), "bytes": len(b)} for name, b in members.items()},
                "notice": "Raw texts, fitting labels, features and models stay outside Git; test gold remains in the "
                          "pinned direct-matrix ZIP. Hash-verified frozen source bytes are included under code/."}
    members["bundle_manifest.json"] = json_bytes(manifest)
    exports = ctx["output"] / "exports"
    require(not exports.is_symlink(), "Symlinked export directory")
    path = exports / "cpu_matrix_bundle.zip"
    if path.exists():
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            require(len(names) == len(set(names)) and set(names) == set(members)
                    and all(archive.read(n) == members[n] for n in names), "Existing export differs; preserve it")
        return {"status": "VERIFIED_EXISTING", "bundle": str(path), "sha256": sha256_file(path)}
    exports.mkdir(exist_ok=True)
    # Write a private partial file, then hard-link it into place: an interrupted export never leaves a final ZIP.
    partial = exports / f".cpu_matrix_bundle.zip.partial-{time.time_ns()}-{os.getpid()}"
    with partial.open("xb") as handle:
        with zipfile.ZipFile(handle, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name in sorted(members):
                info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type, info.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
                archive.writestr(info, members[name])
        handle.flush()
        os.fsync(handle.fileno())
    os.link(partial, path)
    partial.unlink()
    return {"status": "COMPLETE", "bundle": str(path), "sha256": sha256_file(path), "members": len(members)}


IMPLEMENTATIONS = {"preflight": _preflight, "encode": _encode, "fit": _fit, "evaluate": _evaluate, "audit": _audit,
                   "bundle": _bundle}


def _locked(name, output):
    output = normal(output)
    require(output.is_dir() and not output.is_symlink(), f"Output directory {output} does not exist; run prepare first")
    with output_lock(output, name):
        return IMPLEMENTATIONS[name](output)


def prepare(output, **inputs):
    output = normal(output)
    check_output_location(output, _input_roots({k: str(v) for k, v in inputs.items() if k != "protocol_path"}))
    with output_lock(output, "prepare"):
        return _prepare(output, **inputs)


def preflight(output):
    return _locked("preflight", output)


def encode(output):
    return _locked("encode", output)


def fit(output):
    return _locked("fit", output)


def evaluate(output):
    return _locked("evaluate", output)


def audit(output):
    return _locked("audit", output)


def bundle(output):
    return _locked("bundle", output)


def run(output, *, stop_after="bundle", **inputs):
    """All stages in order under one lock; ``stop_after`` permits a review gate (e.g. after the freeze)."""
    require(stop_after in STAGE_ORDER, f"Unknown stage {stop_after!r}")
    output = normal(output)
    check_output_location(output, _input_roots({k: str(v) for k, v in inputs.items() if k != "protocol_path"}))
    results = {}
    with output_lock(output, f"run --stop-after {stop_after}"):
        results["prepare"] = _prepare(output, **inputs)
        for stage in STAGE_ORDER[1:STAGE_ORDER.index(stop_after) + 1]:
            results[stage] = IMPLEMENTATIONS[stage](output)
    return results


def status(output):
    """Presence only (no verification, no lock, no gold)."""
    output = normal(output)
    names = ("prepared", "preflight", "features", "fit", "freeze.json", "evaluation-access.json", "evaluation", "audit",
             "exports/cpu_matrix_bundle.zip")
    return {"output": str(output), "present": {name: (output / name).exists() for name in names},
            "failed_stages": sorted(p.name for p in output.glob("*.failed-*")) if output.is_dir() else [],
            "interrupted_stages": sorted(p.name for p in output.glob(".*.staging-*")) if output.is_dir() else [],
            "note": "Presence only; each stage command re-verifies its inputs before doing anything."}
