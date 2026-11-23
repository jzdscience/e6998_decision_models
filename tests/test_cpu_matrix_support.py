"""Shared artificial fixtures for the cpu-matrix tests (this module defines no tests).

Everything here is a software fixture, never an experimental observation. Only the model boundary is faked:
a word-level tokenizer, an ONNX-like session whose hidden state is a fixed per-token table (PAD rows are huge so
any masking error shows), and the identity check of the pinned weights. The frozen V2/V3 verifiers are replaced
because the artificial directories do not follow those studies' manifest formats.
"""
from __future__ import annotations

from collections import Counter
import copy
import hashlib
import json
import math
from pathlib import Path
import random
import re
from types import SimpleNamespace
import zipfile

import numpy as np

from decision_study.cheap_baselines import encoder as legacy
from decision_study.common import fingerprint
from decision_study.cpu_matrix import data, features
from decision_study.v3.data import normalized

REPO = Path(__file__).resolve().parents[1]
REAL_PROTOCOL_PATH = REPO / "configs" / "cpu_matrix_protocol.json"
DATASETS = ("squad1", "squad2", "anli")
LABELS = {"squad": ["answerable", "unanswerable"], "anli": ["entailment", "neutral", "contradiction"]}
STRATA = {"squad": LABELS["squad"], "anli": [f"{r}/{label}" for r in ("R1", "R2", "R3") for label in LABELS["anli"]]}
REFERENCE_CELLS = tuple(f"{m}-{d}" for d in DATASETS for m in ("startlux4b", "startlux9b"))
NEW_CELLS = ("startlux9b-squad1", "startlux9b-squad2")
FAKE_IDENTITY = {"repository": "fixture/minilm", "revision": "fixture", "files": {"fixture": True},
                 "provider": "CPUExecutionProvider"}
TABLE = np.random.default_rng(6998).normal(size=(6000, 384)).astype(np.float32)
TABLE[0] = 1000.0  # PAD: any padded position entering a mean is obvious
WORDS = ("river", "bank", "harbour", "ferry", "levee", "storm", "summer", "winter", "market", "council", "bridge",
         "school", "garden", "museum", "library", "station", "valley", "forest", "island", "castle", "village",
         "engine", "signal", "letter", "record", "season", "harvest", "bakery", "canal", "tower", "meadow", "orchard",
         "quarry", "lantern", "compass", "anchor", "ledger", "mirror", "pepper", "copper", "silver", "granite")


class FakeEncoding:
    def __init__(self, ids, overflowing=()):
        self.ids, self.type_ids = list(ids), [0] * len(ids)
        self.attention_mask, self.overflowing = [1] * len(ids), list(overflowing)


class FakeTokenizer:
    """Lowercased words and punctuation, each mapped to a stable ID in [1000, 6000)."""

    def __init__(self):
        self.seen, self._cache = [], {}

    def token_to_id(self, token):
        return {"[CLS]": 101, "[SEP]": 102, "[PAD]": 0}.get(token)

    def content(self, text):
        result = []
        for word in re.findall(r"\w+|[^\w\s]", text.lower()):
            if word not in self._cache:
                self._cache[word] = 1000 + int(hashlib.sha256(word.encode()).hexdigest()[:8], 16) % 5000
            result.append(self._cache[word])
        return result

    def encode(self, text, add_special_tokens=True):
        self.seen.append(text)
        ids = self.content(text)
        return FakeEncoding([101, *ids, 102] if add_special_tokens else ids)

    def encode_batch(self, texts, add_special_tokens=True):
        return [self.encode(text, add_special_tokens) for text in texts]


class FakeNode:
    def __init__(self, name, kind="tensor(int64)"):
        self.name, self.type = name, kind


class FakeSession:
    def __init__(self):
        self.shapes = []

    def get_inputs(self):
        return [FakeNode("input_ids"), FakeNode("attention_mask"), FakeNode("token_type_ids")]

    def get_outputs(self):
        return [FakeNode("last_hidden_state", "tensor(float)")]

    def run(self, names, feeds):
        ids = feeds["input_ids"]
        assert names == ["last_hidden_state"] and ids.dtype == np.int64
        assert ids.shape[0] <= 32 and ids.shape[1] <= 256, ids.shape
        assert set(feeds) == {"input_ids", "attention_mask", "token_type_ids"}
        self.shapes.append(ids.shape)
        return [TABLE[ids]]


def fake_legacy_encode(texts, model_dir, protocol):
    tokenizer, rows = FakeTokenizer(), []
    for text in texts:
        ids = [101, *tokenizer.content(text), 102]
        assert len(ids) <= 256, "the legacy encoder never truncates"
        rows.append(legacy.mean_pool(TABLE[np.asarray(ids)][None], np.ones((1, len(ids)), dtype=np.int64))[0])
    return np.stack(rows)


def install_fakes(mp, sessions=None):
    tokenizer = FakeTokenizer()

    def session_factory(model_dir, threads):
        assert threads == 1
        session = FakeSession()
        if sessions is not None:
            sessions.append(session)
        return session

    mp.setattr(features, "verify_model", lambda model_dir, protocol: copy.deepcopy(FAKE_IDENTITY))
    mp.setattr(features, "load_tokenizer", lambda model_dir: tokenizer)
    mp.setattr(features, "load_session", session_factory)
    mp.setattr(features, "legacy_encode", fake_legacy_encode)
    mp.setattr(data, "verify_v2_fit", lambda directory: "fixture-v2-fit-manifest")
    mp.setattr(data, "verify_v3_fit", lambda directory: "fixture-v3-fit-manifest")
    return tokenizer


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def first_hash(text):
    return sha(normalized(text))


def pair_hash(first, second):
    return sha(normalized(first) + "\0" + normalized(second))


def file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def jsonl(rows):
    return "".join(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n" for row in rows)


def squad_row(sid, split, source_split, article, passage, question):
    return {"sample_id": f"squad:{sid}", "task": "squad", "split": split, "group_id": f"squad:article:{article}",
            "state": f"Passage:\n{passage}\n\nQuestion:\n{question}",
            "instructions": "ARTIFICIAL squad instruction instructiononlymarker",
            "labels": list(LABELS["squad"]), "source_split": source_split,
            "criteria": {"answerable": "criterionmarker passage supports", "unanswerable": "criterionmarker no support"},
            "context_hash": first_hash(passage), "input_hash": pair_hash(passage, question)}


def anli_row(uid, split, source_split, round_name, premise, hypothesis):
    premise_hash = first_hash(premise)
    return {"sample_id": f"anli:{uid}", "task": "anli", "split": split, "group_id": f"anli:premise:{premise_hash}",
            "premise_hash": premise_hash, "input_hash": pair_hash(premise, hypothesis), "round": round_name,
            "source_split": source_split, "state": f"Premise:\n{premise}\n\nHypothesis:\n{hypothesis}",
            "instructions": "ARTIFICIAL anli instruction instructiononlymarker", "labels": list(LABELS["anli"]),
            "criteria": {label: f"criterionmarker {label}" for label in LABELS["anli"]}}


def oracle_selection(rows, gold, task):
    """Independent restatement of the protocol's ranking and quota rule (does not call the implementation)."""
    def stratum(row):
        label = gold[row["sample_id"]]
        return label if task == "squad" else f"{row['round']}/{label}"

    def rank(row):
        return hashlib.sha256(f"6998|cpu-matrix-v1|{task}|{row['sample_id']}".encode()).hexdigest(), row["sample_id"]

    result = {}
    for budget in (400, 1600):
        base, extra = divmod(budget, len(STRATA[task]))
        chosen = []
        for position, name in enumerate(STRATA[task]):
            members = sorted((r for r in rows if stratum(r) == name), key=rank)
            chosen.extend(r["sample_id"] for r in members[:base + (position < extra)])
        result[budget] = sorted(chosen)
    return result


def split_state(row):
    prefix, delimiter = (("Passage:\n", "\n\nQuestion:\n") if row["task"] == "squad"
                         else ("Premise:\n", "\n\nHypothesis:\n"))
    return row["state"][len(prefix):].split(delimiter)


def oracle_tokens(rows):
    tokenizer, texts = FakeTokenizer(), {}
    for row in rows:
        for text in split_state(row):
            texts[sha(text)] = text
    lengths = [len(tokenizer.content(text)) for text in texts.values()]
    chunks = [math.ceil(n / 254) for n in lengths]
    return {"unique_fields": len(texts), "content_tokens": sum(lengths), "chunk_count": sum(chunks),
            "multi_chunk_fields": sum(c > 1 for c in chunks), "max_content_tokens": max(lengths),
            "max_chunks_per_field": max(chunks), "max_model_tokens": max(min(n, 254) for n in lengths) + 2}


def build_world(root, mutate=None):
    """Artificial V2/V3 prepared directories, an accepted-matrix-like ZIP and a protocol with matching pins."""
    rng = random.Random(6998)
    root = Path(root)
    world = SimpleNamespace(root=root, v2=root / "evidence/results/solo-v2-prepared",
                            v3=root / "evidence/results/solo-v3-prepared", model_dir=root / "model",
                            bundle=root / "evidence/records/bundles/matrix.zip", bundle_formal=None)
    words = lambda n: " ".join(rng.choice(WORDS) for _ in range(n))  # noqa: E731
    contexts = {(a, p): f"PoolArticle{a} paragraph {p} trainmarker. "
                        + words(rng.randint(300, 600) if p == 0 and a % 5 == 0 else rng.randint(30, 70))
                for a in range(50) for p in range(4)}
    world.squad_pool, world.v2_gold, index = [], {}, 0
    for split in ("calibration", "validation"):
        for label in LABELS["squad"]:
            for _ in range(500):
                a, p = index % 50, (index // 50) % 4
                cue = "alpha" if label == "answerable" else "omega"
                row = squad_row(f"pool{index:05d}", split, "train", f"PoolArticle{a}", contexts[(a, p)],
                                f"What {cue} rowtok{index} {words(rng.randint(3, 9))}?")
                world.squad_pool.append(row)
                world.v2_gold[row["sample_id"]] = label
                index += 1

    def evaluation_squad(prefix, count, articles, split, source_split):
        texts = {(k, p): f"{prefix}Article{k} paragraph {p} evalonlymarker. "
                         + words(rng.randint(300, 500) if p == 0 else rng.randint(30, 70))
                 for k in range(articles) for p in range(2)}
        rows, gold = [], {}
        for i in range(count):
            label, k, p = LABELS["squad"][i % 2], i % articles, (i // articles) % 2
            cue = "alpha" if label == "answerable" else "omega"
            row = squad_row(f"{prefix.lower()}{i:04d}", split, source_split, f"{prefix}Article{k}", texts[(k, p)],
                            f"Which {cue} evalonlymarker item{i} {words(4)}?")
            rows.append(row)
            gold[row["sample_id"]] = label
        return rows, gold

    world.s1, s1_gold = evaluation_squad("Dev", 40, 4, "test", "dev")
    world.s2, s2_gold = evaluation_squad("Hold", 60, 5, "holdout", "train")
    world.clinc = [{"sample_id": f"clinc:fixture:{k}", "task": "clinc", "split": "calibration",
                    "group_id": f"clinc:{k}", "state": "ARTIFICIAL clinc text", "labels": ["oos"],
                    "source_split": "train"} for k in range(3)]
    world.v2_gold.update({row["sample_id"]: "oos" for row in world.clinc})
    premises = [f"Pool premise {g} trainmarker " + words(rng.randint(15, 60)) for g in range(900)]
    world.anli_pool, world.v3_gold = [], {}
    for i in range(1800):
        stratum = i % 9
        round_name, label = ("R1", "R2", "R3")[stratum // 3], LABELS["anli"][stratum % 3]
        row = anli_row(f"pool-{i:05d}", "calibration", "train", round_name, premises[i // 2],
                       f"Claim {label[:3]}cue rowtok{i} {words(rng.randint(4, 12))}")
        world.anli_pool.append(row)
        world.v3_gold[row["sample_id"]] = label
    world.extra_v3 = []
    for split in ("validation", "development"):
        for i in range(9):
            row = anli_row(f"{split}-{i}", split, "train", ("R1", "R2", "R3")[i // 3],
                           f"{split} premise {i} " + words(20), f"Claim {split} {i} {words(6)}")
            world.extra_v3.append(row)
            world.v3_gold[row["sample_id"]] = LABELS["anli"][i % 3]
    test_premises = [f"Test premise {g} evalonlymarker " + words(rng.randint(15, 60)) for g in range(45)]
    world.anli_test, anli_gold = [], {}
    for i in range(54):
        row = anli_row(f"test-{i:04d}", "holdout", "test", ("R1", "R2", "R3")[i % 3], test_premises[i % 45],
                       f"Test claim {i} {words(6)}")
        world.anli_test.append(row)
        anli_gold[row["sample_id"]] = LABELS["anli"][(i // 3) % 3]
    world.gold = {"squad1": s1_gold, "squad2": s2_gold, "anli": anli_gold}
    world.formal = {"squad1": world.s1, "squad2": world.s2, "anli": world.anli_test}

    def llm(dataset, flip, error_at=None):
        rows = []
        for i, row in enumerate(world.formal[dataset]):
            truth = world.gold[dataset][row["sample_id"]]
            if i == error_at:
                rows.append({"sample_id": row["sample_id"], "status": "error", "prediction": None})
                continue
            labels = row["labels"]
            prediction = truth if rng.random() > flip else labels[(labels.index(truth) + 1) % len(labels)]
            rows.append({"sample_id": row["sample_id"], "status": "ok", "prediction": prediction})
        return rows

    world.predictions = {f"{m}-{d}": llm(d, .1 if m == "startlux9b" else .2,
                                         3 if (m, d) == ("startlux4b", "squad2") else None)
                         for d in DATASETS for m in ("startlux4b", "startlux9b")}
    if mutate:
        mutate(world)
    write_world(world)
    return world


def write_world(world):
    for directory in (world.v2 / "data", world.v2 / "sealed", world.v3 / "data", world.v3 / "sealed",
                      world.bundle.parent, world.model_dir):
        directory.mkdir(parents=True, exist_ok=True)
    (world.model_dir / "README.txt").write_text("Artificial fixture; the encoder boundary is faked.\n")
    (world.v2 / "data/examples.jsonl").write_text(jsonl(world.squad_pool + world.s2 + world.clinc))
    (world.v2 / "data/fit_gold.json").write_text(json.dumps(world.v2_gold, sort_keys=True))
    (world.v2 / "data/manifest.json").write_text('{"fixture": "v2"}\n')
    (world.v2 / "sealed/holdout_gold.json").write_text(json.dumps(world.gold["squad2"], sort_keys=True))
    (world.v3 / "data/examples.jsonl").write_text(jsonl(world.anli_pool + world.extra_v3 + world.anli_test))
    (world.v3 / "data/fit_gold.json").write_text(json.dumps(world.v3_gold, sort_keys=True))
    (world.v3 / "data/manifest.json").write_text('{"fixture": "v3"}\n')
    (world.v3 / "sealed/holdout_gold.json").write_text(json.dumps(world.gold["anli"], sort_keys=True))
    formal = world.bundle_formal or world.formal
    members = {f"data/formal/{d}.jsonl": jsonl(formal[d]).encode() for d in DATASETS}
    for cell in REFERENCE_CELLS:
        if cell not in NEW_CELLS:
            members[f"references/{cell}.jsonl"] = jsonl(world.predictions[cell]).encode()
    world.new_cells = {}
    for cell in NEW_CELLS:
        config = {"fixture": cell}
        config_hash = fingerprint(config)
        full = [{**row, "config_hash": config_hash, "model": "startlux", "raw_response": "ARTIFICIAL"}
                for row in world.predictions[cell]]
        prefix = f"cells/{cell}/predictions/startlux/"
        shards = [full[i:i + 25] for i in range(0, len(full), 25)]
        members[prefix + "config.json"] = json.dumps(config).encode()
        members[prefix + "index.json"] = json.dumps({"shards": len(shards)}).encode()
        for number, rows in enumerate(shards, 1):
            members[prefix + f"shard-{number:06d}.json"] = json.dumps(
                {"config_hash": config_hash, "count": len(rows), "rows": rows, "sha256": fingerprint(rows)}).encode()
        predictions_hash = fingerprint(sorted(full, key=lambda r: r["sample_id"]))
        members[f"cells/{cell}/completion.json"] = json.dumps(
            {"predictions_hash": predictions_hash, "count": len(full), "completion_hash": "fixture-" + cell}).encode()
        world.new_cells[cell] = {"config_hash": config_hash, "predictions_hash": predictions_hash,
                                 "completion_hash": "fixture-" + cell, "shards": len(shards)}
    for dataset in DATASETS:
        members[f"sealed/{dataset}-gold.json"] = json.dumps(world.gold[dataset], sort_keys=True).encode()
    world.bundle.unlink(missing_ok=True)
    with zipfile.ZipFile(world.bundle, "w") as archive:
        for name, payload in members.items():
            archive.writestr(name, payload)
    world.members = members
    world.protocol_path = write_protocol(world)


def write_protocol(world):
    protocol = json.loads(REAL_PROTOCOL_PATH.read_text())
    sources = protocol["sources"]
    for name, directory in (("v2_prepared", world.v2), ("v3_prepared", world.v3)):
        sources[name]["files"] = {f: file_sha(directory / f) for f in sources[name]["files"]}
    sources["matrix_bundle"].update(sha256=file_sha(world.bundle), bytes=world.bundle.stat().st_size)
    pools = {"squad": (world.squad_pool, world.v2_gold, lambda r, g: f"{r['split']}/{g}"),
             "anli": (world.anli_pool, world.v3_gold, lambda r, g: f"{r['round']}/{g}")}
    world.selection = {}
    for task, (rows, gold, key) in pools.items():
        protocol["pools"][task].update(
            rows=len(rows), groups=len({r["group_id"] for r in rows}),
            role_label_counts=dict(Counter(key(r, gold[r["sample_id"]]) for r in rows)),
            ids_fingerprint=fingerprint(sorted(r["sample_id"] for r in rows)))
        world.selection[task] = oracle_selection(rows, gold, task)
        protocol["selection"]["expected_ids_fingerprints"][task] = {
            str(b): fingerprint(world.selection[task][b]) for b in (400, 1600)}
    formal = world.bundle_formal or world.formal
    for dataset in DATASETS:
        rows = formal[dataset]
        protocol["evaluation_sets"][dataset].update(
            member_sha256=hashlib.sha256(world.members[f"data/formal/{dataset}.jsonl"]).hexdigest(), count=len(rows),
            groups=len({r["group_id"] for r in rows}), ids_fingerprint=fingerprint(sorted(r["sample_id"] for r in rows)),
            rows_fingerprint=fingerprint(sorted(rows, key=lambda r: r["sample_id"])))
        protocol["gold"][dataset]["subset_fingerprint"] = fingerprint(world.gold[dataset])
    for cell in REFERENCE_CELLS:
        dataset = cell.split("-", 1)[1]
        rows = world.predictions[cell]
        correct = sum(r["status"] == "ok" and r["prediction"] == world.gold[dataset][r["sample_id"]] for r in rows)
        protocol["references"][cell].update(count=len(rows), compact_predictions_hash=fingerprint(rows),
                                            accepted_correct=correct)
        if cell in NEW_CELLS:
            protocol["references"][cell].update(world.new_cells[cell])
    lookup = {r["sample_id"]: r for r in world.squad_pool + world.anli_pool}
    training = [lookup[sid] for task in ("squad", "anli") for sid in world.selection[task][1600]]
    protocol["preflight_expectations"] = oracle_tokens(training + [r for d in DATASETS for r in formal[d]])
    protocol["total_predictions"] = 4 * sum(len(formal[d]) for d in DATASETS)
    path = world.root / "fixture-protocol.json"
    path.write_text(json.dumps(protocol, indent=2) + "\n")
    return path


def repin_outer(world):
    """Update only the outer file/ZIP SHA pins so a test reaches the inner invariant behind them."""
    protocol = json.loads(world.protocol_path.read_text())
    for name, directory in (("v2_prepared", world.v2), ("v3_prepared", world.v3)):
        protocol["sources"][name]["files"] = {f: file_sha(directory / f) for f in protocol["sources"][name]["files"]}
    protocol["sources"]["matrix_bundle"].update(sha256=file_sha(world.bundle), bytes=world.bundle.stat().st_size)
    with zipfile.ZipFile(world.bundle) as archive:
        for dataset in DATASETS:
            member = f"data/formal/{dataset}.jsonl"
            protocol["evaluation_sets"][dataset]["member_sha256"] = hashlib.sha256(archive.read(member)).hexdigest()
    world.protocol_path.write_text(json.dumps(protocol, indent=2) + "\n")


def rewrite_bundle_member(world, name, payload):
    with zipfile.ZipFile(world.bundle) as archive:
        members = {n: archive.read(n) for n in archive.namelist()}
    members[name] = payload
    world.bundle.unlink()
    with zipfile.ZipFile(world.bundle, "w") as archive:
        for member, value in members.items():
            archive.writestr(member, value)


def input_args(world):
    return ["--v2-dir", str(world.v2), "--v3-dir", str(world.v3), "--matrix-bundle", str(world.bundle),
            "--model-dir", str(world.model_dir), "--protocol", str(world.protocol_path)]
