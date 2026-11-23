#!/usr/bin/env python3
"""Study 4 full text-head refit from the returned embedding supplement (CPU only).

The compact Study 4 bundle accepted on 2026-11-15 omitted the 176 frozen MiniLM
pair-embedding arrays. This entry point verifies the 2026-11-18 supplement, overlays
it on the compact bundle without replacing different bytes, then

1. re-executes the trusted historical code at Git 41dfb75 (fit_suite, score_suite,
   evaluate_suite) in an isolated child on the exact vectors and predictions, and
2. checks saved and replayed results with an independent NumPy implementation
   (softplus objective and gradient, damped Newton solver, exact quota, threshold
   search, metric recount) that imports no project module.

Nothing is re-selected and the protocol is unchanged. Evaluation gold is opened only
after replayed models and scores exist, to recount the frozen metrics. The run does
not regenerate embeddings from model weights. Exit 0: every gate passes; 1: evidence
or reproduction failure; 2: missing prerequisite.
"""
from __future__ import annotations

import os

THREAD_VARIABLES = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                    "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS")
if __name__ == "__main__":
    for _variable in THREAD_VARIABLES:  # BLAS reads these when NumPy loads.
        os.environ[_variable] = "1"

import argparse
import ast
import hashlib
import io
import json
import math
import platform
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile
from pathlib import Path, PurePosixPath

import numpy as np

COMMIT = "41dfb7547698691634fa0e5a4b8f87824436fc8f"
HELPER_COMMIT = "cb817901f35401855cea7bd92cccc8551f46044d"
HELPER_RELATIVE = "scripts/archive_learnability_embeddings.py"
HELPER_SHA256 = "e1c7cf461b79e81e8105aac404862bb622386bcacd25cfe0e81c80452acd2786"
BUNDLE_RELATIVE = "records/bundles/anli-learnability-complete-20261115-08d88006855a.zip"
BUNDLE_SHA256 = "08d88006855aef956bac8722293e24f333afd6cb4249f400dd9393cdf9649874"
BUNDLE_BYTES = 76459118
BUNDLE_MEMBERS = 1457
BUNDLE_MANIFEST_FILES = 1455
FREEZE_SHA256 = "a1b4d4e2b17ce3f57cda7de7d8c1190f21e89601da04ab2b084647b901f6a967"
RESULTS_SHA256 = "27bcca5b43a3064a50f20e567342f7dd3d6403761ae1a6a0fa6fe7ab14d1d15b"
SUPPLEMENT_ARCHIVE = "learnability_embeddings.zip"
SUPPLEMENT_SHA256 = "b1db99604470463184c7ffda38e07e1f0858dd4db6050d9bc9d39e0ec4f687d5"
SUPPLEMENT_BYTES = 130758157
SUPPLEMENT_MEMBERS = 355
SUPPLEMENT_MANIFEST_SHA256 = "111757ba0d78ac3ffa29e56df83ce6206888fe310e81136bb0ca64adb6cead72"
SUPPLEMENT_SCOPE = "Accepted embedding bytes only; full text-head refit has NOT been performed."
PART_LIMIT = 48 * 1024 * 1024
ARRAYS, ROWS, DIMENSION, CHUNK_ROWS, SOURCE_FILES = 176, 22437, 1536, 128, 152
LABELS = ("entailment", "neutral", "contradiction")
FRONT, FALLBACKS, ARMS = "startlux4b", ("qwen9b", "startlux9b"), ("front", "text")
FIT_SIZES, L2_GRID, EVAL_SPLITS = (1800, 6000, 18000), (1.0, 0.1, 0.01), ("eligible_dev", "train_holdout")
# Identical to .validation/budget-return-2026-11-18/claude/tolerance-preregistration.json,
# written before any overlay, replay or comparison existed (canonical SHA-256 db43c035...).
TOLERANCES = {
    "embedding_row_l2_norm_abs": 1e-5,
    "standardization_abs": 1e-10,
    "objective_same_coefficients_abs": 1e-9,
    "gradient_norm_same_coefficients_abs": 1e-9,
    "protocol_gradient_inf_norm": 1e-6,
    "convergence_recompute_slack_abs": 1e-9,
    "score_same_coefficients_abs": 1e-9,
    "threshold_same_coefficients_abs": 1e-9,
    "coefficient_radius_factor": 2.0,
    "rounding_floor_abs": 1e-9,
    "independent_newton_gradient_inf_norm": 1e-10,
    "independent_newton_max_iterations": 100,
}
TOLERANCES_SHA256 = "db43c0357fe600db2f1db643a89db90150ab3f825de49050e4900a95b1979b44"


class ReproductionError(RuntimeError):
    """Evidence differs, is unsafe, or a gate cannot be evaluated."""


class PrerequisiteError(ReproductionError):
    """A required local input or tool is unavailable."""


def require(condition, message):
    if not condition:
        raise ReproductionError(message)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def write_new(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)


def write_json_new(path, value):
    write_new(path, json.dumps(value, ensure_ascii=False, indent=1, sort_keys=True, allow_nan=False).encode() + b"\n")


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


class Gates:
    """Collects every comparison, so one run reports all failures instead of the first."""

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
        return sum(entry["failures"] for entry in self.entries.values())

    def summary(self):
        return {name: {**entry, "status": "PASS" if not entry["failures"] else "FAIL"}
                for name, entry in sorted(self.entries.items())}


def safe_member_name(name):
    pure = PurePosixPath(name) if isinstance(name, str) else None
    require(pure is not None and bool(name) and "\\" not in name and "\x00" not in name and not pure.is_absolute()
            and pure.as_posix() == name and not {"..", "."} & set(pure.parts), f"Unsafe archive member name: {name!r}")
    return name


def safe_join(root, name):
    root, path = Path(root), Path(root)
    for part in PurePosixPath(safe_member_name(name)).parts:
        path = path / part
        require(not path.is_symlink(), f"Symlinked evidence path: {name}")
    require(root in path.parents, f"Member escapes its root: {name}")
    return path


def inspect_zip(path, *, members, max_member_bytes, max_total_bytes):
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
    names = [info.filename for info in infos]
    require(len(infos) == members, f"{Path(path).name}: expected {members} ZIP members, found {len(infos)}")
    require(len(set(names)) == len(names), f"{Path(path).name}: duplicate ZIP member names")
    total = 0
    for info in infos:
        safe_member_name(info.filename)
        require(not info.is_dir() and stat.S_IFMT(info.external_attr >> 16) in (0, stat.S_IFREG),
                f"Non-regular ZIP member: {info.filename}")
        require(not info.flag_bits & 0x1 and info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED),
                f"Encrypted or unexpected ZIP member: {info.filename}")
        require(info.file_size <= max_member_bytes, f"Oversized ZIP member: {info.filename}")
        total += info.file_size
    require(total <= max_total_bytes, f"{Path(path).name}: ZIP expansion exceeds its bound")
    return infos, total


def extract_bundle(zip_path, target):
    """Safely extract the accepted compact bundle and verify its manifest and omitted list."""
    zip_path = Path(zip_path)
    require(zip_path.stat().st_size == BUNDLE_BYTES and sha256_file(zip_path) == BUNDLE_SHA256,
            "Compact bundle differs from the accepted archive")
    infos, total = inspect_zip(zip_path, members=BUNDLE_MEMBERS, max_member_bytes=1 << 30, max_total_bytes=1 << 30)
    target.mkdir(parents=True)
    with zipfile.ZipFile(zip_path) as archive:
        for info in infos:
            destination = safe_join(target, info.filename)
            destination.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as source, destination.open("xb") as sink:
                shutil.copyfileobj(source, sink, 1 << 20)
    manifest = json.loads((target / "BUNDLE_MANIFEST.json").read_bytes())
    metadata = {"BUNDLE_MANIFEST.json", "OMITTED_FEATURES.json"}
    require(len(manifest) == BUNDLE_MANIFEST_FILES and not metadata & set(manifest)
            and set(manifest) | metadata == {info.filename for info in infos}, "Bundle manifest does not cover the ZIP")
    for name, item in manifest.items():
        path = safe_join(target, name)
        require(path.stat().st_size == item["bytes"] and sha256_file(path) == item["sha256"], f"Packaged evidence changed: {name}")
    require(sha256_file(target / "freeze.json") == FREEZE_SHA256, "Bundled freeze differs from the pinned freeze")
    frozen = json.loads((target / "freeze.json").read_bytes())["files"]
    omitted = json.loads((target / "OMITTED_FEATURES.json").read_bytes())
    require(isinstance(omitted, dict) and len(omitted) == ARRAYS
            and all(frozen.get(name) == meta.get("sha256") for name, meta in omitted.items()),
            "Omitted-feature list is not bound to the frozen arrays")
    return {"zip_sha256": BUNDLE_SHA256, "zip_bytes": BUNDLE_BYTES, "members": len(infos),
            "manifest_files_verified": len(manifest), "uncompressed_bytes": total, "omitted_arrays": len(omitted)}, omitted


def copy_supplement(source_dir, target_dir):
    """Copy the returned files byte-exactly; downloaded originals are only read."""
    source_dir = Path(source_dir)
    require(source_dir.is_dir() and not source_dir.is_symlink(), f"Missing supplement directory: {source_dir}")
    inventory = {p.name: {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
                 for p in sorted(source_dir.iterdir()) if p.is_file() and not p.is_symlink() and p.name != ".DS_Store"}
    manifest = json.loads((source_dir / "manifest.json").read_bytes())
    names = ["manifest.json", "capture-receipt.json"] + [part["name"] for part in manifest.get("parts", [])]
    names += ["README.txt"] if "README.txt" in inventory else []
    target_dir.mkdir(parents=True)
    for name in names:
        require(re.fullmatch(r"[A-Za-z0-9_.-]+", name) is not None and name in inventory, f"Missing supplement file: {name}")
        with (source_dir / name).open("rb") as incoming, (target_dir / name).open("xb") as outgoing:
            shutil.copyfileobj(incoming, outgoing, 1 << 20)
        require(sha256_file(target_dir / name) == inventory[name]["sha256"], f"Supplement copy differs: {name}")
    return {"source_inventory": inventory, "copied": names, "not_copied": sorted(set(inventory) - set(names))}


def verify_supplement(directory, joined):
    """Independent check of manifest, receipt, parts, joined archive and every member."""
    directory = Path(directory)
    manifest_bytes = (directory / "manifest.json").read_bytes()
    require(sha256_bytes(manifest_bytes) == SUPPLEMENT_MANIFEST_SHA256, "Supplement manifest SHA-256 differs")
    manifest = json.loads(manifest_bytes)
    require(manifest_bytes == canonical(manifest) + b"\n", "Supplement manifest is not canonical")
    parts = manifest.get("parts")
    require(isinstance(parts, list) and parts, "Supplement manifest lists no parts")
    receipt = json.loads((directory / "capture-receipt.json").read_bytes())
    require(receipt == {"status": "PASS_ARCHIVED_ONLY", "scope": SUPPLEMENT_SCOPE, "freeze_sha256": FREEZE_SHA256,
                        "manifest_sha256": SUPPLEMENT_MANIFEST_SHA256, "array_count": ARRAYS, "parts": len(parts),
                        "full_refit_performed": False}, "Capture receipt differs")
    fields = {"schema_version": 1, "scope": SUPPLEMENT_SCOPE, "accepted_bundle_sha256": BUNDLE_SHA256,
              "freeze_sha256": FREEZE_SHA256, "array_count": ARRAYS, "row_count": ROWS, "dimension": DIMENSION,
              "full_refit_performed": False, "archive": SUPPLEMENT_ARCHIVE, "archive_sha256": SUPPLEMENT_SHA256,
              "archive_bytes": SUPPLEMENT_BYTES, "part_limit_bytes": PART_LIMIT}
    require(set(manifest) == set(fields) | {"parts", "members"} and all(manifest[k] == v for k, v in fields.items()),
            "Supplement manifest identity differs")
    require({p.name for p in directory.glob(SUPPLEMENT_ARCHIVE + ".part*")} == {p.get("name") for p in parts},
            "Unlisted or missing archive parts")
    digest, total = hashlib.sha256(), 0
    with Path(joined).open("xb") as sink:
        for index, part in enumerate(parts, 1):
            name = f"{SUPPLEMENT_ARCHIVE}.part{index:04d}"
            data = (directory / name).read_bytes() if part.get("name") == name else b""
            require(0 < len(data) <= PART_LIMIT and len(data) == part.get("bytes") and sha256_bytes(data) == part.get("sha256"),
                    f"Archive part missing, reordered or changed: {name}")
            digest.update(data)
            sink.write(data)
            total += len(data)
    require(total == SUPPLEMENT_BYTES and digest.hexdigest() == SUPPLEMENT_SHA256, "Joined supplement archive identity differs")
    members = verify_supplement_archive(joined, manifest["members"])
    return {"manifest_sha256": SUPPLEMENT_MANIFEST_SHA256, "parts": len(parts), "receipt_status": receipt["status"], **members}


def verify_supplement_archive(joined, listed=None):
    """Every member of the joined archive against the pinned freeze (and the capture manifest when present)."""
    require(Path(joined).stat().st_size == SUPPLEMENT_BYTES and sha256_file(joined) == SUPPLEMENT_SHA256,
            "Joined supplement archive identity differs")
    infos, uncompressed = inspect_zip(joined, members=SUPPLEMENT_MEMBERS, max_member_bytes=2 << 20, max_total_bytes=512 << 20)
    listed = listed if listed is not None else {info.filename: {"sha256": None, "bytes": info.file_size} for info in infos}
    require(set(listed) == {info.filename for info in infos}, "Supplement members differ from its manifest")
    with zipfile.ZipFile(joined) as archive:
        require(sha256_bytes(archive.read("freeze.json")) == FREEZE_SHA256, "Supplement freeze differs")
        frozen = {k: v for k, v in json.loads(archive.read("freeze.json"))["files"].items() if k.startswith("collection/embeddings/")}
        require(set(listed) == set(frozen) | {"freeze.json"}, "Supplement members differ from the frozen embedding inventory")
        for info in infos:
            data = archive.read(info)
            expected = FREEZE_SHA256 if info.filename == "freeze.json" else frozen[info.filename]
            require(sha256_bytes(data) == expected and listed[info.filename]["sha256"] in (None, expected)
                    and len(data) == listed[info.filename]["bytes"], f"Supplement member differs: {info.filename}")
    arrays = [n for n in listed if re.fullmatch(r"collection/embeddings/chunks/[0-9]{8}/vectors-[0-9]+\.npy", n)]
    require(len(arrays) == ARRAYS and sum(n.endswith("/receipt.json") for n in listed) == ARRAYS, "Supplement array inventory differs")
    return {"archive_sha256": SUPPLEMENT_SHA256, "archive_bytes": SUPPLEMENT_BYTES, "members": len(infos),
            "uncompressed_bytes": uncompressed, "arrays": len(arrays), "freeze_sha256": FREEZE_SHA256}


def overlay_supplement(joined, root, omitted):
    """Add only the declared omitted arrays; every overlapping member must be byte-identical."""
    identical, added = [], []
    with zipfile.ZipFile(joined) as archive:
        for info in sorted(archive.infolist(), key=lambda item: item.filename):
            data, target = archive.read(info), safe_join(root, info.filename)
            if target.exists() or target.is_symlink():
                require(target.is_file() and not target.is_symlink() and target.stat().st_size == len(data)
                        and sha256_file(target) == sha256_bytes(data), f"Supplement would replace different bytes: {info.filename}")
                identical.append(info.filename)
                continue
            meta = omitted.get(info.filename)
            require(isinstance(meta, dict) and meta.get("sha256") == sha256_bytes(data) and meta.get("bytes") == len(data),
                    f"Supplement adds an undeclared file: {info.filename}")
            write_new(target, data)
            added.append(info.filename)
    require(set(added) == set(omitted), "Supplement does not restore exactly the omitted arrays")
    return {"identical_existing": len(identical), "added": len(added)}


def parse_npy_float32(data, rows, dimension=DIMENSION):
    """Read a pickle-free NPY v1-v3 array that must be little-endian float32 C-order (rows, dimension)."""
    require(len(data) >= 10 and data[:6] == b"\x93NUMPY" and data[6] in (1, 2, 3), "Not a supported NPY array")
    offset = 10 if data[6] == 1 else 12
    length = int.from_bytes(data[8:offset], "little")
    require(length <= 4096 and len(data) >= offset + length, "Invalid NPY header length")
    try:
        header = ast.literal_eval(data[offset:offset + length].decode("latin1"))
    except (ValueError, SyntaxError) as exc:
        raise ReproductionError("Unreadable NPY header") from exc
    require(isinstance(header, dict) and set(header) == {"descr", "fortran_order", "shape"}, "Unexpected NPY header")
    require(header["descr"] == "<f4" and header["fortran_order"] is False and header["shape"] == (rows, dimension),
            f"Embedding dtype/order/shape differs: {header}")
    body = memoryview(data)[offset + length:]
    require(len(body) == rows * dimension * 4, "Embedding data length differs from its shape")
    matrix = np.frombuffer(body, dtype="<f4").reshape(rows, dimension)
    require(bool(np.isfinite(matrix).all()), "Embedding contains non-finite values")
    return matrix


def check_array_bytes(data, expected_sha256, rows, tolerance):
    require(sha256_bytes(data) == expected_sha256, "Embedding bytes differ from receipt/freeze")
    matrix = parse_npy_float32(data, rows)
    deviation = float(np.max(np.abs(np.linalg.norm(matrix.astype(np.float64), axis=1) - 1.0)))
    require(deviation <= tolerance, f"Embedding rows are not unit-norm (deviation {deviation})")
    return matrix, deviation


def check_receipt(receipt, start, count, identity_hash, order):
    require(receipt.get("start") == start and receipt.get("count") == count and receipt.get("identity_hash") == identity_hash,
            f"Embedding receipt identity differs at row {start}")
    require(receipt.get("ids") == order[start:start + count], f"Embedding row IDs or order differ at row {start}")


def verify_arrays(root, tolerance):
    """Ordered chunk IDs, float32 (n,1536), unit norms; returns IDs in collection order and the stacked vectors."""
    inputs = json.loads((root / "collection/collection/inputs.json").read_bytes())
    order = [row["sample_id"] for row in inputs]
    require(order == [row["sample_id"] for row in read_jsonl(root / "data/examples.jsonl")], "Collection order differs from prepared examples")
    require(len(order) == ROWS == len(set(order)), "Input IDs are incomplete or repeated")
    identity = json.loads((root / "collection/embeddings/identity.json").read_bytes())
    identity_hash = sha256_bytes(canonical(identity))
    complete = json.loads((root / "collection/embeddings/complete.json").read_bytes())
    require(complete.get("identity_hash") == identity_hash and complete.get("count") == ROWS
            and complete.get("dimension") == DIMENSION == identity["encoding"]["dimension"], "Embedding completion receipt differs")
    frozen = json.loads((root / "freeze.json").read_bytes())["files"]
    blocks, referenced, worst = [], set(), 0.0
    for start in range(0, ROWS, CHUNK_ROWS):
        count, folder = min(CHUNK_ROWS, ROWS - start), f"collection/embeddings/chunks/{start:08d}"
        receipt = json.loads(safe_join(root, folder + "/receipt.json").read_bytes())
        check_receipt(receipt, start, count, identity_hash, order)
        require(isinstance(receipt.get("vectors"), str) and re.fullmatch(r"vectors-[0-9]+\.npy", receipt["vectors"]), "Unsafe vector name")
        name = f"{folder}/{receipt['vectors']}"
        require(receipt.get("sha256") == frozen.get(name), f"Receipt hash is not the frozen hash: {name}")
        matrix, deviation = check_array_bytes(safe_join(root, name).read_bytes(), frozen[name], count, tolerance)
        blocks.append(matrix)
        referenced.add(name)
        worst = max(worst, deviation)
    present = {str(p.relative_to(root)) for p in (root / "collection/embeddings/chunks").glob("*/*.npy")}
    require(present == referenced, "Unreferenced or missing embedding arrays")
    vectors = np.concatenate(blocks, axis=0)
    return order, vectors, {"arrays": len(blocks), "rows": int(vectors.shape[0]), "dimension": int(vectors.shape[1]),
                            "dtype": "<f4", "c_order": True, "all_finite": True, "max_row_norm_deviation": worst,
                            "identity_sha256": identity_hash, "ids_match_collection_and_prepared_order": True}


def git_bytes(repo, args, limit=64 << 20):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_NO_REPLACE_OBJECTS"] = "1"
    process = subprocess.run(["git", "-C", str(repo), "-c", "core.attributesFile=/dev/null", *args],
                             capture_output=True, timeout=120, env=env)
    require(process.returncode == 0 and len(process.stdout) <= limit, f"git {' '.join(args[:2])} failed")
    return process.stdout


def child_env():
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": os.environ.get("HOME", "/"),
           "LANG": os.environ.get("LANG", "en_US.UTF-8")}
    env.update({name: "1" for name in THREAD_VARIABLES})
    return env


def run_released_helper(repo, supplement_copy, workdir):
    """Run the released cb817901 helper --verify-only --strict on the byte-identical copy."""
    blob = git_bytes(repo, ["show", f"{HELPER_COMMIT}:{HELPER_RELATIVE}"])
    require(sha256_bytes(blob) == HELPER_SHA256, "Released helper bytes differ")
    helper = Path(workdir) / "archive_learnability_embeddings.py"
    write_new(helper, blob)
    before = sorted(p.name for p in supplement_copy.iterdir())
    process = subprocess.run([sys.executable, "-I", "-B", str(helper), "--verify-only", "--output-dir", str(supplement_copy),
                              "--strict"], cwd=workdir, capture_output=True, timeout=900, env=child_env())
    write_new(Path(workdir) / "stdout.json", process.stdout)
    write_new(Path(workdir) / "stderr.log", process.stderr)
    try:
        result = json.loads(process.stdout)
    except ValueError:
        result = None
    expected = {"status": "PASS_ARCHIVED_ONLY", "array_count": ARRAYS, "full_refit_performed": False, "scope": SUPPLEMENT_SCOPE}
    require(process.returncode == 0 and result == expected and sorted(p.name for p in supplement_copy.iterdir()) == before,
            "Released helper verification did not pass")
    return {"commit": HELPER_COMMIT, "sha256": HELPER_SHA256, "returncode": 0, "stdout": result, "copy_unchanged": True}


def export_pinned_source(repo, target, source_files):
    data = git_bytes(repo, ["archive", "--format=tar", COMMIT, "--", "decision_study", "scripts", "configs"])
    files = set()
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as archive:
        require(archive.pax_headers.get("comment") == COMMIT, "Git archive commit identity differs")
        for member in archive:
            if member.isdir():
                continue
            require(member.isfile() and safe_member_name(member.name) not in files, f"Unexpected source entry: {member.name}")
            files.add(member.name)
            write_new(safe_join(target, member.name), archive.extractfile(member).read())
    require(len(source_files) == SOURCE_FILES and files == set(source_files) | {"scripts/README.md"}, "Pinned source inventory differs")
    for name, expected in source_files.items():
        require(sha256_file(target / name) == expected, f"Pinned source bytes differ: {name}")
    return {"commit": COMMIT, "files_verified": len(source_files)}


REPLAY_BOOTSTRAP = r'''
import json, os, pathlib, platform, sys, time
pinned, overlay, out = (pathlib.Path(x).resolve() for x in sys.argv[1:4])
sys.path.insert(0, str(pinned))
import numpy as np
from decision_study.common import canonical
from decision_study.learnability import collection, modeling, study
for name, module in tuple(sys.modules.items()):
    if name == "decision_study" or name.startswith("decision_study."):
        origin = getattr(module, "__file__", None)
        if origin is None or not pathlib.Path(origin).resolve().is_relative_to(pinned):
            raise RuntimeError("Refusing non-pinned project import: " + name)
def emit(name, value):
    with (out / name).open("xb") as stream:
        stream.write(canonical(value) + b"\n")
timing, t = {}, time.perf_counter()
study.verify_freeze(overlay)  # full frozen inventory: the 176 arrays must now be present
study.verify_fitting(overlay)
_, prepared = study.context(overlay)
predictions = study.prediction_maps(overlay, offline=True)
ids, vectors = collection.embeddings(study.path(overlay, "collection"), offline=True)
timing["verify_and_load_seconds"] = time.perf_counter() - t
rows, features = prepared["examples"], dict(zip(ids, vectors))
fallbacks = {r: predictions[r] for r in modeling.FALLBACKS}
t = time.perf_counter()
models = modeling.fit_suite([r for r in rows if r["split"] == "fitting"], [r for r in rows if r["split"] == "selection"],
                            predictions["startlux4b"], fallbacks, prepared["fit_gold"], features, prepared["fit_ids_by_size"])
timing["fit_suite_seconds"] = time.perf_counter() - t
emit("models.json", models)
scores, t = {}, time.perf_counter()
for split in study.EVAL_SPLITS:
    scores[split] = modeling.score_suite(models, [r for r in rows if r["split"] == split], predictions["startlux4b"], features)
    emit(f"scores-{split}.json", scores[split])
timing["score_suite_seconds"] = time.perf_counter() - t
gold = json.loads((overlay / "sealed/evaluation_gold.json").read_text())  # opened only after replayed scores exist
results, t = {}, time.perf_counter()
for split in study.EVAL_SPLITS:
    part = [r for r in rows if r["split"] == split]
    results[split] = modeling.evaluate_suite(scores[split], part, predictions["startlux4b"], fallbacks,
                                             {r["sample_id"]: gold[r["sample_id"]] for r in part})
timing["evaluate_suite_seconds"] = time.perf_counter() - t
emit("results.json", results)
config = np.show_config(mode="dicts")
emit("environment.json", {"python": sys.version, "executable": sys.executable, "platform": platform.platform(),
     "machine": platform.machine(), "numpy": np.__version__, "blas": config.get("Build Dependencies", {}).get("blas", {}).get("name"),
     "lapack": config.get("Build Dependencies", {}).get("lapack", {}).get("name"), "simd": config.get("SIMD Extensions"),
     "threads": {k: os.environ.get(k) for k in sorted(os.environ) if k.endswith("_THREADS")},
     "modules": sorted(n for n in sys.modules if n.startswith("decision_study")), "timing": timing,
     "verify_freeze": "PASS_FULL_INVENTORY_NO_OMISSIONS"})
print(json.dumps({"status": "REPLAYED", "timing": timing}))
'''


def run_pinned_replay(python, pinned, overlay, out):
    out.mkdir(parents=True)
    process = subprocess.run([str(python), "-I", "-B", "-c", REPLAY_BOOTSTRAP, str(pinned), str(overlay), str(out)],
                             cwd=pinned.parent, capture_output=True, timeout=3600, env=child_env())
    write_new(out / "stdout.log", process.stdout)
    write_new(out / "stderr.log", process.stderr)
    require(process.returncode == 0, f"Pinned replay exited {process.returncode}; see {out / 'stderr.log'}")
    return json.loads(process.stdout.decode().strip().splitlines()[-1])


# ---- Independent implementation: no project imports below this line. ----
def softplus(t):
    return np.maximum(t, 0.0) + np.log1p(np.exp(-np.abs(t)))


def probability(z):
    return 0.5 * (1.0 + np.tanh(0.5 * z))


def penalized_logistic(beta, xs, y, l2):
    """Mean binary cross entropy + l2/2 * squared slopes, unpenalized intercept (softplus/tanh form)."""
    z = xs @ beta[1:] + beta[0]
    value = float(np.where(y > 0.5, softplus(-z), softplus(z)).mean() + 0.5 * l2 * np.dot(beta[1:], beta[1:]))
    residual = probability(z) - y
    gradient = np.empty_like(beta)
    gradient[0] = residual.mean()
    gradient[1:] = (residual @ xs) / len(y) + l2 * beta[1:]
    return value, gradient, z


def penalized_hessian(xs, z, l2):
    p = probability(z)
    w = p * (1.0 - p)
    weighted = xs * np.sqrt(w)[:, None]
    d = xs.shape[1]
    h = np.empty((d + 1, d + 1))
    h[1:, 1:] = weighted.T @ weighted / len(z)
    h[0, 0] = w.sum() / len(z)
    h[0, 1:] = h[1:, 0] = (w @ xs) / len(z)
    h[np.arange(1, d + 1), np.arange(1, d + 1)] += l2
    return h


def newton_solve(xs, y, l2, tolerance, max_iterations):
    """Damped Newton with exact Hessian; returns (beta, info) certified by the gradient norm."""
    mean = float(y.mean())
    require(0.0 < mean < 1.0, "Constant target has no logistic solve")
    beta = np.zeros(xs.shape[1] + 1)
    beta[0] = math.log(mean / (1.0 - mean))
    value, gradient, z = penalized_logistic(beta, xs, y, l2)
    for iteration in range(max_iterations + 1):
        norm = float(np.max(np.abs(gradient)))
        if norm <= tolerance:
            return beta, {"iterations": iteration, "objective": value, "gradient_inf_norm": norm, "z": z}
        require(iteration < max_iterations, "Independent Newton solver exceeded its iteration budget")
        step = np.linalg.solve(penalized_hessian(xs, z, l2), -gradient)
        slope, t = float(gradient @ step), 1.0
        require(slope < 0 and math.isfinite(slope), "Newton direction is not a descent direction")
        if -slope <= 1e-14 * max(1.0, abs(value)):
            # Predicted decrease is below the objective's float resolution, so Armijo cannot measure progress;
            # accept the full Newton step only if it shrinks the gradient.
            trial = beta + step
            trial_value, trial_gradient, trial_z = penalized_logistic(trial, xs, y, l2)
            require(float(np.max(np.abs(trial_gradient))) < norm, "Independent Newton solver stalled at the float floor")
            beta, value, gradient, z = trial, trial_value, trial_gradient, trial_z
            continue
        while True:
            trial = beta + t * step
            trial_value, trial_gradient, trial_z = penalized_logistic(trial, xs, y, l2)
            if trial_value <= value + 1e-4 * t * slope:
                break
            t *= 0.5
            if t < 1e-10:  # objective flat to machine precision: accept the full step only if the gradient shrinks
                trial = beta + step
                trial_value, trial_gradient, trial_z = penalized_logistic(trial, xs, y, l2)
                require(float(np.max(np.abs(trial_gradient))) < norm, "Independent Newton solver stalled")
                break
        beta, value, gradient, z = trial, trial_value, trial_gradient, trial_z


def head_probability(head, x):
    if head["kind"] == "constant":
        return np.full(len(x), float(head["probability"]))
    mean, scale = np.asarray(head["mean"], dtype=float), np.asarray(head["scale"], dtype=float)
    beta = np.asarray(head["coefficients"], dtype=float)
    require(head["kind"] == "logistic" and beta.shape == (x.shape[1] + 1,) and mean.shape == scale.shape == (x.shape[1],),
            "Head feature identity differs")
    return probability(((x - mean) / scale) @ beta[1:] + beta[0])


def quota_mask(scores, ids, forced=None):
    """floor(N/10) routing: forced first, then highest score, ties by sample ID."""
    n = len(ids)
    forced = np.zeros(n, dtype=bool) if forced is None else np.asarray(forced, dtype=bool)
    k = n // 10
    require(int(forced.sum()) <= k, "Forced failures exceed the quota")
    chosen = forced.copy()
    free = sorted((i for i in range(n) if not forced[i]), key=lambda i: (-float(scores[i]), ids[i]))
    chosen[free[:k - int(forced.sum())]] = True
    return chosen


def best_threshold(gain, front_correct, back_correct, forced=None):
    """Selection-only cutoff: positive gains, <= N/10 deferrals, strict improvement keeps fewer deferrals."""
    forced = np.zeros(len(gain), dtype=bool) if forced is None else np.asarray(forced, dtype=bool)
    benefit = back_correct.astype(int) - front_correct.astype(int)
    best = {"threshold": None, "net_correct": int(benefit[forced].sum()), "deferred": int(forced.sum())}
    for value in np.unique(gain[gain > 0])[::-1]:
        mask = forced | (gain >= value)
        if int(mask.sum()) > len(gain) // 10:
            break  # masks only grow as the cutoff falls
        if int(benefit[mask].sum()) > best["net_correct"]:
            best = {"threshold": float(value), "net_correct": int(benefit[mask].sum()), "deferred": int(mask.sum())}
    return best


def outcome_counts(front_correct, back_correct, mask):
    final = np.where(mask, back_correct, front_correct)
    rescues = int(np.sum(mask & ~front_correct & back_correct))
    harms = int(np.sum(mask & front_correct & ~back_correct))
    n, correct, deferred = len(final), int(final.sum()), int(mask.sum())
    return {"n": n, "correct": correct, "accuracy": correct / n, "deferred": deferred, "defer_fraction": deferred / n,
            "rescues": rescues, "harms": harms, "net_correct_vs_front": rescues - harms}


def load_predictions(root, order):
    """Chunk-hash-bound predictions in collection order; the front row must agree with its raw response."""
    position, result = {sid: i for i, sid in enumerate(order)}, {}
    for role in (FRONT, *FALLBACKS):
        mapped = {}
        for receipt_path in sorted((root / "collection/collection/attempts" / role).glob("*/chunks/*/receipt.json")):
            receipt = json.loads(receipt_path.read_bytes())
            data = receipt_path.with_name("rows.json").read_bytes()
            require(sha256_bytes(data) == receipt.get("rows_sha256"), f"Prediction chunk differs: {receipt_path}")
            rows = json.loads(data)
            require(len(rows) == receipt.get("count"), f"Prediction chunk count differs: {receipt_path}")
            for offset, row in enumerate(rows):
                sid = row.get("sample_id")
                require(position.get(sid) == receipt["start"] + offset and sid not in mapped, f"{role} prediction order differs: {sid}")
                require(row.get("status") == "ok" and row.get("prediction") in LABELS, f"{role} prediction invalid: {sid}")
                if role == FRONT:
                    decision = row["raw_response"]["answers"]["decision"]
                    require(decision["choice"] == row["prediction"] and decision["probabilities"] == row["probabilities"],
                            f"Front prediction differs from raw response: {sid}")
                mapped[sid] = {"prediction": row["prediction"], "probabilities": row.get("probabilities")}
        require(set(mapped) == set(order), f"{role} predictions are incomplete")
        result[role] = mapped
    return result


def front_features(examples, front):
    """Seven fixed features: three probabilities, predicted-label one-hot, log1p(state characters)."""
    matrix = np.zeros((len(examples), 7))
    for i, example in enumerate(examples):
        row = front[example["sample_id"]]
        p = [row["probabilities"][label] for label in LABELS]
        require(all(isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= 1 for v in p)
                and abs(sum(p) - 1) <= 1e-6, f"Invalid front probabilities: {example['sample_id']}")
        j = LABELS.index(row["prediction"])
        require(p[j] >= max(p) - 1e-8, f"Front label is not the probability maximum: {example['sample_id']}")
        matrix[i, :3], matrix[i, 3 + j], matrix[i, 6] = p, 1.0, math.log1p(len(example["state"]))
    return matrix


def correct(ids, predictions, gold):
    return np.asarray([predictions[sid]["prediction"] == gold[sid] for sid in ids], dtype=bool)


def certify_heads(label, xs, mean, scale, y, l2, heads, gates):
    """Independent optimality checks for saved/replayed coefficients and a Newton optimum for comparison."""
    tol = TOLERANCES
    detail, points = {"n": int(len(y)), "positives": int(y.sum()), "l2": l2, "dimension": int(xs.shape[1])}, {}
    for name, head in heads.items():
        ok = (head["kind"] == "logistic" and head["n"] == len(y) and head["positives"] == int(y.sum())
              and head["l2"] == l2 and len(head["coefficients"]) == xs.shape[1] + 1)
        gates.check("head_records", ok, f"{label}/{name}: kind/n/positives/l2/dimension")
        stat_diff = max(float(np.max(np.abs(np.asarray(head["mean"]) - mean))), float(np.max(np.abs(np.asarray(head["scale"]) - scale))))
        gates.check("standardization_subset_only", stat_diff <= tol["standardization_abs"], f"{label}/{name}: mean/scale {stat_diff}")
        beta = np.asarray(head["coefficients"], dtype=float)
        value, gradient, _ = penalized_logistic(beta, xs, y, l2)
        norm = float(np.max(np.abs(gradient)))
        gates.check("objective_at_coefficients", abs(value - head["objective"]) <= tol["objective_same_coefficients_abs"],
                    f"{label}/{name}: objective {value} vs {head['objective']}")
        gates.check("gradient_at_coefficients", abs(norm - head["gradient_inf_norm"]) <= tol["gradient_norm_same_coefficients_abs"]
                    and norm <= tol["protocol_gradient_inf_norm"] + tol["convergence_recompute_slack_abs"],
                    f"{label}/{name}: gradient {norm} vs recorded {head['gradient_inf_norm']}")
        points[name] = (beta, value, float(np.linalg.norm(gradient)))
        detail[name] = {"objective_error": abs(value - head["objective"]), "gradient_inf_norm": norm,
                        "recorded_gradient_inf_norm": head["gradient_inf_norm"], "iterations": head["iterations"],
                        "standardization_error": stat_diff}
    try:
        beta_star, info = newton_solve(xs, y, l2, tol["independent_newton_gradient_inf_norm"], tol["independent_newton_max_iterations"])
    except ReproductionError as exc:
        gates.check("independent_newton", False, f"{label}: {exc}")
        return detail, None
    lam = float(np.linalg.eigvalsh(penalized_hessian(xs, info["z"], l2))[0])
    gates.check("independent_newton", lam > 0, f"{label}: Hessian minimum eigenvalue {lam}")
    # |d log w/dz| <= 1 for w = p(1-p), so if every training logit moves at most log 2 from the Newton point, the
    # Hessian on any segment between these endpoints is >= H(beta_star)/2: mu = lambda_min/2 certifies the bounds.
    for name in heads:
        beta = points[name][0]
        shift = float(np.max(np.abs(xs @ beta[1:] + beta[0] - info["z"])))
        gates.check("segment_curvature_guard", shift <= math.log(2), f"{label}/{name}: logit displacement {shift} > log 2")
        detail[name]["max_logit_displacement_from_newton"] = shift
    _, g_star, _ = penalized_logistic(beta_star, xs, y, l2)
    points["newton"] = (beta_star, info["objective"], float(np.linalg.norm(g_star)))
    detail["newton"] = {"iterations": info["iterations"], "gradient_inf_norm": info["gradient_inf_norm"], "lambda_min": lam}
    names = list(heads) + ["newton"]
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            (beta_a, f_a, g_a), (beta_b, f_b, g_b) = points[a], points[b]
            distance = float(np.linalg.norm(beta_a - beta_b))
            radius = tol["coefficient_radius_factor"] * (g_a + g_b) / lam + tol["rounding_floor_abs"]
            gap, bound = abs(f_a - f_b), max(g_a, g_b) ** 2 / lam + tol["rounding_floor_abs"]
            gates.check("coefficient_radius", distance <= radius, f"{label}: {a}-{b} distance {distance} > {radius}")
            gates.check("objective_radius", gap <= bound, f"{label}: {a}-{b} objective gap {gap} > {bound}")
            detail[f"{a}_vs_{b}"] = {"l2_distance": distance, "max_abs_difference": float(np.max(np.abs(beta_a - beta_b))),
                                     "radius_bound": radius, "objective_gap": gap, "objective_bound": bound}
    return detail, beta_star


def locate_head(models, arm, n, index, target, gates, label):
    """Local heads are serialized once per fallback cell; both copies must be identical."""
    if target == FRONT:
        copies = [models["cells"][f"{role}/n{n}/{arm}"]["candidates"][index]["local_head"] for role in FALLBACKS]
        gates.check("duplicate_local_heads_identical", canonical(copies[0]) == canonical(copies[1]), label)
        return copies[0]
    return models["cells"][f"{target}/n{n}/{arm}"]["candidates"][index]["fallback_head"]


def compare_models(saved, replay, gates):
    """Replay structure and every discrete fitting decision must equal the saved record exactly."""
    for key in ("recipe", "fit_ids_sha256", "selection_ids_sha256", "fitting_premises_sha256",
                "selection_premises_sha256", "fit_sizes", "evaluation_gold_used"):
        gates.check("replay_structure", saved[key] == replay[key], f"models.{key}")
    expected = {f"{role}/n{n}/{arm}" for role in FALLBACKS for n in FIT_SIZES for arm in ARMS}
    gates.check("replay_structure", set(saved["cells"]) == set(replay["cells"]) == expected, "cell inventory")
    for key in sorted(expected):
        s, r = saved["cells"][key], replay["cells"][key]
        for field in ("fallback", "fit_size", "arm", "usable_fit_count"):
            gates.check("replay_structure", s[field] == r[field], f"{key}.{field}")
        gates.check("replay_selected_candidate", s["selected_index"] == r["selected_index"], f"{key}: selected index")
        for j, (sc, rc) in enumerate(zip(s["candidates"], r["candidates"])):
            gates.check("replay_structure", sc["l2"] == rc["l2"] == L2_GRID[j], f"{key}[{j}] l2")
            gates.check("replay_candidate_selection_counts", sc["selection"] == rc["selection"], f"{key}[{j}] selection counts")
        st, rt = s["deployment_threshold"], r["deployment_threshold"]
        gates.check("replay_threshold_decision", st["deferred"] == rt["deferred"] and st["net_correct"] == rt["net_correct"]
                    and (st["threshold"] is None) == (rt["threshold"] is None), f"{key}: threshold decision {st} vs {rt}")


def fit_problems(context, saved, replay, gates):
    """All 54 unique head problems; each is solved once and certified for both coefficient sets."""
    position, features, nested, fit_gold = context["position"], context["features"], context["nested"], context["fit_gold"]
    problems, newton = {}, {}
    for arm in ARMS:
        for n in FIT_SIZES:
            ids = nested[str(n)]
            x = features[arm][np.asarray([position[sid] for sid in ids])]
            mean, scale = x.mean(axis=0), x.std(axis=0)
            scale = np.where(scale > 1e-8, scale, 1.0)
            xs = (x - mean) / scale
            targets = {role: correct(ids, context["predictions"][role], fit_gold).astype(float) for role in (FRONT, *FALLBACKS)}
            for j, l2 in enumerate(L2_GRID):
                for target in (FRONT, *FALLBACKS):
                    label = f"{arm}/n{n}/l2={l2}/{target}"
                    heads = {"saved": locate_head(saved, arm, n, j, target, gates, label + "/saved"),
                             "replayed": locate_head(replay, arm, n, j, target, gates, label + "/replayed")}
                    detail, beta_star = certify_heads(label, xs, mean, scale, targets[target], l2, heads, gates)
                    detail["bitwise_equal_record"] = canonical(heads["saved"]) == canonical(heads["replayed"])
                    detail["iterations_equal"] = heads["saved"]["iterations"] == heads["replayed"]["iterations"]
                    problems[(arm, n, l2, target)] = detail
                    if beta_star is not None:
                        newton[label] = beta_star
                    context["log"](f"certified {label}: newton {detail.get('newton')}")
            del x, xs
    return problems, newton


def score_bound(head_s, x, radius_local, radius_fallback):
    """Per-element bound for |gain_replayed - gain_saved| implied by the two coefficient radii."""
    mean, scale = np.asarray(head_s["mean"]), np.asarray(head_s["scale"])
    norms = np.sqrt(1.0 + np.sum(((x - mean) / scale) ** 2, axis=1))
    return 0.25 * norms * (radius_local + radius_fallback) + TOLERANCES["rounding_floor_abs"]


def radius(problems, arm, n, l2, target, gates):
    """Replay-vs-saved coefficient radius; a missing or non-finite certification is a gate failure."""
    value = problems.get((arm, n, l2, target), {}).get("saved_vs_replayed", {}).get("radius_bound")
    ok = isinstance(value, float) and math.isfinite(value) and value >= 0
    gates.check("coefficient_radius_available", ok, f"{arm}/n{n}/l2={l2}/{target}: missing or invalid saved-vs-replayed radius")
    return value if ok else 0.0


def check_selection(context, saved, replay, problems, gates):
    """36 candidate pairs, 12 winners and 12 thresholds from saved heads; replay cutoffs must defer the same rows."""
    sel, sel_ids = context["selection_index"], context["selection_ids"]
    front_ok = correct(sel_ids, context["predictions"][FRONT], context["fit_gold"])
    summary = {}
    for key in sorted(saved["cells"]):
        cell, rcell = saved["cells"][key], replay["cells"][key]
        role, n, arm = cell["fallback"], cell["fit_size"], cell["arm"]
        back_ok = correct(sel_ids, context["predictions"][role], context["fit_gold"])
        x = context["features"][arm][sel]
        for j, candidate in enumerate(cell["candidates"]):
            gain = head_probability(candidate["fallback_head"], x) - head_probability(candidate["local_head"], x)
            counts = outcome_counts(front_ok, back_ok, quota_mask(gain, sel_ids))
            gates.check("selection_counts_independent", counts == candidate["selection"], f"{key}[{j}]: {counts} vs {candidate['selection']}")
        winner = max(range(3), key=lambda j: (cell["candidates"][j]["selection"]["correct"], cell["candidates"][j]["l2"]))
        gates.check("selection_tie_rule", winner == cell["selected_index"], f"{key}: winner {winner} vs {cell['selected_index']}")
        picked, rpicked = cell["candidates"][cell["selected_index"]], rcell["candidates"][rcell["selected_index"]]
        gain = head_probability(picked["fallback_head"], x) - head_probability(picked["local_head"], x)
        rgain = head_probability(rpicked["fallback_head"], x) - head_probability(rpicked["local_head"], x)
        best, stored, rstored = best_threshold(gain, front_ok, back_ok), cell["deployment_threshold"], rcell["deployment_threshold"]
        same = best["deferred"] == stored["deferred"] and best["net_correct"] == stored["net_correct"] and (
            best["threshold"] is None if stored["threshold"] is None else
            best["threshold"] is not None and abs(best["threshold"] - stored["threshold"]) <= TOLERANCES["threshold_same_coefficients_abs"])
        gates.check("threshold_search_independent", same, f"{key}: {best} vs {stored}")
        row = {"selected_l2": picked["l2"], "selection_correct": [c["selection"]["correct"] for c in cell["candidates"]],
               "threshold": stored["threshold"], "threshold_deferred": stored["deferred"], "threshold_net_correct": stored["net_correct"],
               "replayed_threshold": rstored["threshold"]}
        rbest = best_threshold(rgain, front_ok, back_ok)
        gates.check("threshold_search_independent", rbest["deferred"] == rstored["deferred"] and rbest["net_correct"] == rstored["net_correct"]
                    and (rbest["threshold"] is None) == (rstored["threshold"] is None), f"{key}: replayed heads {rbest} vs {rstored}")
        if stored["threshold"] is not None and rstored["threshold"] is not None and best["threshold"] is not None and rbest["threshold"] is not None:
            l2 = picked["l2"]
            bound = score_bound(picked["local_head"], x, radius(problems, arm, n, l2, FRONT, gates), radius(problems, arm, n, l2, role, gates))
            # Each version masks with the cutoff its own threshold rule chose from the same gains, so the cut example is not
            # compared against a value recomputed elsewhere (a 1-ulp tie at the cut point).
            mask, rmask = gain >= best["threshold"], rgain >= rbest["threshold"]
            differ = np.flatnonzero(mask != rmask)
            gates.check("replay_threshold_masks", differ.size == 0, f"{key}: selection cutoff masks differ at rows {differ[:5].tolist()}")
            cut = int(np.argmin(np.abs(gain - stored["threshold"])))
            delta = abs(rstored["threshold"] - stored["threshold"])
            gates.check("replay_threshold_value", delta <= bound[cut], f"{key}: threshold delta {delta} > {bound[cut]}")
            row.update(threshold_abs_difference=delta, cutoff_mask_rows=int(mask.sum()),
                       independent_cut_gain_minus_frozen_threshold=float(gain[cut] - stored["threshold"]),
                       independent_cut_gain_minus_replayed_threshold=float(rgain[cut] - rstored["threshold"]))
        summary[key] = row
    return summary


def check_scores(context, saved, replay, saved_scores, replay_scores, problems, gates):
    """24 evaluation score vectors (12 cells x 2 populations) and their downstream deferral masks."""
    summary = {}
    for split in EVAL_SPLITS:
        s_doc, r_doc, index = saved_scores[split], replay_scores[split], context["split_index"][split]
        ids = [context["order"][i] for i in index]
        for field in ("recipe", "examples_sha256", "split", "sample_ids", "front_failed", "front_confidence", "evaluation_gold_used"):
            gates.check("replay_score_identity", s_doc[field] == r_doc[field], f"{split}.{field}")
        gates.check("replay_score_identity", s_doc["sample_ids"] == ids and s_doc["front_failed"] == [False] * len(ids)
                    and s_doc["front_confidence"] == context["features"]["front"][index, :3].max(axis=1).tolist(), f"{split}: ids/front")
        gates.check("replay_score_identity", r_doc["models_sha256"] == sha256_bytes(canonical(replay))
                    and s_doc["models_sha256"] == sha256_bytes(canonical(saved)), f"{split}: models binding")
        for key in sorted(saved["cells"]):
            cell, rcell = saved["cells"][key], replay["cells"][key]
            role, n, arm = cell["fallback"], cell["fit_size"], cell["arm"]
            x = context["features"][arm][index]
            picked, rpicked = cell["candidates"][cell["selected_index"]], rcell["candidates"][rcell["selected_index"]]
            s_vec, r_vec = np.asarray(s_doc["cells"][key]["scores"]), np.asarray(r_doc["cells"][key]["scores"])
            d_saved = float(np.max(np.abs(head_probability(picked["fallback_head"], x) - head_probability(picked["local_head"], x) - s_vec)))
            d_replay = float(np.max(np.abs(head_probability(rpicked["fallback_head"], x) - head_probability(rpicked["local_head"], x) - r_vec)))
            gates.check("scores_from_saved_coefficients", d_saved <= TOLERANCES["score_same_coefficients_abs"], f"{split}/{key}: {d_saved}")
            gates.check("scores_from_replayed_coefficients", d_replay <= TOLERANCES["score_same_coefficients_abs"], f"{split}/{key}: {d_replay}")
            l2 = picked["l2"]
            bound = score_bound(picked["local_head"], x, radius(problems, arm, n, l2, FRONT, gates), radius(problems, arm, n, l2, role, gates))
            delta = np.abs(r_vec - s_vec)
            gates.check("replay_scores_within_bound", bool(np.all(delta <= bound)), f"{split}/{key}: max {float(delta.max())}")
            q_s, q_r = quota_mask(s_vec, ids), quota_mask(r_vec, ids)
            gates.check("replay_quota_masks", bool(np.array_equal(q_s, q_r)), f"{split}/{key}: exact-quota deferral sets differ")
            t_s, t_r = s_doc["cells"][key]["deployment_threshold"], r_doc["cells"][key]["deployment_threshold"]
            gates.check("replay_score_identity", t_s == cell["deployment_threshold"] and t_r == rcell["deployment_threshold"], f"{split}/{key}: thresholds")
            # Runtime deployment rule: gain >= frozen threshold with no 10% clamp.
            m_s = np.zeros(len(ids), bool) if t_s["threshold"] is None else s_vec >= t_s["threshold"]
            m_r = np.zeros(len(ids), bool) if t_r["threshold"] is None else r_vec >= t_r["threshold"]
            gates.check("replay_threshold_runtime_masks", bool(np.array_equal(m_s, m_r)), f"{split}/{key}: threshold deferral sets differ")
            order_s = sorted(range(len(ids)), key=lambda i: (-s_vec[i], ids[i]))
            order_r = sorted(range(len(ids)), key=lambda i: (-r_vec[i], ids[i]))
            summary[f"{split}/{key}"] = {"max_abs_difference": float(delta.max()), "max_bound": float(bound.max()),
                                         "saved_coefficient_replay_error": d_saved, "replayed_coefficient_replay_error": d_replay,
                                         "quota_deferred": int(q_s.sum()), "threshold_deferred": int(m_s.sum()),
                                         "rank_order_identical": order_s == order_r, "bitwise_equal": bool(np.array_equal(s_vec, r_vec))}
    return summary


def recount_metrics(context, replay_scores, saved_results, replay_results, gates):
    """Exact-quota and frozen-threshold counts from replayed scores; evaluation gold audits, never selects."""
    gold = json.loads((context["overlay"] / "sealed/evaluation_gold.json").read_bytes())
    summary = {}
    for split in EVAL_SPLITS:
        doc, ids = replay_scores[split], replay_scores[split]["sample_ids"]
        front_ok = correct(ids, context["predictions"][FRONT], gold)
        backs = {role: correct(ids, context["predictions"][role], gold) for role in FALLBACKS}
        cells = {}
        for key, cell in doc["cells"].items():
            gain, threshold = np.asarray(cell["scores"]), cell["deployment_threshold"]["threshold"]
            deploy = np.zeros(len(ids), bool) if threshold is None else gain >= threshold
            cells[key] = {**outcome_counts(front_ok, backs[cell["fallback"]], quota_mask(gain, ids)),
                          "deployment_threshold_result": outcome_counts(front_ok, backs[cell["fallback"]], deploy)}
            gates.check("metric_recount_independent", cells[key] == saved_results[split]["cells"][key], f"{split}/{key}")
        for role in FALLBACKS:
            for n in FIT_SIZES:
                diff = cells[f"{role}/n{n}/text"]["accuracy"] - cells[f"{role}/n{n}/front"]["accuracy"]
                gates.check("metric_recount_independent", diff == saved_results[split]["comparisons"][f"{role}/n{n}"]["accuracy_difference"],
                            f"{split}/{role}/n{n}: text-front difference")
        strip = lambda value: {k: v for k, v in value.items() if k != "frozen_scores_sha256"}
        gates.check("replay_reported_metrics", strip(replay_results[split]) == strip(saved_results[split]), f"{split}: evaluate_suite output")
        summary[split] = {"cells_recounted": len(cells), "primary_text_minus_front_pp": None if split != "eligible_dev" else
                          100 * replay_results[split]["comparisons"]["qwen9b/n18000"]["accuracy_difference"],
                          "primary_ci95": replay_results[split]["comparisons"]["qwen9b/n18000"]["interval"]["ci95"],
                          "frozen_scores_sha256_equal": replay_results[split]["frozen_scores_sha256"] == saved_results[split]["frozen_scores_sha256"]}
    return summary


def run_mutants(context, saved, replay, saved_scores, replay_scores, saved_results, problems):
    """Isolated in-memory corruptions; each must be rejected by the gate that guards it."""
    clone = lambda value: json.loads(canonical(value))
    outcomes = []

    def expect(name, gate, action):
        gates = Gates()
        try:
            action(gates)
            caught = gates.entries.get(gate, {}).get("failures", 0) > 0
        except ReproductionError:
            caught = gate == "raises"
        outcomes.append({"mutant": name, "gate": gate, "caught": caught})

    root, order = context["overlay"], context["order"]
    receipt = json.loads((root / "collection/embeddings/chunks/00000000/receipt.json").read_bytes())
    data = bytearray((root / "collection/embeddings/chunks/00000000" / receipt["vectors"]).read_bytes())
    data[-5] ^= 0x01
    expect("one embedding byte flipped", "raises", lambda g: check_array_bytes(bytes(data), receipt["sha256"], 128, 1e-5))
    swapped = {**receipt, "ids": [receipt["ids"][1], receipt["ids"][0], *receipt["ids"][2:]]}
    expect("two embedding row IDs swapped", "raises", lambda g: check_receipt(swapped, 0, 128, receipt["identity_hash"], order))
    buffer = io.BytesIO()
    np.save(buffer, np.ones((128, DIMENSION), dtype=np.float64), allow_pickle=False)
    expect("float64 array in place of float32", "raises", lambda g: parse_npy_float32(buffer.getvalue(), 128))
    buffer = io.BytesIO()
    np.save(buffer, np.asfortranarray(np.ones((128, DIMENSION), dtype=np.float32)), allow_pickle=False)
    expect("Fortran-ordered array", "raises", lambda g: parse_npy_float32(buffer.getvalue(), 128))
    expect("unsafe member name", "raises", lambda g: safe_member_name("collection/../../escape.npy"))
    with tempfile.TemporaryDirectory() as work:
        work = Path(work).resolve()
        write_new(work / "root/collection/embeddings/identity.json", b"{}\n")
        with zipfile.ZipFile(work / "s.zip", "w") as archive:
            archive.writestr("collection/embeddings/identity.json", b'{"changed":1}\n')
        expect("supplement replaces different bytes", "raises", lambda g: overlay_supplement(work / "s.zip", work / "root", {}))
    ids = context["nested"]["1800"]
    x = context["features"]["text"][np.asarray([context["position"][sid] for sid in ids])]
    mean, scale = x.mean(axis=0), np.where(x.std(axis=0) > 1e-8, x.std(axis=0), 1.0)
    xs, y = (x - mean) / scale, correct(ids, context["predictions"]["qwen9b"], context["fit_gold"]).astype(float)
    head = clone(saved["cells"]["qwen9b/n1800/text"]["candidates"][1]["fallback_head"])
    head["coefficients"][101] += 1e-3
    expect("text coefficient +1e-3", "gradient_at_coefficients", lambda g: certify_heads("m", xs, mean, scale, y, 0.1, {"m": head}, g))
    flipped = y.copy()
    flipped[0] = 1.0 - flipped[0]
    good = saved["cells"]["qwen9b/n1800/text"]["candidates"][1]["fallback_head"]
    expect("one fitting label flipped", "gradient_at_coefficients", lambda g: certify_heads("m", xs, mean, scale, flipped, 0.1, {"m": good}, g))
    mutated = clone(saved)
    mutated["cells"]["qwen9b/n18000/text"]["candidates"][0]["selection"]["correct"] += 1
    expect("selection count +1", "selection_counts_independent", lambda g: check_selection(context, mutated, replay, problems, g))
    mutated = clone(saved)
    mutated["cells"]["qwen9b/n18000/text"]["deployment_threshold"]["threshold"] += 1e-6
    expect("frozen threshold +1e-6", "threshold_search_independent", lambda g: check_selection(context, mutated, replay, problems, g))
    mutated = clone(saved)
    mutated["cells"]["qwen9b/n18000/text"]["selected_index"] = 0
    expect("selected candidate changed", "selection_tie_rule", lambda g: check_selection(context, mutated, replay, problems, g))
    scores = clone(saved_scores)
    scores["eligible_dev"]["cells"]["qwen9b/n18000/text"]["scores"][0] += 1e-8
    expect("one saved score +1e-8", "scores_from_saved_coefficients",
           lambda g: check_scores(context, saved, replay, scores, replay_scores, problems, g))
    key = ("text", 18000, 0.01, "qwen9b")
    deleted = {k: dict(v) for k, v in problems.items()}
    deleted[key].pop("saved_vs_replayed", None)
    expect("replay radius entry deleted", "coefficient_radius_available", lambda g: check_selection(context, saved, replay, deleted, g))
    renamed = {k: dict(v) for k, v in problems.items()}
    renamed[key]["replayed_vs_saved"] = renamed[key].pop("saved_vs_replayed")
    expect("replay radius under a wrong key", "coefficient_radius_available",
           lambda g: check_scores(context, saved, replay, saved_scores, replay_scores, renamed, g))
    shifted = clone(replay)
    shifted["cells"]["qwen9b/n18000/text"]["deployment_threshold"]["threshold"] += 0.5
    expect("replayed threshold +0.5", "replay_threshold_value", lambda g: check_selection(context, saved, shifted, problems, g))
    rscores = clone(replay_scores)
    rscores["eligible_dev"]["cells"]["qwen9b/n18000/text"]["scores"][0] += 0.5
    expect("one replayed score +0.5", "replay_scores_within_bound",
           lambda g: check_scores(context, saved, replay, saved_scores, rscores, problems, g))
    rscores = clone(replay_scores)
    vector = rscores["eligible_dev"]["cells"]["qwen9b/n18000/text"]["scores"]
    vector[int(np.argmin(vector))] = max(vector) + 1e-6  # smallest score moved into the routed top 10%
    expect("replayed score moved into the routed set", "replay_quota_masks",
           lambda g: check_scores(context, saved, replay, saved_scores, rscores, problems, g))
    results = clone(saved_results)
    results["eligible_dev"]["cells"]["qwen9b/n18000/text"]["correct"] += 1
    expect("reported correct count +1", "metric_recount_independent",
           lambda g: recount_metrics(context, replay_scores, results, results, g))
    return outcomes


def environment():
    config = np.show_config(mode="dicts").get("Build Dependencies", {})
    return {"python": sys.version.split()[0], "implementation": platform.python_implementation(), "platform": platform.platform(),
            "machine": platform.machine(), "numpy": np.__version__, "blas": config.get("blas", {}).get("name"),
            "lapack": config.get("lapack", {}).get("name"), "threads": {name: os.environ.get(name) for name in THREAD_VARIABLES}}


def reproduce(repo, bundle_zip, supplement_dir, replay_python, output, preregistration=None):
    started = time.time()
    require(not output.exists(), f"Output exists; choose a new directory: {output}")
    for path, what in ((bundle_zip, "compact bundle ZIP"), (supplement_dir, "supplement directory"), (replay_python, "replay Python")):
        if not Path(path).exists():
            raise PrerequisiteError(f"Missing {what}: {path}")
    for commit in (COMMIT, HELPER_COMMIT):
        if subprocess.run(["git", "-C", str(repo), "cat-file", "-e", commit + "^{commit}"], capture_output=True).returncode:
            raise PrerequisiteError(f"Git history lacks {commit}")
    output.mkdir(parents=True)
    log_path = output / "progress.log"

    def log(message):
        line = f"{time.strftime('%H:%M:%S')} {message}"
        print(line, file=sys.stderr, flush=True)
        with log_path.open("a") as stream:
            stream.write(line + "\n")

    gates, receipt = Gates(), {"schema_version": 1, "tolerances": TOLERANCES, "tolerances_sha256": sha256_bytes(canonical(TOLERANCES))}
    require(receipt["tolerances_sha256"] == TOLERANCES_SHA256, "Tolerances differ from the pre-registered set")
    if preregistration is not None:
        record = json.loads(Path(preregistration).read_bytes())
        require(record["tolerances"] == TOLERANCES, "Pre-registration file lists different tolerances")
        receipt["preregistration"] = {"sha256": sha256_file(preregistration), "created_utc": record["created_utc"], "equal": True}
    log("copying and verifying the supplement")
    if Path(supplement_dir).is_file():  # archived joined ZIP: verify bytes and members; the parts-only helper cannot run
        (output / "inputs").mkdir(parents=True)
        with Path(supplement_dir).open("rb") as incoming, (output / "inputs" / SUPPLEMENT_ARCHIVE).open("xb") as outgoing:
            shutil.copyfileobj(incoming, outgoing, 1 << 20)
        receipt["supplement"] = {"source": "archived joined ZIP", **verify_supplement_archive(output / "inputs" / SUPPLEMENT_ARCHIVE)}
        receipt["released_helper"] = {"stdout": None, "skipped": "parts, manifest and capture receipt not supplied"}
    else:
        receipt["supplement_copy"] = copy_supplement(supplement_dir, output / "inputs/supplement")
        receipt["supplement"] = verify_supplement(output / "inputs/supplement", output / "inputs" / SUPPLEMENT_ARCHIVE)
        receipt["released_helper"] = run_released_helper(repo, output / "inputs/supplement", output / "released-helper")
    log("extracting the compact bundle and overlaying the arrays")
    overlay = output / "overlay"
    receipt["compact_bundle"], omitted = extract_bundle(bundle_zip, overlay)
    receipt["overlay"] = overlay_supplement(output / "inputs" / SUPPLEMENT_ARCHIVE, overlay, omitted)
    order, vectors, receipt["arrays"] = verify_arrays(overlay, TOLERANCES["embedding_row_l2_norm_abs"])
    log("running the pinned historical replay")
    with tempfile.TemporaryDirectory(prefix="learnability-refit-source-") as work:
        pinned = Path(work).resolve() / "source"
        receipt["pinned_source"] = export_pinned_source(repo, pinned, json.loads((overlay / "study.json").read_bytes())["source_files"])
        receipt["replay_run"] = run_pinned_replay(replay_python, pinned, overlay, output / "historical-replay")
    replay_dir = output / "historical-replay"
    replay = json.loads((replay_dir / "models.json").read_bytes())
    replay_scores = {s: json.loads((replay_dir / f"scores-{s}.json").read_bytes()) for s in EVAL_SPLITS}
    replay_results = json.loads((replay_dir / "results.json").read_bytes())
    frozen = json.loads((overlay / "freeze.json").read_bytes())["files"]
    saved = json.loads((overlay / "fitting/models.json").read_bytes())
    saved_scores = {s: json.loads((overlay / f"fitting/scores-{s}.json").read_bytes()) for s in EVAL_SPLITS}
    require(sha256_file(overlay / "evaluation/results.json") == RESULTS_SHA256, "Saved results differ from the accepted results")
    saved_results = json.loads((overlay / "evaluation/results.json").read_bytes())
    bitwise = {"models": sha256_file(replay_dir / "models.json") == frozen["fitting/models.json"],
               **{f"scores-{s}": sha256_file(replay_dir / f"scores-{s}.json") == frozen[f"fitting/scores-{s}.json"] for s in EVAL_SPLITS},
               "results": sha256_file(replay_dir / "results.json") == RESULTS_SHA256}
    log(f"replay finished; bitwise identity {bitwise}")
    examples = read_jsonl(overlay / "data/examples.jsonl")
    predictions = load_predictions(overlay, order)
    front = front_features(examples, predictions[FRONT])
    context = {"overlay": overlay, "order": order, "position": {sid: i for i, sid in enumerate(order)}, "log": log,
               "predictions": predictions, "features": {"front": front, "text": np.column_stack([front, vectors.astype(np.float64)])},
               "nested": json.loads((overlay / "data/nested_fit_ids.json").read_bytes()),
               "fit_gold": json.loads((overlay / "data/fit_gold.json").read_bytes()),
               "split_index": {s: [i for i, r in enumerate(examples) if r["split"] == s] for s in EVAL_SPLITS}}
    context["selection_index"] = [i for i, r in enumerate(examples) if r["split"] == "selection"]
    context["selection_ids"] = [order[i] for i in context["selection_index"]]
    compare_models(saved, replay, gates)
    problems, newton = fit_problems(context, saved, replay, gates)
    np.savez(output / "independent-newton-coefficients.npz", **newton)
    selection = check_selection(context, saved, replay, problems, gates)
    scores = check_scores(context, saved, replay, saved_scores, replay_scores, problems, gates)
    metrics = recount_metrics(context, replay_scores, saved_results, replay_results, gates)
    log("running isolated mutants")
    mutants = run_mutants(context, saved, replay, saved_scores, replay_scores, saved_results, problems)
    for item in mutants:
        gates.check("mutants_rejected", item["caught"], item["mutant"])
    write_json_new(output / "per-head.json", {"/".join(map(str, k)): v for k, v in problems.items()})
    write_json_new(output / "per-score-vector.json", scores)
    return summarize(receipt, gates, bitwise, problems, selection, scores, metrics, mutants, output, started)


def summarize(receipt, gates, bitwise, problems, selection, scores, metrics, mutants, output, started):
    """summary.json omits paths and timings, so a rerun on the same platform reproduces it byte for byte."""
    heads = list(problems.values())
    maxima = lambda arm, field: max(v["saved_vs_replayed"][field] for k, v in problems.items() if k[0] == arm and "saved_vs_replayed" in v)
    status = "PASS_FULL_TEXT_REFIT_REPRODUCED" if gates.failures() == 0 else "FAIL_REFIT_REPRODUCTION"
    replay_env = json.loads((output / "historical-replay/environment.json").read_bytes())
    summary = {
        "schema_version": 1, "status": status,
        "scope": ("Full numerical refit of all 12 Study 4 configurations (36 candidate pairs, 72 serialized heads, 54 unique "
                  "problems) from the 176 returned frozen arrays, with selection, thresholds, 24 score vectors, deferral masks "
                  "and reported metrics. Does not regenerate embeddings from model weights, re-select a method, or measure serving."),
        "inputs": {"supplement_source": receipt["supplement"].get("source", "returned parts with manifest and capture receipt"),
                   "compact_bundle_sha256": BUNDLE_SHA256, "supplement_archive_sha256": SUPPLEMENT_SHA256,
                   "supplement_manifest_sha256": SUPPLEMENT_MANIFEST_SHA256, "freeze_sha256": FREEZE_SHA256,
                   "overlay": receipt["overlay"], "arrays": receipt["arrays"], "released_helper": receipt["released_helper"]["stdout"],
                   "pinned_source": receipt["pinned_source"]},
        "environment": {"independent": environment(), "historical_replay": {k: replay_env[k] for k in ("python", "platform", "machine", "numpy", "blas", "lapack", "threads")},
                        "node_recorded": {"numpy": "2.3.5", "python_environment": ".venv-cheap-baselines on RHEL8 x86_64 (sc1ns051is14)",
                                          "blas": "not recorded in the bundle"}},
        "tolerances_sha256": receipt["tolerances_sha256"], "tolerances": TOLERANCES,
        "historical_replay": {"bitwise_identical_files": bitwise, "heads": len(heads),
                              "heads_bitwise_identical": sum(v["bitwise_equal_record"] for v in heads),
                              "heads_with_equal_iterations": sum(v["iterations_equal"] for v in heads),
                              "max_abs_coefficient_difference": {arm: maxima(arm, "max_abs_difference") for arm in ARMS},
                              "max_l2_coefficient_difference": {arm: maxima(arm, "l2_distance") for arm in ARMS},
                              "max_score_difference": max(v["max_abs_difference"] for v in scores.values()),
                              "score_vectors_bitwise_identical": sum(v["bitwise_equal"] for v in scores.values()),
                              "score_vectors_rank_order_identical": sum(v["rank_order_identical"] for v in scores.values()),
                              "score_vectors": len(scores)},
        "independent": {"max_objective_error": max(v[p]["objective_error"] for v in heads for p in ("saved", "replayed")),
                        "max_gradient_inf_norm_saved": max(v["saved"]["gradient_inf_norm"] for v in heads),
                        "max_gradient_inf_norm_replayed": max(v["replayed"]["gradient_inf_norm"] for v in heads),
                        "max_standardization_error": max(v[p]["standardization_error"] for v in heads for p in ("saved", "replayed")),
                        "newton_converged": sum("newton" in v for v in heads),
                        "newton_max_iterations": max(v["newton"]["iterations"] for v in heads if "newton" in v),
                        "lambda_min_range": [min(v["newton"]["lambda_min"] for v in heads if "newton" in v),
                                             max(v["newton"]["lambda_min"] for v in heads if "newton" in v)],
                        "max_saved_vs_newton_l2": max(v["saved_vs_newton"]["l2_distance"] for v in heads if "saved_vs_newton" in v),
                        "max_saved_vs_newton_radius_ratio": max(v["saved_vs_newton"]["l2_distance"] / v["saved_vs_newton"]["radius_bound"]
                                                                for v in heads if "saved_vs_newton" in v),
                        "max_saved_score_replay_error": max(v["saved_coefficient_replay_error"] for v in scores.values())},
        "cells": selection, "metrics": metrics, "mutants": mutants, "gates": gates.summary(),
        "limitations": [
            "The historical replay and the reproduction share inputs and the recipe definition; the independent code shares no project source.",
            "Cross-platform floating-point differences are reported against pre-registered bounds; decisions are compared exactly.",
            "Embeddings are verified byte-for-byte against the freeze; regenerating them from the MiniLM weights is outside this check.",
            "All evaluation outcomes were viewed before this run; it confirms the frozen computation and supports no new method selection.",
            "No serving, latency or SLO inference follows from this CPU replay."]}
    write_json_new(output / "summary.json", summary)
    write_json_new(output / "receipt.json", {**receipt, "summary_sha256": sha256_file(output / "summary.json"),
                                             "status": status, "elapsed_seconds": time.time() - started,
                                             "finished_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "output": str(output)})
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--evidence-root", type=Path)
    parser.add_argument("--bundle-zip", type=Path, help="Accepted compact bundle (default EVIDENCE_ROOT/" + BUNDLE_RELATIVE + ")")
    parser.add_argument("--supplement-dir", type=Path,
                        help="Returned learnability-embeddings directory (parts, manifest, receipt) or the archived joined ZIP")
    parser.add_argument("--replay-python", type=Path, default=Path(sys.executable), help="Python with NumPy for the pinned child")
    parser.add_argument("--preregistration", type=Path, help="Optional tolerance pre-registration JSON to cross-check")
    parser.add_argument("--output", type=Path, required=True, help="New directory for overlay, replay, receipts and logs")
    args = parser.parse_args(argv)
    repo = args.repo_root.resolve()
    evidence = args.evidence_root or Path(os.environ.get("EVIDENCE_ROOT", repo.parent / "materials/artifacts/decision-study"))
    bundle = args.bundle_zip or Path(evidence) / BUNDLE_RELATIVE
    supplement = args.supplement_dir or Path(os.environ.get("LEARNABILITY_EMBEDDINGS_DIR", Path(evidence) / "records/bundles/learnability-embeddings-20261118-b1db99604470.zip"))
    try:
        summary = reproduce(repo, bundle.resolve(), supplement.resolve(), args.replay_python, args.output.resolve(), args.preregistration)
    except PrerequisiteError as exc:
        print(f"PREREQUISITE: {exc}", file=sys.stderr)
        return 2
    except (ReproductionError, OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile, tarfile.TarError,
            subprocess.TimeoutExpired) as exc:
        print(f"FAIL: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"status": summary["status"], "gates": {k: v["status"] for k, v in summary["gates"].items()},
                      "output": str(args.output.resolve())}, indent=1))
    return 0 if summary["status"].startswith("PASS") else 1


if __name__ == "__main__":
    sys.exit(main())
