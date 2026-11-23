"""Prepare stage: pinned sources, strict two-field parsing, nested training selection and leakage audit.

Selection reads fitting labels from the pinned prepared ``data/fit_gold.json`` files only. From the accepted
direct-matrix ZIP it reads the unlabeled ``data/formal/*.jsonl`` members. No ``sealed/`` member and no prepared
``sealed/holdout_gold.json`` is opened here.
"""
from __future__ import annotations

from collections import Counter
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import zipfile

from ..common import fingerprint
from ..v3.data import normalized
from .protocol import (BUDGETS, DATASETS, FIELDS, FORBIDDEN_INPUT_FIELDS, LABELS, PROTOCOL_ID, RANK_NAMESPACE, SEED,
                       STRATA, TASK_DATASETS, TASKS, MatrixError, check_seal, json_bytes, jsonl_bytes, load_protocol,
                       quotas, read_json_file, read_jsonl_file, require, safe_path, seal, sha256_bytes, sha256_file,
                       write_once)

PREPARED_FILES = ("protocol.json", "training-squad.jsonl", "training-anli.jsonl",
                  *(f"evaluation-{dataset}.jsonl" for dataset in DATASETS))
TRAINING_KEYS = {"sample_id", "group_id", "original_split", "round", "label", "stratum", "rank", "budgets",
                 "field_a", "field_b", "first_text_hash", "input_hash"}
EVALUATION_KEYS = {"sample_id", "group_id", "round", "field_a", "field_b", "first_text_hash", "input_hash"}
AUDIT_KEYS = ("sample_id", "group_id", "first_text_hash", "input_hash")


def _sha_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _jsonl(data):
    return [json.loads(line) for line in data.split(b"\n") if line.strip()]


def _read_pinned(root, relative, expected):
    path = safe_path(root, relative)
    require(path.is_file(), f"Missing pinned source: {path}")
    data = path.read_bytes()
    require(sha256_bytes(data) == expected, f"Source differs from its protocol SHA-256 pin: {path}")
    return data


def verify_v2_fit(directory):
    """The frozen V2 fitting verifier (inputs and fit_gold only; sealed holdout gold is never opened)."""
    from ..v2 import data_v2
    try:
        return data_v2.verify_fit(Path(directory))["manifest_hash"]
    except (ValueError, KeyError) as exc:
        raise MatrixError(f"Frozen V2 fitting verifier rejected {directory}: {exc}") from exc


def verify_v3_fit(directory):
    """The frozen V3 fitting verifier (inputs and fit_gold only; sealed holdout gold is never opened)."""
    from ..v3 import data as v3_data
    try:
        return v3_data.verify_fit(Path(directory))["manifest_hash"]
    except (ValueError, KeyError) as exc:
        raise MatrixError(f"Frozen V3 fitting verifier rejected {directory}: {exc}") from exc


def open_bundle(path, spec):
    """Hash the whole archive in memory, then open those same bytes; member names must be safe and unique."""
    path = Path(path).expanduser().absolute()
    require(path.is_file() and not path.is_symlink(), f"Missing or symlinked matrix bundle: {path}")
    data = path.read_bytes()
    require(len(data) == spec["bytes"] and sha256_bytes(data) == spec["sha256"],
            "Matrix bundle differs from its pinned SHA-256/size")
    archive = zipfile.ZipFile(io.BytesIO(data))
    names = archive.namelist()
    require(len(names) == len(set(names)), "Matrix bundle has duplicate members")
    for name in names:
        parts = PurePosixPath(name).parts
        require(not name.startswith("/") and ".." not in parts and parts, f"Unsafe matrix bundle member: {name}")
    return archive


def read_member(archive, name):
    """The single place bundle members are read (tests watch it for sealed reads)."""
    require(name in set(archive.namelist()), f"Matrix bundle member missing: {name}")
    return archive.read(name)


def parse_fields(row, task):
    """Strict split of the rendered state into field_a/field_b, verified against the saved identities."""
    spec = FIELDS[task]
    state, sid = row.get("state"), row.get("sample_id")
    require(isinstance(state, str) and state.startswith(spec["prefix"]), f"{sid}: state lacks the {task} prefix")
    body = state[len(spec["prefix"]):]
    require(body.count(spec["delimiter"]) == 1, f"{sid}: field delimiter must occur exactly once")
    first, second = body.split(spec["delimiter"])
    require(first.strip() and second.strip(), f"{sid}: empty {task} field")
    require(spec["prefix"] + first + spec["delimiter"] + second == state, f"{sid}: fields do not rebuild the state")
    first_hash = _sha_text(normalized(first))
    input_hash = _sha_text(normalized(first) + "\0" + normalized(second))
    require(row.get(spec["first_text_hash"]) == first_hash and row.get("input_hash") == input_hash,
            f"{sid}: parsed fields do not reproduce the saved text/input hashes")
    if task == "anli":
        require(row.get("group_id") == "anli:premise:" + first_hash, f"{sid}: premise group differs from its text")
    else:
        require(isinstance(row.get("group_id"), str) and row["group_id"].startswith("squad:article:"),
                f"{sid}: SQuAD article group missing")
    return first, second, first_hash, input_hash


def _check_input_row(row, task):
    sid = row.get("sample_id")
    require(isinstance(sid, str) and sid.startswith(task + ":"), f"Invalid {task} sample ID: {sid!r}")
    require(row.get("task") == task and list(row.get("labels", [])) == list(LABELS[task]),
            f"{sid}: task or label order differs")
    require(not set(row) & set(FORBIDDEN_INPUT_FIELDS), f"{sid}: input row carries a gold-like field")


def _pool(rows, fit_gold, task, spec):
    selected = [r for r in rows if r.get("task") == task and r.get("split") in spec["selector"]["split"]]
    require(len(selected) == spec["rows"], f"{task} pool has {len(selected)} rows, protocol pins {spec['rows']}")
    ids = [r["sample_id"] for r in selected]
    require(len(set(ids)) == len(ids), f"Duplicate {task} pool sample ID")
    require(fingerprint(sorted(ids)) == spec["ids_fingerprint"], f"{task} pool membership differs from its pin")
    result, inputs = [], set()
    for row in selected:
        _check_input_row(row, task)
        sid = row["sample_id"]
        require(row.get("source_split") == spec["source_split"], f"{sid}: pool row is not official train")
        label = fit_gold.get(sid)
        require(label in LABELS[task], f"{sid}: missing or invalid fitting label")
        first, second, first_hash, input_hash = parse_fields(row, task)
        require(input_hash not in inputs, f"{sid}: duplicate normalized input inside the {task} pool")
        inputs.add(input_hash)
        stratum = label if task == "squad" else f"{row.get('round')}/{label}"
        require(stratum in STRATA[task], f"{sid}: unknown stratum {stratum}")
        result.append({"sample_id": sid, "group_id": row["group_id"], "original_split": row["split"],
                       "round": row.get("round") if task == "anli" else None, "label": label, "stratum": stratum,
                       "field_a": first, "field_b": second, "first_text_hash": first_hash, "input_hash": input_hash})
    role_key = (lambda r: f"{r['original_split']}/{r['label']}") if task == "squad" else (lambda r: r["stratum"])
    require(dict(Counter(map(role_key, result))) == spec["role_label_counts"],
            f"{task} pool role/label counts differ from the protocol (no silent pool change)")
    require(len({r["group_id"] for r in result}) == spec["groups"], f"{task} pool group count differs")
    return result


def _evaluation(archive, dataset, spec, task):
    data = read_member(archive, spec["member"])
    require(sha256_bytes(data) == spec["member_sha256"], f"{dataset} formal inputs differ from their pin")
    rows = _jsonl(data)
    ids = [r.get("sample_id") for r in rows]
    require(len(rows) == spec["count"] and len(set(ids)) == len(ids), f"{dataset}: count or unique IDs differ")
    require(fingerprint(sorted(ids)) == spec["ids_fingerprint"]
            and fingerprint(sorted(rows, key=lambda r: r["sample_id"])) == spec["rows_fingerprint"],
            f"{dataset}: formal inputs differ from the accepted matrix pins")
    parsed = []
    for row in rows:
        _check_input_row(row, task)
        first, second, first_hash, input_hash = parse_fields(row, task)
        require(task != "anli" or row.get("round") in ("R1", "R2", "R3"), f"{row['sample_id']}: ANLI round missing")
        parsed.append({"sample_id": row["sample_id"], "group_id": row["group_id"],
                       "round": row.get("round") if task == "anli" else None, "field_a": first, "field_b": second,
                       "first_text_hash": first_hash, "input_hash": input_hash})
    require(len({r["group_id"] for r in parsed}) == spec["groups"], f"{dataset}: cluster count differs from its pin")
    require(len({r["input_hash"] for r in parsed}) == len(parsed), f"{dataset}: duplicate normalized input")
    return rows, parsed


def overlaps(left, right):
    return {key: len({r[key] for r in left} & {r[key] for r in right}) for key in AUDIT_KEYS}


def rank_key(task, sample_id):
    return hashlib.sha256(f"{SEED}|{RANK_NAMESPACE}|{task}|{sample_id}".encode("utf-8")).hexdigest(), sample_id


def select(pool, task):
    """Nested deterministic budgets: per-stratum prefixes of one hash order, then ascending sample_id."""
    by_stratum = {stratum: [] for stratum in STRATA[task]}
    for row in pool:
        require(row["stratum"] in by_stratum, f"Unknown stratum {row['stratum']}")
        by_stratum[row["stratum"]].append(row)
    for stratum in by_stratum:
        by_stratum[stratum].sort(key=lambda r: rank_key(task, r["sample_id"]))
    selections = {}
    for budget in BUDGETS:
        chosen = []
        for stratum, quota in zip(STRATA[task], quotas(task, budget)):
            candidates = by_stratum[stratum]
            require(len(candidates) >= quota, f"Insufficient {task} stratum {stratum}: {len(candidates)} < {quota}")
            chosen.extend(candidates[:quota])
        selections[budget] = sorted(chosen, key=lambda r: r["sample_id"])
        require(len(selections[budget]) == budget, f"{task} selection size differs from {budget}")
    small, large = ({r["sample_id"] for r in selections[b]} for b in BUDGETS)
    require(small < large, f"{task} budget-{BUDGETS[0]} selection is not a strict subset of budget-{BUDGETS[1]}")
    return selections


def _selection_summary(rows, task):
    summary = {"count": len(rows), "ids_fingerprint": fingerprint(sorted(r["sample_id"] for r in rows)),
               "label_counts": dict(sorted(Counter(r["label"] for r in rows).items())),
               "stratum_counts": [sum(r["stratum"] == s for r in rows) for s in STRATA[task]],
               "groups": len({r["group_id"] for r in rows}),
               "original_split_counts": dict(sorted(Counter(r["original_split"] for r in rows).items()))}
    if task == "anli":
        summary["round_counts"] = dict(sorted(Counter(r["round"] for r in rows).items()))
    return summary


def build(protocol, v2_dir, v3_dir, bundle_path):
    """Everything the prepare stage writes, in memory; raises on any identity, parse or leakage failure."""
    sources = protocol["sources"]
    v2_files = {name: _read_pinned(v2_dir, name, sha) for name, sha in sources["v2_prepared"]["files"].items()}
    v3_files = {name: _read_pinned(v3_dir, name, sha) for name, sha in sources["v3_prepared"]["files"].items()}
    verifiers = {"v2_fit_manifest_hash": verify_v2_fit(v2_dir), "v3_fit_manifest_hash": verify_v3_fit(v3_dir)}
    v2_rows, v3_rows = _jsonl(v2_files["data/examples.jsonl"]), _jsonl(v3_files["data/examples.jsonl"])
    gold = {"squad": json.loads(v2_files["data/fit_gold.json"]), "anli": json.loads(v3_files["data/fit_gold.json"])}
    source_rows = {"v2_prepared": v2_rows, "v3_prepared": v3_rows}
    pools = {task: _pool(source_rows[protocol["pools"][task]["source"]], gold[task], task, protocol["pools"][task])
             for task in TASKS}
    with open_bundle(bundle_path, sources["matrix_bundle"]) as archive:
        formal, evaluation = {}, {}
        for dataset in DATASETS:
            task = next(t for t in TASKS if dataset in TASK_DATASETS[t])
            formal[dataset], evaluation[dataset] = _evaluation(archive, dataset, protocol["evaluation_sets"][dataset], task)
    cross = {}
    for dataset in DATASETS:
        check = protocol["evaluation_sets"][dataset]["cross_check"]
        if check is None:
            cross[dataset] = None
            continue
        selector = check["selector"]
        original = [r for r in source_rows[check["source"]] if all(r.get(k) == v for k, v in selector.items())]
        require(sorted(original, key=lambda r: r["sample_id"]) == sorted(formal[dataset], key=lambda r: r["sample_id"]),
                f"{dataset}: formal inputs differ from the pinned prepared {check['source']} rows")
        cross[dataset] = f"equal to {check['source']} {selector['task']}/{selector['split']} rows"
    leakage = {}
    for task in TASKS:
        for dataset in TASK_DATASETS[task]:
            leakage[f"{task}_pool_vs_{dataset}"] = overlaps(pools[task], evaluation[dataset])
    leakage["squad1_vs_squad2"] = overlaps(evaluation["squad1"], evaluation["squad2"])
    for name, counts in leakage.items():
        require(not any(counts.values()), f"Training/evaluation identity overlap {name}: {counts}; nothing is dropped")
    selections, training = {}, {}
    for task in TASKS:
        chosen = select(pools[task], task)
        small = {r["sample_id"] for r in chosen[BUDGETS[0]]}
        training[task] = [{**row, "rank": rank_key(task, row["sample_id"])[0],
                           "budgets": [b for b in BUDGETS if b == BUDGETS[-1] or row["sample_id"] in small]}
                          for row in chosen[BUDGETS[-1]]]
        selections[task] = {str(b): _selection_summary(chosen[b], task) for b in BUDGETS}
        for budget in BUDGETS:
            require(selections[task][str(budget)]["ids_fingerprint"]
                    == protocol["selection"]["expected_ids_fingerprints"][task][str(budget)],
                    f"{task} budget-{budget} selection differs from its protocol fingerprint")
    payloads = {f"training-{task}.jsonl": jsonl_bytes(training[task]) for task in TASKS}
    payloads.update({f"evaluation-{dataset}.jsonl": jsonl_bytes(evaluation[dataset]) for dataset in DATASETS})
    summary = {
        "pools": {task: {"rows": len(pools[task]), "groups": len({r["group_id"] for r in pools[task]}),
                         "ids_fingerprint": fingerprint(sorted(r["sample_id"] for r in pools[task])),
                         "role_label_counts": protocol["pools"][task]["role_label_counts"]} for task in TASKS},
        "selection": selections,
        "evaluation": {dataset: {"count": len(evaluation[dataset]),
                                 "groups": len({r["group_id"] for r in evaluation[dataset]}),
                                 "ids_fingerprint": protocol["evaluation_sets"][dataset]["ids_fingerprint"],
                                 "member_sha256": protocol["evaluation_sets"][dataset]["member_sha256"],
                                 "cross_check": cross[dataset]} for dataset in DATASETS},
        "leakage_audit": leakage, "legacy_verifiers": verifiers,
    }
    return payloads, summary


def prepare(output, protocol, protocol_identity, protocol_bytes, inputs, identities, run_record):
    """Write ``prepared/``: protocol copy, training/evaluation rows, a sealed deterministic manifest and run.json."""
    from .protocol import stage_directory
    payloads, summary = build(protocol, inputs["v2_dir"], inputs["v3_dir"], inputs["matrix_bundle"])
    payloads["protocol.json"] = protocol_bytes
    with stage_directory(output, "prepared") as staging:
        files = {name: write_once(staging / name, payloads[name]) for name in PREPARED_FILES}
        manifest = seal({"schema_version": 1, "protocol": PROTOCOL_ID, "protocol_identity": protocol_identity,
                         "inputs": inputs, **identities, **summary, "files": files, "test_gold_opened": False,
                         "boundary": "Fitting labels come from the pinned prepared fit_gold.json files; evaluation "
                                     "inputs are the unlabeled formal members of the accepted matrix ZIP."},
                        "manifest_hash")
        write_once(staging / "manifest.json", json_bytes(manifest))
        write_once(staging / "run.json", json_bytes(run_record()))
    return manifest


def load_prepared(output):
    """Verify ``prepared/`` against its sealed manifest and the protocol file it was built from."""
    root = safe_path(output, "prepared")
    manifest = check_seal(read_json_file(root / "manifest.json", "prepared/manifest.json"), "manifest_hash",
                          "prepared manifest")
    require(manifest.get("protocol") == PROTOCOL_ID and set(manifest.get("files", {})) == set(PREPARED_FILES),
            "Prepared manifest inventory differs")
    present = {p.name for p in root.iterdir()}
    require(present == set(PREPARED_FILES) | {"manifest.json", "run.json"}, f"Unexpected prepared files: {sorted(present)}")
    for name, sha in manifest["files"].items():
        require(sha256_file(safe_path(root, name)) == sha, f"Prepared artifact changed: {name}")
    identity = manifest["protocol_identity"]
    require(manifest["files"]["protocol.json"] == identity["sha256"], "Prepared protocol copy differs from its identity")
    protocol, current = load_protocol(identity["path"])
    require(current == identity, "Protocol file changed after prepare; start a new output directory")
    training = {task: read_jsonl_file(root / f"training-{task}.jsonl") for task in TASKS}
    evaluation = {dataset: read_jsonl_file(root / f"evaluation-{dataset}.jsonl") for dataset in DATASETS}
    for task in TASKS:
        rows = training[task]
        require(all(set(r) == TRAINING_KEYS and r["label"] in LABELS[task] for r in rows)
                and [r["sample_id"] for r in rows] == sorted(r["sample_id"] for r in rows),
                f"Prepared {task} training rows malformed")
        for budget in BUDGETS:
            chosen = [r["sample_id"] for r in rows if budget in r["budgets"]]
            require(fingerprint(sorted(chosen)) == manifest["selection"][task][str(budget)]["ids_fingerprint"]
                    == protocol["selection"]["expected_ids_fingerprints"][task][str(budget)],
                    f"Prepared {task} budget-{budget} membership differs")
    for dataset in DATASETS:
        rows = evaluation[dataset]
        require(all(set(r) == EVALUATION_KEYS for r in rows) and len(rows) == protocol["evaluation_sets"][dataset]["count"]
                and fingerprint(sorted(r["sample_id"] for r in rows)) == protocol["evaluation_sets"][dataset]["ids_fingerprint"],
                f"Prepared {dataset} evaluation rows malformed or carry labels")
    return {"manifest": manifest, "protocol": protocol, "protocol_identity": identity,
            "training": training, "evaluation": evaluation}


def training_rows(prepared, task, budget):
    require(budget in BUDGETS, f"Unknown budget {budget}")
    return [row for row in prepared["training"][task] if budget in row["budgets"]]
