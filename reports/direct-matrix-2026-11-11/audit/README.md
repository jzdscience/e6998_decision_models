# Independent audit: direct-accuracy matrix completion

`recompute.py` recomputes the 20 accuracy cells and the 40 paired intervals of the matrix from the original
result ZIP with its own implementation, using only the Python standard library and NumPy. It reads the ZIP
directly and the frozen protocol [configs/direct_matrix_protocol.json](../../../configs/direct_matrix_protocol.json)
from the repository, imports nothing from `decision_study`, runs no model, needs no GPU or network and writes
only to `--output-dir`. The original ZIP, which contains the sealed gold subsets, stays outside Git; its
archive path and SHA-256 are listed in [docs/REPRODUCIBILITY.md](../../../docs/REPRODUCIBILITY.md), section 6,
and in [records/BUNDLE_INDEX.json](../../../records/BUNDLE_INDEX.json).

The script makes five groups of checks.

1. The ZIP's SHA-256 must equal `--expected-bundle-sha256`, whose default is the accepted bundle
   `689c0b68f5cb4fa094568ece96aea064e32de58aa8b78eea469db17a7e6875a2`, and the file passed as `--protocol`
   must have the frozen byte SHA-256 `655aa727dba7650c52a1c77e23d5f611a37f2835ef50d672068fb3e1d7f08d98`.
2. ZIP member names are unique, the formal sample IDs of each evaluation set are unique, and each
   `sealed/<set>-gold.json` in the bundle has the fingerprint pinned in the protocol and covers exactly the
   formal inputs.
3. The row counts and SHA-256 of the 816 prediction shards of the eight new cells are checked, and all
   20,400 predictions are parsed again from the raw responses (the constrained JSON label and
   `finish_reason` for Qwen3.5-9B, the probability distribution and its argmax for Kev-4B and StartLux-9B);
   each parsed result must equal the recorded prediction.
4. The 28,600 reference rows of the 12 historical cells in the bundle must match the hashes pinned in the
   protocol, and their recomputed correct counts must equal the accepted counts in the protocol.
5. The 20 accuracies and 40 paired cluster bootstrap intervals (2,000 replicates, seed 6998,
   `numpy.random.default_rng`) are recomputed and compared with the bundle's `evaluation.json`. Counts must
   match exactly, and point estimates and interval ends within an absolute difference of 1e-14.

The script leaves the runtime binding, the preflight evidence, the completion receipts and the deployment
stop records unchecked; the frozen-code replay and the integrity audit described at the end of this page
cover them.

## Inputs

| Input | Location | Identity |
|---|---|---|
| Formal matrix bundle | `<evidence-root>/records/bundles/direct-matrix-formal-20261112-045015-689c0b68f5cb.zip` | SHA-256 `689c0b68f5cb4fa094568ece96aea064e32de58aa8b78eea469db17a7e6875a2` |
| Frozen protocol | `configs/direct_matrix_protocol.json` in this repository (default of `--protocol`, relative to the working directory) | SHA-256 `655aa727dba7650c52a1c77e23d5f611a37f2835ef50d672068fb3e1d7f08d98` |
| Python environment | Any Python 3 with NumPy; the accepted run used `.venv-lab` with Python 3.13.3 and NumPy 2.5.4 | Script SHA-256 `6b1e50c61d68c6eedb30b4bebff6c228954958daf3f6cebd4a10521d71001d28` |

## Command

Run from the repository root, because the default `--protocol` path is relative to the working directory.
The script creates `--output-dir` and overwrites files of the same name if the directory already exists.

```bash
export EVIDENCE_ROOT=<evidence-root>   # holds records/bundles/
OUT=$(mktemp -d)/direct-matrix-replay
.venv-lab/bin/python -I reports/direct-matrix-2026-11-11/audit/recompute.py \
  --bundle "$EVIDENCE_ROOT/records/bundles/direct-matrix-formal-20261112-045015-689c0b68f5cb.zip" \
  --output-dir "$OUT"
cmp "$OUT/matrix.csv" reports/direct-matrix-2026-11-11/matrix.csv
cmp "$OUT/comparisons.csv" reports/direct-matrix-2026-11-11/comparisons.csv
```

The checks are `assert` statements, which `python -O` would skip, so run the script without `-O`. Any failed
check ends the script with an `AssertionError` and a non-zero exit status.

## Outputs and acceptance

Standard output is a summary without the matrix, intervals or confusion matrices, whose first field is
`"status": "PASS"`. The output directory receives `independent-metrics.json`, `matrix.csv` and
`comparisons.csv`. `independent-metrics.json` records its run time in `reviewed_at`, so its bytes change on
every run, and only the two CSV files are compared byte for byte; silent `cmp` commands mean they match the
tracked files.

The audit passes when the script exits with status 0 after printing PASS and both `cmp` commands report no
difference. On 2026-11-11 the script ran on a local Mac in `.venv-lab` (Python 3.13.3, NumPy 2.5.4) with the
arguments above in about 0.8 s, and both CSV files were byte-identical to this folder's versions. The script
SHA-256 equals that of the copy run at acceptance. Other Python environments with NumPy have not been tried.
The interval ends depend on the sampling sequence of `numpy.random.default_rng(6998)`, so a mismatch of
interval ends under another NumPy version points first to the NumPy version.

[../evidence/metrics-negative-controls.json](../evidence/metrics-negative-controls.json) records two negative
controls from acceptance. In one, the correct count of `startlux9b-clinc` in `evaluation.json` was raised by
1; in the other, the lower end of `clinc:kev4b-minus-startlux4b` was moved by 0.01. Each modified bundle was
run with `--expected-bundle-sha256` pointing at it, and both runs failed with exit status 1 at the intended
comparison while the original bundle stayed unchanged.

The production audit in section 11 of the protocol, `python -m decision_study.direct_matrix audit`, calls
the production scoring and statistics functions and must run in a checkout at the node's commit (`4b4e38a`),
because the run settings bind the source hashes. Its result is
[../evidence/frozen-code-audit.json](../evidence/frozen-code-audit.json):

```bash
.venv-lab/bin/python -m decision_study.direct_matrix audit \
  --bundle <direct_matrix_bundle.zip> \
  --output-dir <new-extraction-dir> \
  --report <report-outside-that-dir>.json
```

`--output-dir` must be a directory that does not yet exist, and `--report` must lie outside it. `recompute.py`
recomputes the same 20 cells and 40 intervals with a separate implementation, and both are PASS. The
integrity audit, with 64,518 assertions over the ZIP members, cell rows and timestamps, deployment stops,
allocation and freeze order, is in [../evidence/integrity-audit.json](../evidence/integrity-audit.json). The
acceptance record
[records/direct-matrix-formal-2026-11-11-acceptance.json](../../../records/direct-matrix-formal-2026-11-11-acceptance.json)
pins the SHA-256 of the script, the CSV files and the evidence receipts.
