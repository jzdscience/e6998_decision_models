"""Fixed method constants, protocol validation, identities and write-once helpers (cpu-matrix-v1).

Method choices live here as constants and must equal the protocol file; the protocol file adds the
data pins (source hashes, counts, fingerprints). Nothing in this module opens gold, loads a model or
fits a classifier.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
from importlib import metadata
import json
import os
from pathlib import Path
import platform
import socket
import subprocess

from ..cheap_baselines.encoder import ENCODER_SPEC
from ..common import canonical, fingerprint

PROJECT = Path(__file__).resolve().parents[2]
PROTOCOL_PATH = PROJECT / "configs" / "cpu_matrix_protocol.json"
REQUIREMENTS_PATH = PROJECT / "configs" / "cheap_baseline_requirements.txt"
PROTOCOL_ID = "cpu-matrix-v1"
REVISION = 1
SEED = 6998
RANK_NAMESPACE = "cpu-matrix-v1"
TASKS = ("squad", "anli")
DATASETS = ("squad1", "squad2", "anli")
TASK_DATASETS = {"squad": ("squad1", "squad2"), "anli": ("anli",)}
DATASET_TASK = {dataset: task for task, names in TASK_DATASETS.items() for dataset in names}
FAMILIES = ("tfidf", "minilm")
BUDGETS = (400, 1600)
RECIPES = tuple(f"{family}{budget}" for family in FAMILIES for budget in BUDGETS)
FITS = tuple(f"{task}-{recipe}" for task in TASKS for recipe in RECIPES)
CELLS = tuple(f"{recipe}-{dataset}" for dataset in DATASETS for recipe in RECIPES)
REFERENCE_MODELS = ("startlux4b", "startlux9b")
REFERENCE_CELLS = tuple(f"{model}-{dataset}" for dataset in DATASETS for model in REFERENCE_MODELS)
LABELS = {"squad": ("answerable", "unanswerable"), "anli": ("entailment", "neutral", "contradiction")}
ROUNDS = ("R1", "R2", "R3")
STRATA = {"squad": LABELS["squad"], "anli": tuple(f"{r}/{label}" for r in ROUNDS for label in LABELS["anli"])}
FIELDS = {
    "squad": {"prefix": "Passage:\n", "delimiter": "\n\nQuestion:\n", "field_a": "passage", "field_b": "question",
              "first_text_hash": "context_hash"},
    "anli": {"prefix": "Premise:\n", "delimiter": "\n\nHypothesis:\n", "field_a": "premise", "field_b": "hypothesis",
             "first_text_hash": "premise_hash"},
}
FORBIDDEN_INPUT_FIELDS = ("gold", "label", "answers", "answer", "is_impossible", "target", "reason", "model_label")
VECTORIZER = {"analyzer": "word", "ngram_range": [1, 2], "lowercase": True, "strip_accents": None,
              "token_pattern": "(?u)\\b\\w\\w+\\b", "stop_words": None, "min_df": 1, "max_df": 1.0,
              "max_features": None, "binary": False, "norm": "l2", "use_idf": True, "smooth_idf": True,
              "sublinear_tf": False}
TFIDF = {
    "options": VECTORIZER, "dtype": "float64", "sparse": True,
    "fit_documents": "field_a then field_b texts of the selected training rows of the same task and budget "
                     "(2N documents in training order); never evaluation text and never the other budget",
    "transform": "each field separately with the same fitted vectorizer (shared coordinates)",
    "zero_vectors": "a field without any in-vocabulary term is a zero vector; counted, never dropped or replaced",
}
PAIR_DESCRIPTOR = {
    "formula": "L2([u, v, abs(u - v), u * v])",
    "u": "field_a (SQuAD passage, ANLI premise)", "v": "field_b (SQuAD question, ANLI hypothesis)",
    "normalization": "per-row L2 of the concatenated descriptor; nothing is fitted",
    "zero_row": "an all-zero TF-IDF descriptor stays zero (intercept-only prediction) and is counted",
    "classifier_dtype": "float64",
}
MINILM_AGGREGATION = {
    "content_tokens_per_chunk": 254, "max_model_tokens": 256, "batch_size": 32,
    "special_token_ids": {"cls": 101, "sep": 102, "pad": 0},
    "special_tokens": {"cls": "[CLS]", "sep": "[SEP]", "pad": "[PAD]"},
    "tokenization": "pinned tokenizer.json with truncation and padding disabled; content IDs use "
                    "add_special_tokens=false; every unique field must also satisfy templated == [CLS] + content + [SEP] "
                    "with token type 0 and no overflow",
    "chunking": "consecutive nonoverlapping blocks of at most 254 content IDs covering every content ID exactly once; "
                "no cap on chunks, no truncation, no decode or re-tokenization",
    "chunk_input": "[CLS] + block + [SEP], attention mask 1, token type 0; right padding with PAD and mask 0",
    "chunk_pooling": "raw attention-mask mean of last_hidden_state including CLS and SEP",
    "chunk_mean_normalized": False,
    "chunk_weight": "content_tokens",
    "field_pooling": "sum over chunks of content_tokens * raw_chunk_mean divided by total content tokens, then one L2 "
                     "normalization; stored float32",
    "batch_order": "chunks sorted by (model tokens, unique-text index in SHA-256 order, chunk index)",
    "deduplication": "exact UTF-8 field text keyed by SHA-256; one shared encoding for every recipe, budget and task",
    "empty_field": "rejected: every field needs nonempty text and at least one content token",
    "single_chunk_equivalence": "a one-chunk field equals the publisher pooling (masked mean then L2) up to "
                                "floating-point tolerance",
    "limitation": "chunks do not attend to one another; this is content-length-weighted chunk pooling, not "
                  "full-sequence attention",
}
CLASSIFIER = {"C": 1.0, "l1_ratio": 0.0, "solver": "lbfgs", "tol": 0.0001, "max_iter": 5000, "fit_intercept": True,
              "class_weight": None, "random_state": 6998}
CLASSIFIER_RULES = {
    "threads": 1,
    "convergence": "a ConvergenceWarning or any n_iter >= max_iter blocks the run; artifacts are preserved",
    "binary": "sklearn stores one coefficient row for classes_[1]: P(classes_[1]) = sigmoid(x.w + b) and "
              "P(classes_[0]) = 1 - P(classes_[1])",
    "multiclass": "softmax over one coefficient row per class in classes_ order",
    "label_order": "stored probabilities follow the task label order of this protocol",
    "argmax": "first maximum in the task label order",
    "probability_check": "finite, within [0, 1], sum within 1e-9 of 1",
}
SELECTION_RULES = {
    "rank_string": "{seed}|{rank_namespace}|{task}|{sample_id}",
    "within_stratum_order": "ascending (sha256(rank_string) hex digest, sample_id)",
    "quota_rule": "base, remainder = divmod(budget, number_of_strata); the first `remainder` strata in the listed "
                  "order receive base + 1",
    "nesting": "each stratum's budget-400 prefix lies inside its budget-1600 prefix, so train400 is an exact subset "
               "of train1600",
    "training_order": "ascending sample_id",
    "shared_across_families": "TF-IDF and MiniLM recipes of one task and budget use the identical ordered rows",
    "labels": "fitting labels from the pinned prepared fit_gold.json only",
}
BOOTSTRAP = {
    "repetitions": 2000, "seed": 6998, "confidence_level": 0.95, "cluster": "group_id",
    "method": "decision_study.direct_matrix.stats.paired_difference: sorted cluster keys, numpy default_rng(seed), "
              "pooled question-weighted ratio per draw, 2.5/97.5 percentiles",
    "units": {"squad1": "article", "squad2": "article", "anli": "normalized premise"},
}
PROTOCOL_KEYS = {
    "schema_version", "protocol", "revision", "status", "authorized_by", "scope", "retrospective_notice", "seed",
    "rank_namespace", "tasks", "datasets", "recipes", "budgets", "fits", "cells", "total_predictions", "selection",
    "sources", "pools", "evaluation_sets", "gold", "references", "tfidf", "pair_descriptor", "encoder",
    "minilm_aggregation", "classifier", "classifier_rules", "preflight_expectations", "evaluation", "environment",
    "interpretation",
}


class MatrixError(RuntimeError):
    """A protocol, identity, lifecycle or numeric check failed; evidence is preserved."""


def require(condition, message):
    if not condition:
        raise MatrixError(message)


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def quotas(task, budget):
    strata = STRATA[task]
    base, remainder = divmod(budget, len(strata))
    return [base + (index < remainder) for index in range(len(strata))]


def split_recipe(recipe):
    require(recipe in RECIPES, f"Unknown recipe {recipe!r}")
    family = "tfidf" if recipe.startswith("tfidf") else "minilm"
    return family, int(recipe[len(family):])


def comparisons():
    """The 36 predeclared descriptive differences; no other pair is ever scored."""
    result = []
    for dataset in DATASETS:
        for recipe in RECIPES:
            for model in REFERENCE_MODELS:
                result.append({"id": f"{dataset}:{recipe}-minus-{model}", "family": "cpu_minus_llm",
                               "dataset": dataset, "candidate": recipe, "reference": model})
    for dataset in DATASETS:
        for budget in BUDGETS:
            result.append({"id": f"{dataset}:minilm{budget}-minus-tfidf{budget}", "family": "feature_family_at_budget",
                           "dataset": dataset, "candidate": f"minilm{budget}", "reference": f"tfidf{budget}"})
    for dataset in DATASETS:
        for family in FAMILIES:
            result.append({"id": f"{dataset}:{family}1600-minus-{family}400", "family": "budget_within_family",
                           "dataset": dataset, "candidate": f"{family}1600", "reference": f"{family}400"})
    return result


def requirement_pins(path=REQUIREMENTS_PATH):
    pins = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, separator, version = line.partition("==")
        require(separator and name and version, f"Unpinned requirement line: {line!r}")
        pins[name.strip()] = version.strip()
    return pins


def expected_method():
    """Every method field the protocol must restate exactly."""
    return {
        "schema_version": 1, "protocol": PROTOCOL_ID, "revision": REVISION, "seed": SEED,
        "rank_namespace": RANK_NAMESPACE, "datasets": list(DATASETS), "recipes": list(RECIPES),
        "budgets": list(BUDGETS), "fits": list(FITS), "cells": list(CELLS),
        "tfidf": TFIDF, "pair_descriptor": PAIR_DESCRIPTOR, "encoder": ENCODER_SPEC,
        "minilm_aggregation": MINILM_AGGREGATION, "classifier": CLASSIFIER, "classifier_rules": CLASSIFIER_RULES,
    }


def _is_sha(value):
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def _check_tasks(value):
    tasks = value.get("tasks")
    require(isinstance(tasks, dict) and list(tasks) == list(TASKS), "Protocol tasks differ")
    for task in TASKS:
        spec = tasks[task]
        expected = {"labels": list(LABELS[task]), "strata": list(STRATA[task]), "fields": FIELDS[task],
                    "evaluation_datasets": list(TASK_DATASETS[task])}
        require({k: spec.get(k) for k in expected} == expected and set(spec) == set(expected),
                f"Protocol task definition differs: {task}")


def _check_selection(value):
    selection = value.get("selection", {})
    require({k: selection.get(k) for k in SELECTION_RULES} == SELECTION_RULES, "Selection rules differ")
    expected_quotas = {task: {str(b): quotas(task, b) for b in BUDGETS} for task in TASKS}
    require(selection.get("quotas") == expected_quotas, "Selection quotas differ from the fixed divmod rule")
    fingerprints = selection.get("expected_ids_fingerprints", {})
    require(set(fingerprints) == set(TASKS) and all(
        set(fingerprints[t]) == {str(b) for b in BUDGETS} and all(_is_sha(v) for v in fingerprints[t].values())
        for t in TASKS), "Selection fingerprint pins are missing or malformed")
    require(set(selection) == set(SELECTION_RULES) | {"quotas", "expected_ids_fingerprints"},
            "Unexpected selection keys")


def _check_data_pins(value):
    sources = value.get("sources", {})
    require(set(sources) == {"v2_prepared", "v3_prepared", "matrix_bundle"}, "Source inventory differs")
    for name in ("v2_prepared", "v3_prepared"):
        files = sources[name].get("files", {})
        require(set(files) == {"data/examples.jsonl", "data/fit_gold.json", "data/manifest.json"}
                and all(_is_sha(v) for v in files.values()), f"{name} file pins differ")
    bundle = sources["matrix_bundle"]
    require(_is_sha(bundle.get("sha256")) and isinstance(bundle.get("bytes"), int), "Matrix bundle pin malformed")
    pools = value.get("pools", {})
    require(set(pools) == set(TASKS), "Pool inventory differs")
    expected_split = {"squad": ["calibration", "validation"], "anli": ["calibration"]}
    expected_source = {"squad": "v2_prepared", "anli": "v3_prepared"}
    for task in TASKS:
        pool = pools[task]
        require(pool.get("source") == expected_source[task] and pool.get("selector") == {
            "task": task, "split": expected_split[task]} and pool.get("source_split") == "train",
            f"Pool definition differs: {task}")
        require(isinstance(pool.get("rows"), int) and isinstance(pool.get("groups"), int)
                and isinstance(pool.get("role_label_counts"), dict) and _is_sha(pool.get("ids_fingerprint")),
                f"Pool pins malformed: {task}")
    sets = value.get("evaluation_sets", {})
    require(list(sets) == list(DATASETS), "Evaluation-set inventory differs")
    for dataset in DATASETS:
        spec = sets[dataset]
        require(spec.get("member") == f"data/formal/{dataset}.jsonl" and _is_sha(spec.get("member_sha256"))
                and isinstance(spec.get("count"), int) and isinstance(spec.get("groups"), int)
                and _is_sha(spec.get("ids_fingerprint")) and _is_sha(spec.get("rows_fingerprint")),
                f"Evaluation-set pins malformed: {dataset}")
    expected_cross = {"squad1": None, "squad2": {"source": "v2_prepared", "selector": {"task": "squad", "split": "holdout"}},
                      "anli": {"source": "v3_prepared", "selector": {"task": "anli", "split": "holdout"}}}
    require({d: sets[d].get("cross_check") for d in DATASETS} == expected_cross, "Evaluation cross-check sources differ")
    gold = value.get("gold", {})
    require(set(gold) == set(DATASETS) | {"access"} and all(
        gold[d].get("member") == f"sealed/{d}-gold.json" and _is_sha(gold[d].get("subset_fingerprint"))
        for d in DATASETS), "Gold pins differ")
    references = value.get("references", {})
    require(list(references) == list(REFERENCE_CELLS), "Reference LLM cell inventory differs")
    for cell in REFERENCE_CELLS:
        spec = references[cell]
        require(spec.get("kind") in {"historical_reference", "new_retrospective"}
                and _is_sha(spec.get("compact_predictions_hash")) and isinstance(spec.get("accepted_correct"), int)
                and isinstance(spec.get("count"), int), f"Reference pins malformed: {cell}")
        if spec["kind"] == "historical_reference":
            require(spec.get("member") == f"references/{cell}.jsonl", f"Reference member differs: {cell}")
        else:
            require(spec.get("member_prefix") == f"cells/{cell}/predictions/startlux/"
                    and spec.get("completion_member") == f"cells/{cell}/completion.json"
                    and _is_sha(spec.get("predictions_hash")) and _is_sha(spec.get("config_hash")),
                    f"New reference cell pins malformed: {cell}")
    expectations = value.get("preflight_expectations", {})
    require(set(expectations) == {"unique_fields", "content_tokens", "chunk_count", "multi_chunk_fields",
                                  "max_content_tokens", "max_chunks_per_field", "max_model_tokens"}
            and all(isinstance(v, int) for v in expectations.values()), "Preflight expectations malformed")
    total = len(RECIPES) * sum(sets[d]["count"] for d in DATASETS)
    require(value.get("total_predictions") == total, "Total prediction count differs from 4 x evaluation rows")


def load_protocol(path=None):
    """Read and validate the protocol; returns (protocol, identity)."""
    path = Path(path or PROTOCOL_PATH).expanduser().absolute()
    require(not path.is_symlink() and path.is_file(), f"Missing or symlinked protocol: {path}")
    raw = path.read_bytes()
    value = json.loads(raw)
    require(isinstance(value, dict) and set(value) == PROTOCOL_KEYS, "Protocol keys differ from cpu-matrix-v1")
    for key, expected in expected_method().items():
        require(value.get(key) == expected, f"Protocol method field differs: {key}")
    _check_tasks(value)
    _check_selection(value)
    evaluation = value.get("evaluation", {})
    require(evaluation.get("bootstrap") == BOOTSTRAP and evaluation.get("comparisons") == comparisons()
            and len(evaluation["comparisons"]) == 36, "Evaluation bootstrap or the 36 comparisons differ")
    require(evaluation.get("reference_models") == list(REFERENCE_MODELS), "Reference models differ")
    require(value.get("environment") == requirement_pins(), "Environment pins differ from cheap_baseline_requirements.txt")
    _check_data_pins(value)
    identity = {"path": str(path), "sha256": hashlib.sha256(raw).hexdigest(), "fingerprint": fingerprint(value)}
    return value, identity


# ---------------------------------------------------------------- identities

REUSED_SOURCES = (
    "decision_study/__init__.py", "decision_study/common.py", "decision_study/data.py", "decision_study/adapters.py",
    "decision_study/cheap_baselines/__init__.py", "decision_study/cheap_baselines/encoder.py",
    "decision_study/direct_matrix/__init__.py", "decision_study/direct_matrix/stats.py",
    "decision_study/v2/__init__.py", "decision_study/v2/data_v2.py",
    "decision_study/v3/__init__.py", "decision_study/v3/data.py",
    "configs/cheap_baseline_requirements.txt", "scripts/run_cpu_matrix.sh",
)


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def source_files():
    paths = sorted((PROJECT / "decision_study" / "cpu_matrix").glob("*.py"))
    paths += [PROJECT / name for name in REUSED_SOURCES]
    return {str(p.relative_to(PROJECT)): sha256_file(p) for p in paths}


def git_state(files):
    try:
        head = subprocess.run(["git", "-C", str(PROJECT), "rev-parse", "HEAD"], capture_output=True, text=True,
                              timeout=10)
        status = subprocess.run(["git", "--no-optional-locks", "-C", str(PROJECT), "status", "--porcelain=v1",
                                 "--untracked-files=all", "--", *files], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return {"available": False}
    if head.returncode or status.returncode:
        return {"available": False}
    return {"available": True, "commit": head.stdout.strip(), "experiment_files_committed": not status.stdout.strip()}


def environment_identity(protocol):
    packages = {}
    for name in protocol["environment"]:
        try:
            packages[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            packages[name] = None
    return {"python": platform.python_version(), "implementation": platform.python_implementation(),
            "system": platform.system(), "machine": platform.machine(), "packages": packages}


def check_environment(protocol):
    environment = environment_identity(protocol)
    require(environment["packages"] == protocol["environment"],
            "Installed packages differ from the pinned cheap-baseline environment; use .venv-cheap-baselines")
    return environment


def blas_info():
    """Informational only: the BLAS/OpenMP libraries loaded at fit time."""
    try:
        from threadpoolctl import threadpool_info
        return [{k: entry.get(k) for k in ("internal_api", "version", "num_threads", "user_api")}
                for entry in threadpool_info()]
    except Exception as exc:  # pragma: no cover - diagnostic only
        return [{"error": f"{type(exc).__name__}: {exc}"}]


# ---------------------------------------------------------------- write-once artifacts

def json_bytes(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")


def jsonl_bytes(rows):
    return b"".join(canonical(row) + b"\n" for row in rows)


def seal(value, key):
    require(key not in value, f"Value already carries {key}")
    return {**value, key: fingerprint(value)}


def check_seal(value, key, label):
    require(isinstance(value, dict) and value.get(key) == fingerprint({k: v for k, v in value.items() if k != key}),
            f"Self hash changed: {label}")
    return value


def safe_path(root, relative):
    """A path below ``root`` with no absolute part, no '..' and no symlink on the way."""
    relative = Path(relative)
    require(not relative.is_absolute() and ".." not in relative.parts and relative.parts, f"Unsafe path: {relative}")
    path = Path(root)
    require(not path.is_symlink(), f"Symlinked root: {path}")
    for part in relative.parts:
        path = path / part
        require(not path.is_symlink(), f"Symlink in artifact path: {path}")
    return path


def write_once(path, data):
    path = Path(path)
    require(not path.is_symlink(), f"Symlink output: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    return sha256_bytes(data)


def write_json_once(path, value):
    return write_once(path, json_bytes(value))


def read_json_file(path, label=None):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), f"Missing artifact: {label or path}")
    return json.loads(path.read_bytes())


def read_jsonl_file(path, label=None):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), f"Missing artifact: {label or path}")
    rows = []
    for number, line in enumerate(path.read_bytes().split(b"\n"), 1):
        if line.strip():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise MatrixError(f"Invalid JSONL {path}:{number}") from exc
    return rows


def tree_hashes(root):
    """Relative path -> SHA-256 of every regular file below ``root``; symlinks are refused."""
    root = Path(root)
    result = {}
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink(), f"Symlink inside artifact tree: {path}")
        if path.is_file():
            result[str(path.relative_to(root))] = sha256_file(path)
    return result


def normal(path):
    """Absolute path with '..' collapsed lexically (symlinks are refused separately)."""
    return Path(os.path.abspath(os.path.expanduser(str(path))))


def _within(path, root):
    return path == root or root in path.parents


def check_output_location(output, inputs):
    """The output must be new evidence space: no overlap with this checkout or any input, lexically or after
    resolving symlinked ancestors."""
    output = normal(output)
    require(not output.is_symlink(), "Output directory cannot be a symlink")
    resolved = Path(os.path.realpath(output))
    for root in [PROJECT, *[normal(p) for p in inputs]]:
        for left, right in ((output, root), (resolved, Path(os.path.realpath(root)))):
            require(not _within(left, right) and not _within(right, left),
                    f"Use an output directory that overlaps neither the source checkout nor an input: {root}")
    return output


@contextmanager
def output_lock(output, command):
    """Exclusive, OS-released lock on the output directory; the file records its current owner."""
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    path = output / ".cpu-matrix.lock"
    require(not path.is_symlink(), "Symlinked lock file")
    descriptor = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            owner = os.pread(descriptor, 4096, 0).decode("utf-8", "replace").strip()
            raise MatrixError(f"Output directory is locked by another command: {owner or 'unknown owner'}") from exc
        os.ftruncate(descriptor, 0)
        os.pwrite(descriptor, (json.dumps({"pid": os.getpid(), "host": socket.gethostname(), "command": command,
                                           "started_at": utc_now()}) + "\n").encode(), 0)
        os.fsync(descriptor)
        yield output
    finally:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_UN)
        finally:
            os.close(descriptor)


@contextmanager
def stage_directory(output, name):
    """All-or-nothing stage: files are written into a private staging directory that is renamed on success.

    On any failure the staging directory is renamed to ``<name>.failed-<utc>-<pid>`` with ``_FAILED.json`` and
    kept as evidence; nothing is deleted or overwritten.
    """
    output = Path(output)
    final = output / name
    require(not final.exists() and not final.is_symlink(), f"Stage output already exists: {final}")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    staging = output / f".{name}.staging-{stamp}-{os.getpid()}"
    staging.mkdir()
    try:
        yield staging
        require(not final.exists() and not final.is_symlink(), f"Stage output appeared concurrently: {final}")
        os.rename(staging, final)
    except BaseException as exc:
        failed = output / f"{name}.failed-{stamp}-{os.getpid()}"
        if staging.exists():
            os.rename(staging, failed)
            try:
                write_json_once(failed / "_FAILED.json", {"stage": name, "error": f"{type(exc).__name__}: {exc}",
                                                          "failed_at": utc_now(), "pid": os.getpid()})
            except OSError:
                pass
        raise
