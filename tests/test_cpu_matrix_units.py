"""Unit guards for cpu-matrix-v1. Artificial software fixtures only, never experimental observations."""
import json
import math

import pytest

np = pytest.importorskip("numpy")
sp = pytest.importorskip("scipy.sparse")
pytest.importorskip("sklearn", reason="Use the isolated cheap-baseline environment")

from decision_study.cheap_baselines import encoder as legacy  # noqa: E402
from decision_study.cpu_matrix import data, features, model, protocol as P  # noqa: E402
from test_cpu_matrix_support import (REAL_PROTOCOL_PATH, STRATA, TABLE, FakeEncoding, FakeNode, FakeSession,  # noqa: E402
                                     FakeTokenizer, anli_row, oracle_selection, squad_row)


# ---------------------------------------------------------------- protocol

MUTATIONS = {
    "max_iter_1000": lambda p: p["classifier"].__setitem__("max_iter", 1000),
    "normalized_chunk_means": lambda p: p["minilm_aggregation"].__setitem__("chunk_mean_normalized", True),
    "chunk_255_content_tokens": lambda p: p["minilm_aggregation"].__setitem__("content_tokens_per_chunk", 255),
    "model_token_weights": lambda p: p["minilm_aggregation"].__setitem__("chunk_weight", "model_tokens"),
    "unigrams_only": lambda p: p["tfidf"]["options"].__setitem__("ngram_range", [1, 1]),
    "extra_comparison": lambda p: p["evaluation"]["comparisons"].append(
        {"id": "anli:tfidf400-minus-minilm1600", "family": "extra", "dataset": "anli",
         "candidate": "tfidf400", "reference": "minilm1600"}),
    "dropped_comparison": lambda p: p["evaluation"]["comparisons"].pop(),
    "rank_namespace": lambda p: p.__setitem__("rank_namespace", "cpu-matrix-v2"),
    "quota_order": lambda p: p["selection"]["quotas"]["anli"]["400"].reverse(),
    "strata_order": lambda p: p["tasks"]["anli"]["strata"].reverse(),
    "field_order": lambda p: p["tasks"]["squad"]["fields"].__setitem__("field_a", "question"),
    "environment_pin": lambda p: p["environment"].__setitem__("scikit-learn", "1.8.0"),
    "encoder_revision": lambda p: p["encoder"].__setitem__("revision", "main"),
    "bootstrap_repetitions": lambda p: p["evaluation"]["bootstrap"].__setitem__("repetitions", 1000),
    "unknown_key": lambda p: p.__setitem__("notes", "unreviewed"),
    "total_predictions": lambda p: p.__setitem__("total_predictions", 36801),
    "gold_member": lambda p: p["gold"]["anli"].__setitem__("member", "sealed/squad1-gold.json"),
    "budgets": lambda p: p.__setitem__("budgets", [400, 1200]),
    "class_weight": lambda p: p["classifier"].__setitem__("class_weight", "balanced"),
    "pool_split": lambda p: p["pools"]["squad"]["selector"].__setitem__("split", ["calibration"]),
}


def test_real_protocol_is_the_fixed_method_with_36_predeclared_comparisons():
    value, identity = P.load_protocol(REAL_PROTOCOL_PATH)
    families = [c["family"] for c in value["evaluation"]["comparisons"]]
    assert {f: families.count(f) for f in set(families)} == {
        "cpu_minus_llm": 24, "feature_family_at_budget": 6, "budget_within_family": 6}
    assert value["total_predictions"] == 4 * (2000 + 4000 + 3200) == 36800
    assert len(value["fits"]) == 8 and len(value["cells"]) == 12
    assert value["classifier"]["max_iter"] == 5000 and value["minilm_aggregation"]["chunk_mean_normalized"] is False
    assert identity["sha256"] == P.sha256_file(REAL_PROTOCOL_PATH)


@pytest.mark.parametrize("name", sorted(MUTATIONS))
def test_protocol_rejects_any_method_change(tmp_path, name):
    value = json.loads(REAL_PROTOCOL_PATH.read_text())
    MUTATIONS[name](value)
    path = tmp_path / "protocol.json"
    path.write_text(json.dumps(value))
    with pytest.raises(P.MatrixError):
        P.load_protocol(path)


# ---------------------------------------------------------------- parsing and selection

def test_two_field_parse_is_exact_and_rebuilds_identity():
    passage = "  Line one.\n\nLine two mentions Question: inline and Passage: too.  "
    row = squad_row("p1", "test", "dev", "A", passage, "Who wrote it?")
    first, second, first_hash, input_hash = data.parse_fields(row, "squad")
    assert (first, second) == (passage, "Who wrote it?")
    assert (first_hash, input_hash) == (row["context_hash"], row["input_hash"])
    premise = anli_row("u1", "holdout", "test", "R2", "A premise.", "A hypothesis.")
    assert data.parse_fields(premise, "anli")[:2] == ("A premise.", "A hypothesis.")


@pytest.mark.parametrize("case", ["prefix", "second_delimiter", "empty_question", "blank_passage", "input_hash",
                                  "swapped_fields", "anli_group", "wrong_task_prefix"])
def test_two_field_parse_refuses_ambiguity_and_identity_drift(case):
    row = squad_row("p1", "test", "dev", "A", "A passage.", "A question?")
    if case == "prefix":
        row["state"] = row["state"].replace("Passage:\n", "Context:\n", 1)
    elif case == "second_delimiter":
        row = squad_row("p1", "test", "dev", "A", "A passage.\n\nQuestion:\nInjected", "A question?")
    elif case == "empty_question":
        row = squad_row("p1", "test", "dev", "A", "A passage.", "   ")
    elif case == "blank_passage":
        row = squad_row("p1", "test", "dev", "A", " \n ", "A question?")
    elif case == "input_hash":
        row["input_hash"] = "0" * 64
    elif case == "swapped_fields":
        row["state"] = "Passage:\nA question?\n\nQuestion:\nA passage."
    elif case == "anli_group":
        row = anli_row("u1", "holdout", "test", "R1", "A premise.", "A hypothesis.")
        row["group_id"] = "anli:premise:" + "f" * 64
    else:
        row = anli_row("u1", "holdout", "test", "R1", "A premise.", "A hypothesis.")
        with pytest.raises(P.MatrixError):
            data.parse_fields(row, "squad")
        return
    with pytest.raises(P.MatrixError):
        data.parse_fields(row, "anli" if case == "anli_group" else "squad")


def _pool(task, per_stratum):
    rows, gold = [], {}
    for position, stratum in enumerate(STRATA[task]):
        for i in range(per_stratum):
            label = stratum.split("/")[-1]
            sid = f"{task}:s{position}-{i:04d}"
            rows.append({"sample_id": sid, "stratum": stratum, "label": label, "round": stratum.split("/")[0]})
            gold[sid] = label
    return rows, gold


@pytest.mark.parametrize("task,per_stratum", [("squad", 1000), ("anli", 200)])
def test_selection_is_nested_stratified_order_free_and_matches_the_oracle(task, per_stratum):
    rows, gold = _pool(task, per_stratum)
    chosen = data.select(rows, task)
    oracle = oracle_selection(rows, gold, task)
    for budget in (400, 1600):
        ids = [r["sample_id"] for r in chosen[budget]]
        assert ids == oracle[budget] == sorted(ids)
        assert [sum(r["stratum"] == s for r in chosen[budget]) for s in STRATA[task]] == P.quotas(task, budget)
    assert {r["sample_id"] for r in chosen[400]} < {r["sample_id"] for r in chosen[1600]}
    again = data.select(list(reversed(rows)), task)
    assert all([r["sample_id"] for r in again[b]] == [r["sample_id"] for r in chosen[b]] for b in (400, 1600))


def test_quotas_and_insufficient_strata():
    assert P.quotas("squad", 400) == [200, 200] and P.quotas("squad", 1600) == [800, 800]
    assert P.quotas("anli", 400) == [45] * 4 + [44] * 5 and P.quotas("anli", 1600) == [178] * 7 + [177] * 2
    rows, _ = _pool("anli", 200)
    short = [r for r in rows if not (r["stratum"] == "R1/entailment" and r["sample_id"].endswith(("8", "9")))]
    assert sum(r["stratum"] == "R1/entailment" for r in short) < 178
    with pytest.raises(P.MatrixError, match="Insufficient"):
        data.select(short, "anli")


def test_overlap_counts_every_identity_key():
    left = [{"sample_id": "a", "group_id": "g1", "first_text_hash": "c1", "input_hash": "i1"}]
    right = [{"sample_id": "a", "group_id": "g1", "first_text_hash": "c1", "input_hash": "i2"}]
    assert data.overlaps(left, right) == {"sample_id": 1, "group_id": 1, "first_text_hash": 1, "input_hash": 0}


# ---------------------------------------------------------------- TF-IDF and pair descriptor

def test_tfidf_vocabulary_comes_only_from_its_own_training_fields():
    protocol, _ = P.load_protocol()
    passages = [f"shared passage trainword{i}" for i in range(4)]
    questions = [f"question qtok{i}" for i in range(4)]
    vectorizer, terms, idf, documents = features.fit_tfidf(passages[:2], questions[:2], protocol)
    assert documents == 4 and {"trainword0", "trainword1", "qtok1", "shared passage"} <= set(terms)
    assert not {"trainword2", "trainword3", "qtok3", "evalonly"} & set(terms)
    fields = features.tfidf_fields(vectorizer, ["evalonly zzz", "trainword0 evalonly"])
    assert features.zero_rows(fields) == 1 and fields[1].nnz == 1


def test_pair_descriptor_blocks_normalization_and_zero_rows():
    u = sp.csr_matrix(np.array([[0.6, 0.8, 0.0], [0.0, 0.0, 0.0], [1.0, 0.0, 0.0]]))
    v = sp.csr_matrix(np.array([[0.0, 0.6, 0.8], [0.0, 0.0, 0.0], [1.0, 0.0, 0.0]]))
    descriptor = features.pair_sparse(u, v)
    a, b = u.toarray(), v.toarray()
    raw = np.hstack([a, b, np.abs(a - b), a * b])
    expected = np.divide(raw, np.linalg.norm(raw, axis=1, keepdims=True), out=np.zeros_like(raw),
                         where=np.linalg.norm(raw, axis=1, keepdims=True) > 0)
    assert descriptor.shape == (3, 12) and np.allclose(descriptor.toarray(), expected, atol=1e-15)
    assert features.zero_rows(descriptor) == 1 and descriptor[1].nnz == 0
    assert np.allclose(features.pair_dense(a[[0, 2]], b[[0, 2]]), expected[[0, 2]], atol=1e-15)
    with pytest.raises(P.MatrixError):
        features.pair_dense(a, b)  # dense field vectors may never be zero


def test_independent_tfidf_replay_matches_the_fitted_transform():
    protocol, _ = P.load_protocol()
    train = ["Hello, World! Hello again.", "naïve café — ÉCOLE École", "Résumé résumé RESUME résumés",
             "tabs\tand\nnew lines  spaces", "123 456 123-456 x y"]
    vectorizer, terms, idf, _ = features.fit_tfidf(train, list(reversed(train)), protocol)
    texts = train + ["unseen words only", "a b c", "HELLO world café 123"]
    fitted = features.tfidf_fields(vectorizer, texts)
    replayed = features.replay_tfidf(texts, terms, idf, features.vectorizer_options(protocol))
    assert np.array_equal(fitted.indptr, replayed.indptr) and np.array_equal(fitted.indices, replayed.indices)
    assert np.max(np.abs(fitted.data - replayed.data)) <= 1e-12


# ---------------------------------------------------------------- MiniLM chunking and pooling

@pytest.mark.parametrize("length,expected", [(1, [1]), (253, [253]), (254, [254]), (255, [254, 1]),
                                             (508, [254, 254]), (509, [254, 254, 1]), (600, [254, 254, 92]),
                                             (789, [254, 254, 254, 27])])
def test_chunk_plan_covers_every_token_exactly_once(length, expected):
    ids = list(range(1000, 1000 + length))
    blocks = features.plan_chunks(ids, 254)
    assert [len(b) for b in blocks] == expected and [t for b in blocks for t in b] == ids


def test_chunk_plan_refuses_empty_sequences():
    with pytest.raises(P.MatrixError):
        features.plan_chunks([], 254)


def _expected_field(ids, *, normalize_chunks=False, weight_specials=False):
    blocks = [ids[i:i + 254] for i in range(0, len(ids), 254)]
    total = np.zeros(384)
    for block in blocks:
        mean = TABLE[[101, *block, 102]].astype(np.float64).mean(axis=0)
        if normalize_chunks:
            mean = mean / np.linalg.norm(mean)
        total += (len(block) + 2 * weight_specials) * mean
    return total / np.linalg.norm(total)


def test_encode_chunked_weights_raw_chunk_means_by_content_tokens_and_masks_padding():
    lengths = [5, 254, 255, 600, 789, 31] + [7 + i % 13 for i in range(40)]
    token_lists = [[1000 + (7 * i + j) % 4000 for j in range(n)] for i, n in enumerate(lengths)]
    calls = []

    def run(ids, mask, types):
        assert ids.dtype == np.int64 and ids.shape[0] <= 32 and ids.shape[1] <= 256
        calls.append((ids.copy(), mask.copy(), types.copy()))
        return TABLE[ids]

    vectors, report = features.encode_chunked(token_lists, run, P.MINILM_AGGREGATION, 384)
    for ids, vector in zip(token_lists, vectors):
        expected = _expected_field(ids)
        assert np.allclose(vector, expected, atol=1e-5)
        if len(ids) > 254:  # the test can tell the declared rule from the two nearby alternatives
            assert not np.allclose(_expected_field(ids, normalize_chunks=True), expected, atol=1e-3)
            assert not np.allclose(_expected_field(ids, weight_specials=True), expected, atol=1e-4)
    assert report["chunk_count"] == sum(math.ceil(n / 254) for n in lengths)
    assert len(calls) == math.ceil(report["chunk_count"] / 32) and report["max_model_tokens"] == 256
    for ids, mask, types in calls:
        for row in range(ids.shape[0]):
            n = int(mask[row].sum())
            assert ids[row, 0] == 101 and ids[row, n - 1] == 102 and (ids[row, n:] == 0).all()
            assert (mask[row, :n] == 1).all() and (mask[row, n:] == 0).all()
        assert (types == 0).all()
    seen = sorted(int(t) for ids, mask, _ in calls for row in range(ids.shape[0])
                  for t in ids[row, 1:int(mask[row].sum()) - 1])
    assert seen == sorted(t for ids in token_lists for t in ids)


def test_single_chunk_field_equals_publisher_pooling():
    ids = FakeTokenizer().content("A short hand authored sentence for the pooling check.")
    vectors, _ = features.encode_chunked([ids], lambda i, m, t: TABLE[i], P.MINILM_AGGREGATION, 384)
    reference = legacy.mean_pool(TABLE[[101, *ids, 102]][None], np.ones((1, len(ids) + 2), dtype=np.int64))
    assert np.allclose(vectors[0], reference[0], atol=1e-6)


class _DriftTokenizer(FakeTokenizer):
    def encode(self, text, add_special_tokens=True):
        ids = self.content(text)
        return FakeEncoding([101, *ids] if add_special_tokens else ids)


class _OverflowTokenizer(FakeTokenizer):
    def encode(self, text, add_special_tokens=True):
        encoding = super().encode(text, add_special_tokens)
        encoding.overflowing = [FakeEncoding([1])]
        return encoding


class _SilentTokenizer(FakeTokenizer):
    def encode(self, text, add_special_tokens=True):
        return FakeEncoding([101, 102] if add_special_tokens else [])


def test_tokenizer_template_overflow_and_empty_fields_are_refused():
    assert features.content_ids(FakeTokenizer(), ["fine text"], 101, 102) == [FakeTokenizer().content("fine text")]
    for tokenizer, texts in ((_DriftTokenizer(), ["fine text"]), (_OverflowTokenizer(), ["fine text"]),
                             (FakeTokenizer(), ["   "]), (_SilentTokenizer(), ["nonempty"])):
        with pytest.raises(P.MatrixError):
            features.content_ids(tokenizer, texts, 101, 102)
    assert features.special_ids(FakeTokenizer(), P.MINILM_AGGREGATION) == (101, 102, 0)

    class WrongCls(FakeTokenizer):
        def token_to_id(self, token):
            return 100 if token == "[CLS]" else super().token_to_id(token)

    with pytest.raises(P.MatrixError):
        features.special_ids(WrongCls(), P.MINILM_AGGREGATION)


def test_onnx_signature_is_checked():
    assert features.check_session_signature(FakeSession())

    class Pooled(FakeSession):
        def get_outputs(self):
            return [FakeNode("pooler_output", "tensor(float)")]

    class Int32(FakeSession):
        def get_inputs(self):
            return [FakeNode("input_ids", "tensor(int32)"), FakeNode("attention_mask"), FakeNode("token_type_ids")]

    for session in (Pooled(), Int32()):
        with pytest.raises(P.MatrixError):
            features.check_session_signature(session)


# ---------------------------------------------------------------- classifier, mapping, replay

def test_binary_model_maps_its_single_sigmoid_row_to_the_protocol_order():
    rng = np.random.default_rng(0)
    x = rng.normal(size=(200, 6))
    y = np.where(x @ rng.normal(size=6) + .3 * rng.normal(size=200) > 0, "yes", "no")
    order = ["yes", "no"]  # deliberately unlike sklearn's sorted classes ["no", "yes"]
    classifier, fitted = model.fit_logistic(x, y, order, dict(P.CLASSIFIER))
    assert fitted["classes"] == ["no", "yes"] and fitted["coef"].shape == (1, 6)
    replayed = model.replay_probabilities(fitted["classes"], fitted["coef"], fitted["intercept"], x, order)
    assert np.max(np.abs(model.sklearn_probabilities(classifier, x, order) - replayed)) <= 1e-12
    z = x @ fitted["coef"][0] + fitted["intercept"][0]
    assert np.allclose(replayed[:, 0], 1 / (1 + np.exp(-z)), atol=1e-12)  # P(classes_[1] == "yes")
    rows = model.prediction_rows([f"id{i}" for i in range(200)], replayed, order)
    assert [r["predicted_label"] for r in rows] == list(classifier.predict(x))
    sparse = model.replay_probabilities(fitted["classes"], fitted["coef"], fitted["intercept"], sp.csr_matrix(x), order)
    assert np.allclose(sparse, replayed, atol=1e-12)


def test_multiclass_model_reorders_softmax_columns_to_the_protocol_order():
    rng = np.random.default_rng(1)
    order = ["entailment", "neutral", "contradiction"]
    x = rng.normal(size=(300, 5))
    y = np.asarray(order)[np.argmax(x @ rng.normal(size=(5, 3)) + .5 * rng.normal(size=(300, 3)), axis=1)]
    classifier, fitted = model.fit_logistic(x, y, order, dict(P.CLASSIFIER))
    assert fitted["classes"] == ["contradiction", "entailment", "neutral"] and fitted["coef"].shape == (3, 5)
    replayed = model.replay_probabilities(fitted["classes"], fitted["coef"], fitted["intercept"], x, order)
    native = classifier.predict_proba(x)
    for label in order:
        assert np.allclose(replayed[:, order.index(label)], native[:, list(classifier.classes_).index(label)], atol=1e-12)
    rows = model.prediction_rows([f"id{i}" for i in range(300)], replayed, order)
    assert [r["predicted_label"] for r in rows] == list(classifier.predict(x))


def test_convergence_failure_blocks_instead_of_silently_continuing(monkeypatch):
    rng = np.random.default_rng(2)
    x, y = rng.normal(size=(120, 40)), np.asarray(["a", "b"] * 60)
    with pytest.raises(P.MatrixError, match="did not converge"):
        model.fit_logistic(x, y, ["a", "b"], dict(P.CLASSIFIER, max_iter=1))
    from sklearn.linear_model import LogisticRegression
    original = LogisticRegression.fit

    def exhausted(self, *args, **kwargs):
        result = original(self, *args, **kwargs)
        self.n_iter_ = np.asarray([self.max_iter])
        return result

    monkeypatch.setattr(LogisticRegression, "fit", exhausted)
    with pytest.raises(P.MatrixError, match="max_iter"):
        model.fit_logistic(x, y, ["a", "b"], dict(P.CLASSIFIER))


def test_prediction_rows_tie_rule_and_row_checks():
    assert model.prediction_rows(["a"], [[0.5, 0.5]], ["answerable", "unanswerable"])[0]["predicted_label"] == "answerable"
    assert model.prediction_rows(["a"], [[.25, .5, .25]], ["e", "n", "c"])[0]["predicted_label"] == "n"
    for bad in ([[0.7, 0.4]], [[float("nan"), 1.0]], [[-0.1, 1.1]]):
        with pytest.raises(P.MatrixError):
            model.prediction_rows(["a"], bad, ["x", "y"])
    rows = model.prediction_rows(["a", "b"], [[.9, .1], [.2, .8]], ["x", "y"])
    model.check_prediction_rows(rows, ["a", "b"], ["x", "y"], "fixture")
    for broken, ids in ((rows + rows[:1], ["a", "b"]), (rows[::-1], ["a", "b"]),
                        ([dict(rows[0], predicted_label="y"), rows[1]], ["a", "b"]),
                        ([dict(rows[0], extra=1), rows[1]], ["a", "b"])):
        with pytest.raises(P.MatrixError):
            model.check_prediction_rows(broken, ids, ["x", "y"], "fixture")


def test_npy_round_trip_needs_no_pickle(tmp_path):
    array = np.arange(12, dtype=np.float64).reshape(3, 4) / 7
    path = tmp_path / "a.npy"
    path.write_bytes(model.npy_bytes(array))
    assert np.array_equal(model.load_npy(path), array)
    assert model.npy_bytes(array) == model.npy_bytes(array.copy())  # deterministic bytes


# ---------------------------------------------------------------- write-once, stages, locks, locations

def test_failed_stage_is_preserved_and_completed_stage_is_never_overwritten(tmp_path):
    with pytest.raises(RuntimeError, match="boom"):
        with P.stage_directory(tmp_path, "fit") as staging:
            (staging / "partial.txt").write_text("kept")
            raise RuntimeError("boom")
    failed = list(tmp_path.glob("fit.failed-*"))
    assert not (tmp_path / "fit").exists() and len(failed) == 1
    assert (failed[0] / "partial.txt").read_text() == "kept"
    assert "boom" in json.loads((failed[0] / "_FAILED.json").read_text())["error"]
    with P.stage_directory(tmp_path, "fit") as staging:
        (staging / "done.txt").write_text("ok")
    with pytest.raises(P.MatrixError):
        with P.stage_directory(tmp_path, "fit"):
            pass
    with pytest.raises(FileExistsError):
        P.write_once(tmp_path / "fit" / "done.txt", b"other")
    assert (tmp_path / "fit" / "done.txt").read_text() == "ok"


def test_output_lock_is_exclusive_and_released(tmp_path):
    with P.output_lock(tmp_path / "out", "first"):
        with pytest.raises(P.MatrixError, match="locked"):
            with P.output_lock(tmp_path / "out", "second"):
                pass
    with P.output_lock(tmp_path / "out", "third"):
        pass


def test_output_must_not_overlap_the_checkout_or_inputs(tmp_path):
    inputs = [tmp_path / "inputs" / "v2"]
    assert P.check_output_location(tmp_path / "out", inputs) == tmp_path / "out"
    for bad in (P.PROJECT / "results" / "x", tmp_path / "inputs" / "v2" / "out", tmp_path / "inputs"):
        with pytest.raises(P.MatrixError):
            P.check_output_location(bad, inputs)


def test_safe_paths_refuse_escape_and_symlinks(tmp_path):
    (tmp_path / "real").mkdir()
    (tmp_path / "link").symlink_to(tmp_path / "real")
    for relative in ("../x", "/abs", "link/x"):
        with pytest.raises(P.MatrixError):
            P.safe_path(tmp_path, relative)


def test_output_overlap_is_checked_after_resolving_symlinked_ancestors(tmp_path):
    real = tmp_path / "real"
    (real / "inputs" / "v2").mkdir(parents=True)
    (tmp_path / "alias").symlink_to(real)
    with pytest.raises(P.MatrixError):  # lexically different, physically inside the input
        P.check_output_location(tmp_path / "alias" / "inputs" / "v2" / "out", [real / "inputs" / "v2"])
    with pytest.raises(P.MatrixError):  # and the reverse spelling
        P.check_output_location(real / "inputs" / "v2" / "out", [tmp_path / "alias" / "inputs" / "v2"])
    assert P.check_output_location(tmp_path / "alias" / "out", [real / "inputs" / "v2"])


def test_matrix_zip_guard_covers_the_file_not_its_whole_directory(tmp_path):
    from decision_study.cpu_matrix import study
    inputs = {"v2_dir": str(tmp_path / "v2"), "v3_dir": str(tmp_path / "v3"), "model_dir": str(tmp_path / "model"),
              "matrix_bundle": str(tmp_path / "downloads" / "matrix.zip")}
    assert P.check_output_location(tmp_path / "downloads" / "cpu-matrix-out", study._input_roots(inputs))
    with pytest.raises(P.MatrixError):  # an output may never contain the pinned ZIP
        P.check_output_location(tmp_path / "downloads", study._input_roots(inputs))


def test_environment_must_equal_the_pinned_cheap_venv(monkeypatch):
    protocol, _ = P.load_protocol()
    assert P.check_environment(protocol)["packages"] == protocol["environment"]
    real = P.metadata.version
    monkeypatch.setattr(P.metadata, "version", lambda name: "0.0.0" if name == "scikit-learn" else real(name))
    with pytest.raises(P.MatrixError, match="pinned cheap-baseline environment"):
        P.check_environment(protocol)
