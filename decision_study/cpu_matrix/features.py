"""Feature builders: per-budget TF-IDF field vectors, chunked frozen MiniLM field vectors, the shared pair descriptor.

The MiniLM path reuses the frozen legacy encoder's identity check, tokenizer loader and CPU session loader
read-only; the legacy 256-token ``encode()`` recipe is not used and not modified. Long fields are covered by
consecutive nonoverlapping chunks; raw chunk means are combined with content-token weights and normalized once.
"""
from __future__ import annotations

from collections import Counter
import hashlib
import math
import re
import time

import numpy as np

from ..cheap_baselines import encoder as legacy
from .protocol import require


def text_sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- pair descriptor

def pair_dense(u, v):
    """L2([u, v, |u-v|, u*v]) per row in float64; field vectors must be nonzero."""
    u, v = np.asarray(u, dtype=np.float64), np.asarray(v, dtype=np.float64)
    require(u.ndim == 2 and u.shape == v.shape, "Pair fields must be aligned matrices")
    descriptor = np.concatenate([u, v, np.abs(u - v), u * v], axis=1)
    norms = np.linalg.norm(descriptor, axis=1, keepdims=True)
    require(np.isfinite(descriptor).all() and np.isfinite(norms).all() and (norms > 0).all(),
            "Dense pair descriptor is non-finite or zero")
    return descriptor / norms


def l2_rows_sparse(matrix):
    """Row-wise L2 normalization of a CSR matrix; all-zero rows stay zero."""
    import scipy.sparse as sp
    matrix = sp.csr_matrix(matrix, dtype=np.float64, copy=True)
    matrix.eliminate_zeros()
    matrix.sort_indices()
    lengths = np.diff(matrix.indptr)
    squares = np.bincount(np.repeat(np.arange(matrix.shape[0]), lengths), weights=matrix.data ** 2,
                          minlength=matrix.shape[0])
    norms = np.sqrt(squares)
    require(np.isfinite(matrix.data).all() and np.isfinite(norms).all(), "Non-finite sparse descriptor")
    matrix.data = matrix.data / np.repeat(norms, lengths)
    return matrix


def pair_sparse(u, v):
    """Sparse L2([u, v, |u-v|, u*v]); never densified."""
    import scipy.sparse as sp
    u, v = sp.csr_matrix(u, dtype=np.float64), sp.csr_matrix(v, dtype=np.float64)
    require(u.shape == v.shape, "Pair fields must be aligned matrices")
    descriptor = sp.hstack([u, v, abs(u - v), u.multiply(v)], format="csr").astype(np.float64)
    require(descriptor.shape == (u.shape[0], 4 * u.shape[1]), "Sparse pair descriptor has the wrong width")
    return l2_rows_sparse(descriptor)


def zero_rows(matrix):
    return int((np.diff(matrix.indptr) == 0).sum())


# ---------------------------------------------------------------- TF-IDF

def vectorizer_options(protocol):
    options = dict(protocol["tfidf"]["options"])
    options["ngram_range"] = tuple(options["ngram_range"])
    return options


def fit_tfidf(train_a, train_b, protocol):
    """One shared vocabulary/IDF on the 2N training field texts of one task and budget."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    documents = [*train_a, *train_b]
    require(documents and all(isinstance(d, str) and d.strip() for d in documents), "TF-IDF needs nonempty fields")
    vectorizer = TfidfVectorizer(**vectorizer_options(protocol), dtype=np.float64)
    vectorizer.fit(documents)
    terms = [str(term) for term in vectorizer.get_feature_names_out()]
    require(len(terms) == len(vectorizer.vocabulary_) and all(vectorizer.vocabulary_[t] == i for i, t in enumerate(terms)),
            "TF-IDF vocabulary order is inconsistent")
    idf = np.asarray(vectorizer.idf_, dtype=np.float64)
    require(idf.shape == (len(terms),) and np.isfinite(idf).all() and (idf >= 1).all(), "Invalid IDF vector")
    return vectorizer, terms, idf, len(documents)


def tfidf_fields(vectorizer, texts):
    matrix = vectorizer.transform(list(texts)).tocsr().astype(np.float64)
    matrix.sort_indices()
    return matrix


def analyze(text, options):
    """Independent re-implementation of the fixed word analyzer (lowercase, token regex, n-grams)."""
    tokens = re.compile(options["token_pattern"]).findall(text.lower())
    low, high = options["ngram_range"]
    grams = []
    for n in range(low, high + 1):
        grams.extend(" ".join(tokens[i:i + n]) for i in range(len(tokens) - n + 1))
    return grams


def replay_tfidf(texts, terms, idf, options):
    """TF-IDF field vectors from the saved vocabulary/IDF without sklearn: raw counts x IDF, then row L2."""
    import scipy.sparse as sp
    require(not options["sublinear_tf"] and not options["binary"] and options["norm"] == "l2"
            and options["use_idf"] and options["lowercase"] and options["strip_accents"] is None
            and options["stop_words"] is None and options["analyzer"] == "word", "Replay supports the fixed options only")
    index = {term: i for i, term in enumerate(terms)}
    data, indices, indptr = [], [], [0]
    for text in texts:
        counts = Counter(gram for gram in analyze(text, options) if gram in index)
        columns = sorted(index[gram] for gram in counts)
        values = np.asarray([counts[terms[c]] * idf[c] for c in columns], dtype=np.float64)
        if len(values):
            values = values / math.sqrt(float(np.dot(values, values)))
        data.extend(values.tolist())
        indices.extend(columns)
        indptr.append(len(indices))
    return sp.csr_matrix((np.asarray(data, dtype=np.float64), np.asarray(indices, dtype=np.int32),
                          np.asarray(indptr, dtype=np.int64)), shape=(len(texts), len(terms)))


# ---------------------------------------------------------------- MiniLM

def verify_model(model_dir, protocol):
    """Pinned weights, tokenizer and publisher pooling configuration (legacy identity check, read-only)."""
    return legacy.verify(model_dir, protocol)


def legacy_encode(texts, model_dir, protocol):
    """The frozen publisher-pooling encoder (256-token cap), used only for the single-chunk smoke comparison."""
    return legacy.encode(list(texts), model_dir, protocol)[0]


def load_tokenizer(model_dir):
    root = legacy._root(model_dir)
    return legacy._load_tokenizer(legacy._path(root, "tokenizer.json"))


def check_session_signature(session):
    inputs = {node.name: node.type for node in session.get_inputs()}
    require(inputs == {"input_ids": "tensor(int64)", "attention_mask": "tensor(int64)",
                       "token_type_ids": "tensor(int64)"}
            and [node.name for node in session.get_outputs()] == ["last_hidden_state"],
            "ONNX input/output signature differs from the fixed encoder")
    return session


def load_session(model_dir, threads):
    """Pinned ONNX model on CPUExecutionProvider only (legacy loader), with the fixed input/output signature."""
    root = legacy._root(model_dir)
    return check_session_signature(legacy._load_session(legacy._path(root, "onnx/model.onnx"), threads))


def special_ids(tokenizer, aggregation):
    expected = aggregation["special_token_ids"]
    found = {name: tokenizer.token_to_id(token) for name, token in aggregation["special_tokens"].items()}
    require(found == expected, f"Tokenizer special-token IDs differ: {found}")
    probe = tokenizer.encode("", add_special_tokens=True)
    require(list(probe.ids) == [expected["cls"], expected["sep"]], "Tokenizer single-sequence template changed")
    return expected["cls"], expected["sep"], expected["pad"]


def content_ids(tokenizer, texts, cls_id, sep_id, batch=256):
    """Untruncated content IDs; each templated encoding must equal [CLS] + content + [SEP]."""
    result = []
    for start in range(0, len(texts), batch):
        part = list(texts[start:start + batch])
        require(all(isinstance(t, str) and t.strip() for t in part), "Empty field text is not permitted")
        plain = tokenizer.encode_batch(part, add_special_tokens=False)
        templated = tokenizer.encode_batch(part, add_special_tokens=True)
        require(len(plain) == len(templated) == len(part), "Tokenizer dropped inputs")
        for p, t in zip(plain, templated):
            ids = list(p.ids)
            require(ids, "A nonempty field produced no content tokens")
            require(not p.overflowing and not t.overflowing, "Tokenizer overflow; truncation is not permitted")
            n = len(ids) + 2
            require(list(t.ids) == [cls_id, *ids, sep_id] and list(t.type_ids) == [0] * n
                    and list(t.attention_mask) == [1] * n, "Tokenizer template differs from [CLS] content [SEP]")
            result.append(ids)
    return result


def plan_chunks(ids, limit):
    """Consecutive nonoverlapping blocks of at most ``limit`` IDs that rebuild ``ids`` exactly."""
    ids = list(ids)
    require(ids, "Cannot chunk an empty token sequence")
    require(isinstance(limit, int) and limit >= 1, "Chunk limit must be a positive integer")
    blocks = [ids[i:i + limit] for i in range(0, len(ids), limit)]
    require([token for block in blocks for token in block] == ids and all(1 <= len(b) <= limit for b in blocks),
            "Chunks do not cover every content token exactly once")
    return blocks


def raw_masked_mean(hidden, mask):
    """Attention-mask mean of token states (publisher convention, CLS/SEP included); not normalized."""
    values = np.asarray(hidden, dtype=np.float32)
    mask = np.asarray(mask)
    require(values.ndim == 3 and mask.shape == values.shape[:2] and np.isfinite(values).all()
            and np.isin(mask, (0, 1)).all() and (mask.sum(axis=1) > 0).all(), "Invalid hidden states or attention mask")
    weights = mask.astype(np.float32)[..., None]
    return (values * weights).sum(axis=1) / weights.sum(axis=1)


def encode_chunked(token_lists, run_batch, aggregation, dimension):
    """Field vectors from content IDs: chunk, run in bounded batches, weight raw chunk means, L2 once."""
    limit, max_tokens = aggregation["content_tokens_per_chunk"], aggregation["max_model_tokens"]
    batch_size = aggregation["batch_size"]
    cls_id, sep_id, pad_id = (aggregation["special_token_ids"][k] for k in ("cls", "sep", "pad"))
    require(limit + 2 <= max_tokens and batch_size >= 1, "Invalid chunk settings")
    plans, chunks = [], []
    for text_index, ids in enumerate(token_lists):
        blocks = plan_chunks(ids, limit)
        plans.append([len(block) for block in blocks])
        chunks.extend((len(block) + 2, text_index, chunk_index, block) for chunk_index, block in enumerate(blocks))
    chunks.sort(key=lambda item: item[:3])
    sums = np.zeros((len(token_lists), dimension), dtype=np.float64)
    pooled = [0] * len(token_lists)
    widest, batches = 0, 0
    for start in range(0, len(chunks), batch_size):
        batch = chunks[start:start + batch_size]
        width = max(item[0] for item in batch)
        require(width <= max_tokens, f"Model input of {width} tokens exceeds {max_tokens}")
        ids = np.full((len(batch), width), pad_id, dtype=np.int64)
        mask = np.zeros_like(ids)
        types = np.zeros_like(ids)
        for row, (length, _, _, block) in enumerate(batch):
            ids[row, :length] = [cls_id, *block, sep_id]
            mask[row, :length] = 1
        hidden = np.asarray(run_batch(ids, mask, types))
        require(hidden.shape == (len(batch), width, dimension), "Hidden-state shape differs from the fixed encoder")
        means = raw_masked_mean(hidden, mask)
        for row, (_, text_index, _, block) in enumerate(batch):
            sums[text_index] += len(block) * means[row].astype(np.float64)
            pooled[text_index] += 1
        widest, batches = max(widest, width), batches + 1
    require(pooled == [len(plan) for plan in plans], "Every chunk of every field must be pooled exactly once")
    totals = np.asarray([sum(plan) for plan in plans], dtype=np.float64)
    require(totals.tolist() == [float(len(ids)) for ids in token_lists], "Chunk token totals differ from the fields")
    fields = sums / totals[:, None]
    norms = np.linalg.norm(fields, axis=1, keepdims=True)
    require(np.isfinite(fields).all() and (norms > 0).all(), "Non-finite or zero field vector")
    vectors = np.ascontiguousarray(fields / norms, dtype=np.float32)
    require(np.isfinite(vectors).all() and np.allclose(np.linalg.norm(vectors, axis=1), 1.0, rtol=0, atol=1e-5),
            "Field vectors are not unit length")
    return vectors, {"chunk_count": len(chunks), "batches": batches, "max_model_tokens": widest,
                     "chunk_lengths": plans}


def summarize(keys, lengths, chunk_lengths):
    """Token/chunk coverage over field occurrences ``keys`` (duplicates count as occurrences)."""
    keys = list(keys)
    require(keys, "Empty field inventory")
    values = sorted(lengths[k] for k in keys)
    rank = lambda fraction: values[max(0, math.ceil(fraction * len(values)) - 1)]
    return {"field_occurrences": len(keys), "unique_fields": len(set(keys)), "content_tokens": sum(values),
            "min_content_tokens": values[0], "p50_content_tokens": rank(.5), "p95_content_tokens": rank(.95),
            "p99_content_tokens": rank(.99), "max_content_tokens": values[-1],
            "mean_content_tokens": sum(values) / len(values),
            "chunk_count": sum(len(chunk_lengths[k]) for k in keys),
            "multi_chunk_fields": sum(len(chunk_lengths[k]) > 1 for k in keys),
            "max_chunks_per_field": max(len(chunk_lengths[k]) for k in keys),
            "max_model_tokens": max(max(chunk_lengths[k]) for k in keys) + 2, "discarded_content_tokens": 0}


def tokenize_inventory(texts, model_dir, protocol):
    """Label-free token plan for unique texts: content lengths and chunk lengths (no ONNX session)."""
    aggregation = protocol["minilm_aggregation"]
    tokenizer = load_tokenizer(model_dir)
    cls_id, sep_id, _ = special_ids(tokenizer, aggregation)
    lists = content_ids(tokenizer, texts, cls_id, sep_id)
    limit = aggregation["content_tokens_per_chunk"]
    return [len(ids) for ids in lists], [[len(b) for b in plan_chunks(ids, limit)] for ids in lists]


def encode_texts(texts, model_dir, protocol):
    """Chunked field vectors for unique texts with the pinned CPU encoder; returns (float32 matrix, report)."""
    started = time.perf_counter()
    spec, aggregation = protocol["encoder"], protocol["minilm_aggregation"]
    identity = verify_model(model_dir, protocol)
    tick = time.perf_counter()
    tokenizer = load_tokenizer(model_dir)
    cls_id, sep_id, _ = special_ids(tokenizer, aggregation)
    lists = content_ids(tokenizer, texts, cls_id, sep_id)
    tokenize_seconds = time.perf_counter() - tick
    tick = time.perf_counter()
    session = load_session(model_dir, spec["threads"])
    session_seconds = time.perf_counter() - tick

    def run(ids, mask, types):
        return session.run(["last_hidden_state"], {"input_ids": ids, "attention_mask": mask, "token_type_ids": types})[0]

    tick = time.perf_counter()
    vectors, chunks = encode_chunked(lists, run, aggregation, spec["embedding_dimension"])
    inference_seconds = time.perf_counter() - tick
    require(vectors.shape == (len(texts), spec["embedding_dimension"]), "Encoded matrix shape differs")
    report = {"model_identity": identity, "count": len(texts), "content_lengths": [len(ids) for ids in lists],
              "chunk_lengths": chunks["chunk_lengths"], "chunk_count": chunks["chunk_count"],
              "batches": chunks["batches"], "max_model_tokens": chunks["max_model_tokens"],
              "timing": {"tokenize_seconds": tokenize_seconds, "session_load_seconds": session_seconds,
                         "inference_pool_seconds": inference_seconds,
                         "total_seconds": time.perf_counter() - started}}
    return vectors, report
