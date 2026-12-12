# Independent audit: CLINC TF-IDF-400 baseline

Three read-only scripts recheck the returned `clinc-tfidf400-v1` bundle against its released inputs.
`audit_identity.py` verifies the exact ZIP inventory and CRCs, the three self-hashes, the four frozen
artifact hashes, the freeze, access and evaluation links, the released commit with its three source
files, the source and saved protocol, the five historical input hashes and the pinned package
versions. `audit_metrics.py` checks that the 400 training IDs are exactly the calibration split,
recomputes every reported metric and confusion matrix from the predictions and the Study 1 (V1) gold,
and re-scores the three Study 1 comparators from the 641 config and shard files of the Study 1
archive, matched by sample ID. `replay.py` rebuilds the TF-IDF features, logits, softmax and class
remapping from the saved vocabulary, IDF, coefficients and intercepts and compares all 1,850 labels
and probabilities with the bundle.

The scripts never train a classifier, start a model service, call the project's `fit` or `evaluate`,
or write a new evaluation-access receipt. They do not remeasure the recorded Linux timings, and they
write only to the output paths given on the command line.

## Inputs

1. From the external evidence root, restored and verified as described in section 1 of
   [docs/REPRODUCIBILITY.md](../../../docs/REPRODUCIBILITY.md) and in
   [docs/ARTIFACTS.md](../../../docs/ARTIFACTS.md), with archive hashes in
   [records/BUNDLE_INDEX.json](../../../records/BUNDLE_INDEX.json):
   - `records/bundles/light-baseline-20261105-064105-7fcd28785a06.zip`, the returned bundle;
   - `records/bundles/formal-experiment-20261102-181054-be748917f2f2.zip`, the complete Study 1
     archive, and its extracted data under `results/returned-experiment-2026-11-02-101054/data/`
     (`examples.jsonl`, `gold.json`, `manifest.json`);
   - the Study 2 (V2) prepared files `results/solo-v2-prepared/data/examples.jsonl` and
     `results/solo-v2-prepared/data/fit_gold.json`.
2. The Git objects of source commit `797aff1edfe17d7daaf93551e6cfc236035b6945`, which the scripts read
   with `git show`. Import them once with
   `python3 scripts/restore_audit_history.py --bundle <path>/audit-source-history-2026-11-22.bundle`.
   `audit_identity.py` also compares the three baseline source files in the working tree with their
   recorded hashes, so a checkout whose `decision_study/baselines/` differs from that commit fails the
   identity check; use a separate checkout of the original version in that case.
3. `audit_identity.py` and `audit_metrics.py` use only the Python standard library. `replay.py` needs
   NumPy and was run in the separate baseline environment `.venv-baselines`, built from
   [configs/baseline_cpu_requirements.txt](../../../configs/baseline_cpu_requirements.txt).

## Command

Run from the repository root and without `python -O`, because the checks are assertions. Outputs go
to a new temporary directory, so neither the returned bundle nor the tracked receipts are touched.

```bash
EVIDENCE_ROOT="<evidence-root>"
BASELINE_ARCHIVE="$EVIDENCE_ROOT/records/bundles/light-baseline-20261105-064105-7fcd28785a06.zip"
AUDIT_OUT=$(mktemp -d)
AUDIT_CODE=reports/light-baseline-2026-11-04/audit

python3 "$AUDIT_CODE/audit_identity.py" \
  --bundle "$BASELINE_ARCHIVE" --repo "$PWD" \
  --artifact-root "$EVIDENCE_ROOT" --output "$AUDIT_OUT/identity-audit.json"
python3 "$AUDIT_CODE/audit_metrics.py" \
  --bundle "$BASELINE_ARCHIVE" --repo "$PWD" \
  --artifact-root "$EVIDENCE_ROOT" --output "$AUDIT_OUT/metrics-audit.json"
.venv-baselines/bin/python "$AUDIT_CODE/replay.py" \
  --bundle "$BASELINE_ARCHIVE" --repo "$PWD" \
  --examples "$EVIDENCE_ROOT/results/returned-experiment-2026-11-02-101054/data/examples.jsonl" \
  --output "$AUDIT_OUT/replay-audit.json"
```

## Outputs and acceptance

The three runs write `identity-audit.json`, `metrics-audit.json` and `replay-audit.json`, the
counterparts of the receipts tracked one level up ([identity-audit.json](../identity-audit.json),
[metrics-audit.json](../metrics-audit.json), [replay-audit.json](../replay-audit.json)). A script that
finds a mismatch stops with an assertion error; a passing run writes `"status": "PASS"`.

For the cross-platform replay the pass condition is that all 1,850 labels match and the largest
absolute probability error is at most `1e-12`; the accepted receipt records 4.44×10⁻¹⁶. Machine and
environment fields, local input paths and the smallest floating-point differences can change with the
replay environment, so byte identity of the JSON across machines is not required.

At acceptance on 2026-11-04 the three scripts were re-executed from their permanent location and
produced receipts byte-identical to the tracked ones, as recorded in
[records/light-baseline-acceptance-2026-11-04.json](../../../records/light-baseline-acceptance-2026-11-04.json).
The original Chinese version of this README is preserved at tag `course-submission-2026-11-22`
(<https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/reports/light-baseline-2026-11-04/audit/README.md>).
