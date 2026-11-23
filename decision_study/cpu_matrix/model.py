"""Fixed logistic regression, explicit label mapping, pickle-free arrays and independent probability replay."""
from __future__ import annotations

import io
import math
import time
import warnings

import numpy as np

from .protocol import MatrixError, require


def fit_logistic(matrix, labels, label_order, settings):
    """Fit the fixed recipe with one thread; any ConvergenceWarning or n_iter >= max_iter blocks the run."""
    from sklearn.exceptions import ConvergenceWarning
    from sklearn.linear_model import LogisticRegression
    from threadpoolctl import threadpool_limits
    labels = list(labels)
    require(len(labels) == matrix.shape[0] and set(labels) == set(label_order),
            "Training labels must align with rows and cover every class")
    classifier = LogisticRegression(**settings)
    with threadpool_limits(limits=1), warnings.catch_warnings():
        warnings.simplefilter("error", ConvergenceWarning)
        started = time.perf_counter()
        try:
            classifier.fit(matrix, labels)
        except ConvergenceWarning as exc:
            raise MatrixError(f"Logistic regression did not converge (max_iter={settings['max_iter']}); "
                              "the run is blocked and its artifacts are preserved") from exc
        seconds = time.perf_counter() - started
    classes = [str(c) for c in classifier.classes_]
    require(len(classes) == len(label_order) and sorted(classes) == sorted(label_order), "Classifier classes differ")
    iterations = [int(x) for x in np.ravel(classifier.n_iter_)]
    require(max(iterations) < settings["max_iter"], f"Classifier reached max_iter={settings['max_iter']}: not converged")
    rows = 1 if len(classes) == 2 else len(classes)
    coef = np.ascontiguousarray(classifier.coef_, dtype=np.float64)
    intercept = np.ascontiguousarray(classifier.intercept_, dtype=np.float64)
    require(coef.shape == (rows, matrix.shape[1]) and intercept.shape == (rows,), "Unexpected coefficient shape")
    require(np.isfinite(coef).all() and np.isfinite(intercept).all(), "Non-finite coefficients")
    return classifier, {"classes": classes, "coef": coef, "intercept": intercept, "n_iter": iterations,
                        "fit_seconds": seconds}


def sklearn_probabilities(classifier, matrix, label_order):
    from threadpoolctl import threadpool_limits
    with threadpool_limits(limits=1):
        probabilities = np.asarray(classifier.predict_proba(matrix), dtype=np.float64)
    classes = [str(c) for c in classifier.classes_]
    return probabilities[:, [classes.index(label) for label in label_order]]


def replay_probabilities(classes, coef, intercept, matrix, label_order):
    """Probabilities from saved arrays only: binary sigmoid for classes[1], otherwise softmax; protocol order."""
    from scipy.special import expit
    classes = [str(c) for c in classes]
    coef, intercept = np.asarray(coef, dtype=np.float64), np.asarray(intercept, dtype=np.float64)
    require(len(classes) == len(label_order) and sorted(classes) == sorted(label_order), "Saved classes differ")
    scores = np.asarray(matrix @ coef.T, dtype=np.float64) + intercept
    if len(classes) == 2:
        require(coef.shape[0] == 1 and intercept.shape == (1,), "Binary model must store one coefficient row")
        positive = expit(scores[:, 0])
        by_class = np.column_stack([1.0 - positive, positive])
    else:
        require(coef.shape[0] == len(classes) and intercept.shape == (len(classes),), "Multiclass rows differ")
        shifted = scores - scores.max(axis=1, keepdims=True)
        exponentials = np.exp(shifted)
        by_class = exponentials / exponentials.sum(axis=1, keepdims=True)
    return by_class[:, [classes.index(label) for label in label_order]]


def first_argmax(values):
    return max(range(len(values)), key=values.__getitem__)


def prediction_rows(sample_ids, probabilities, label_order):
    probabilities = np.asarray(probabilities, dtype=np.float64)
    require(probabilities.shape == (len(sample_ids), len(label_order)), "Prediction matrix shape differs")
    rows = []
    for sid, vector in zip(sample_ids, probabilities):
        values = [float(x) for x in vector]
        check_probabilities(values, sid)
        rows.append({"sample_id": sid, "probabilities": values, "predicted_label": label_order[first_argmax(values)]})
    return rows


def check_probabilities(values, sid):
    require(all(isinstance(x, float) and math.isfinite(x) and 0.0 <= x <= 1.0 for x in values)
            and abs(sum(values) - 1.0) <= 1e-9, f"Invalid probability vector for {sid}")


def check_prediction_rows(rows, sample_ids, label_order, label):
    """Exact ID order, valid probabilities and the fixed first-argmax label for every stored prediction."""
    require([r.get("sample_id") for r in rows] == list(sample_ids), f"{label}: prediction IDs/order differ")
    for row in rows:
        require(set(row) == {"sample_id", "probabilities", "predicted_label"}, f"{label}: prediction schema differs")
        values = row["probabilities"]
        require(isinstance(values, list) and len(values) == len(label_order), f"{label}: probability width differs")
        check_probabilities(values, row["sample_id"])
        require(row["predicted_label"] == label_order[first_argmax(values)], f"{label}: argmax label differs")
    return rows


def compare_replay(rows, replayed, label_order, label, tolerance=1e-12):
    replayed = np.asarray(replayed, dtype=np.float64)
    stored = np.asarray([r["probabilities"] for r in rows], dtype=np.float64)
    require(stored.shape == replayed.shape, f"{label}: replay shape differs")
    difference = float(np.max(np.abs(stored - replayed))) if stored.size else 0.0
    require(difference <= tolerance, f"{label}: replayed probabilities differ by {difference:.3e}")
    require([r["predicted_label"] for r in rows] == [label_order[first_argmax(list(v))] for v in replayed],
            f"{label}: replayed labels differ")
    return difference


def npy_bytes(array):
    buffer = io.BytesIO()
    np.save(buffer, np.ascontiguousarray(array), allow_pickle=False)
    return buffer.getvalue()


def load_npy(path):
    return np.load(path, allow_pickle=False)
