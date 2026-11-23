"""Real pinned MiniLM on hand-authored text only (no study data, no fitting, no gold). Skips without the cache."""
import os
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("onnxruntime", reason="Use the isolated cheap-baseline environment")
pytest.importorskip("tokenizers", reason="Use the isolated cheap-baseline environment")

from decision_study.cheap_baselines import encoder as legacy  # noqa: E402
from decision_study.cpu_matrix import features, protocol as P, study  # noqa: E402

VALIDATION_ROOT = Path(os.environ.get("DECISION_VALIDATION_ROOT", Path(__file__).resolve().parents[2] / "materials/archive/validation-2026-11-22"))
MODEL = Path(os.environ.get("CPU_MATRIX_MODEL_DIR", VALIDATION_ROOT / "cheap-baselines-2026-11-04/model"))
pytestmark = pytest.mark.skipif(not (MODEL / "onnx" / "model.onnx").is_file(),
                                reason="Pinned all-MiniLM-L6-v2 cache is not present in this checkout")


def test_real_chunked_encoder_matches_publisher_pooling_and_covers_long_text():
    protocol, _ = P.load_protocol()
    texts = list(study.SMOKE_TEXTS)
    vectors, report = features.encode_texts(texts, MODEL, protocol)
    assert vectors.shape == (3, 384) and vectors.dtype == np.float32 and np.isfinite(vectors).all()
    assert np.allclose(np.linalg.norm(vectors, axis=1), 1.0, atol=1e-5)
    assert [len(plan) for plan in report["chunk_lengths"]] == [1, 1, 4]
    assert sum(report["chunk_lengths"][2]) == report["content_lengths"][2] > 3 * 254
    assert report["model_identity"]["revision"] == "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
    reference = legacy.encode(texts[:2], MODEL, protocol)[0]
    assert np.max(np.abs(vectors[:2] - reference)) <= 1e-5
    with pytest.raises(legacy.EncoderError):  # the frozen legacy recipe refuses (never truncates) the long field
        legacy.encode(texts[2:], MODEL, protocol)
    # Same text twice in one call gives the same vector; a paraphrase is closer than an unrelated sentence.
    again, _ = features.encode_texts([texts[0], "The ferry departs at seven and is back before midday on weekdays.",
                                      texts[0], "Granite quarries need careful drainage planning."], MODEL, protocol)
    assert np.array_equal(again[0], again[2])
    assert float(again[0] @ again[1]) > float(again[0] @ again[3])
