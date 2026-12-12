# Independent audit: CLINC TF-IDF-1600 and frozen MiniLM baselines

Four scripts recheck the complete `clinc-cheap-v1` bundle that was returned from the node.
`audit_identity.py` verifies the 15 ZIP members and CRCs, the three self-hashes, the 12 frozen
artifact hashes, the freeze, access and evaluation chain, the released commit with its eight source,
script and dependency files, the protocol, the five project inputs, the two prepared inputs, the eight
encoder files on disk and the 24 package versions. `audit_metrics.py` checks that the calibration 400
is an exact subset of the 1,600-input training file, recomputes every metric, confusion matrix and
paired count for the three new classifiers, and re-scores TF-IDF-400 and the Study 1 (V1) comparators
from their original archives. `replay.py` rebuilds the TF-IDF transform and the logits, softmax and
class remapping of the three saved classifiers and compares all 5,550 labels and probabilities; its
tokenizer pass only verifies the stored token counts. `audit_encoder.py` runs the fixed ONNX encoder
again on the CPU over all 3,450 inputs and compares the replayed embeddings, and the labels the two
saved MiniLM heads give for them, with the original matrix and predictions.

The scripts never fit a classifier, tune anything or call the production `fit` or `evaluate`. The
encoder replay is the only step that executes a model, and it writes back neither features nor
evaluation results. The recorded Linux timings are not remeasured.

## Inputs

1. From the external evidence root, restored and verified as described in section 1 of
   [docs/REPRODUCIBILITY.md](../../../docs/REPRODUCIBILITY.md) and in
   [docs/ARTIFACTS.md](../../../docs/ARTIFACTS.md), with archive hashes in
   [records/BUNDLE_INDEX.json](../../../records/BUNDLE_INDEX.json):
   - `records/bundles/cheap-baselines-20261105-073350-7f00178c7bd1.zip`, the returned bundle;
   - `records/bundles/light-baseline-20261105-064105-7fcd28785a06.zip`, the original TF-IDF-400 bundle;
   - `records/bundles/formal-experiment-20261102-181054-be748917f2f2.zip`, the complete Study 1
     archive, and its extracted data under `results/returned-experiment-2026-11-02-101054/data/`;
   - the Study 2 (V2) prepared files under `results/solo-v2-prepared/data/`;
   - the training-only prepared directory `results/cheap-baselines-prepared/` (`train1600.jsonl` and
     `manifest.json`).
2. A model directory holding the eight encoder files pinned in
   [configs/clinc_cheap_protocol.json](../../../configs/clinc_cheap_protocol.json), downloaded from
   `sentence-transformers/all-MiniLM-L6-v2` at revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`.
   The command below uses the ignored repository directory `.validation/cheap-baselines-2026-11-04/model`,
   which is also the default tokenizer location of `replay.py`. Input paths can point elsewhere as long
   as every SHA-256 is unchanged.
3. The Git objects of source commit `1b70899bbcf15ee686df04b36e0c333a2fc21e5c`, which the scripts read
   with `git show`. Import them once with
   `python3 scripts/restore_audit_history.py --bundle <path>/audit-source-history-2026-11-22.bundle`.
   If the scientific source in the working tree has changed since that commit, run the audit from a
   separate checkout of the original version.
4. `audit_identity.py` and `audit_metrics.py` use only the Python standard library. `replay.py` and
   `audit_encoder.py` use NumPy, tokenizers and ONNX Runtime from the separate CPU environment
   `.venv-cheap-baselines`, built from
   [configs/cheap_baseline_requirements.txt](../../../configs/cheap_baseline_requirements.txt).

## Command

Run from the repository root and without `python -O`, because the identity checks are assertions.
Outputs go to a new temporary directory.

```bash
EVIDENCE_ROOT="<evidence-root>"
BASELINE_ARCHIVE="$EVIDENCE_ROOT/records/bundles/cheap-baselines-20261105-073350-7f00178c7bd1.zip"
PREPARED_DIR="$EVIDENCE_ROOT/results/cheap-baselines-prepared"
MODEL_DIR="$PWD/.validation/cheap-baselines-2026-11-04/model"
AUDIT_CODE=reports/cheap-baselines-2026-11-04/audit
AUDIT_OUT=$(mktemp -d)

python3 "$AUDIT_CODE/audit_identity.py" \
  --bundle "$BASELINE_ARCHIVE" --repo "$PWD" --artifact-root "$EVIDENCE_ROOT" \
  --prepared-dir "$PREPARED_DIR" --model-dir "$MODEL_DIR" --output "$AUDIT_OUT/identity.json"
python3 "$AUDIT_CODE/audit_metrics.py" \
  --bundle "$BASELINE_ARCHIVE" --repo "$PWD" --artifact-root "$EVIDENCE_ROOT" \
  --prepared-dir "$PREPARED_DIR" --output "$AUDIT_OUT/metrics.json"
.venv-cheap-baselines/bin/python "$AUDIT_CODE/replay.py" \
  --bundle "$BASELINE_ARCHIVE" --repo "$PWD" --artifact-root "$EVIDENCE_ROOT" \
  --prepared-dir "$PREPARED_DIR" --tokenizer "$MODEL_DIR/tokenizer.json" --output "$AUDIT_OUT/replay.json"
.venv-cheap-baselines/bin/python "$AUDIT_CODE/audit_encoder.py" \
  --bundle "$BASELINE_ARCHIVE" --repo "$PWD" --prepared-dir "$PREPARED_DIR" \
  --examples "$EVIDENCE_ROOT/results/returned-experiment-2026-11-02-101054/data/examples.jsonl" \
  --model-dir "$MODEL_DIR" --output "$AUDIT_OUT/encoder.json"
```

## Outputs and acceptance

The four runs write `identity.json`, `metrics.json`, `replay.json` and `encoder.json`, which correspond
to the tracked receipts [identity-audit.json](../identity-audit.json),
[metrics-audit.json](../metrics-audit.json), [replay-audit.json](../replay-audit.json) and
[encoder-audit.json](../encoder-audit.json). A script that finds a mismatch stops with an assertion
error; a passing run writes `"status": "PASS"`.

Input paths, environment fields and small floating-point differences can change the receipt bytes
from one machine to another, so acceptance rests on the recorded numerical tolerances and on complete
label agreement. The classifier replay requires all 5,550 labels to match and every probability to
agree within `1e-12`. The encoder replay allows a float32 absolute difference of `1e-5`; the accepted
receipt records no row over that tolerance, a largest difference of 2.98e−7 and no label change in
either MiniLM head. A passing ONNX replay on a Mac does not stand in for the original Linux timings and
leaves the hash of the original embedding matrix unchanged.

At acceptance on 2026-11-04 the identity, metrics and parameter-replay scripts were re-executed and
produced byte-identical receipts, and the final encoder script and its receipt were copied into this
folder without changes, as recorded in
[records/cheap-baselines-acceptance-2026-11-04.json](../../../records/cheap-baselines-acceptance-2026-11-04.json).
The original Chinese version of this README is preserved at tag `course-submission-2026-11-22`
(<https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/reports/cheap-baselines-2026-11-04/audit/README.md>).
