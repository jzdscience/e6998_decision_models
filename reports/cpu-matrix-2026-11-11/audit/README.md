# Independent audit: SQuAD and ANLI CPU completion

Two standalone scripts re-check the formal CPU bundle (SHA-256
`89bf19f06b31545246650467ce65acd1c3428364ae6a6e7f440d89739ce17d9a`, 54,211,276 bytes, 113 ZIP members)
without importing the project implementation. The hashes of both scripts and of every numerical receipt are
in [../AUDIT_MANIFEST.json](../AUDIT_MANIFEST.json), and the formal acceptance is
[records/cpu-matrix-2026-11-11-acceptance.json](../../../records/cpu-matrix-2026-11-11-acceptance.json). The raw
bundle, texts, training labels, features and models stay outside Git.

1. `recompute.py` uses only the standard library and NumPy. Before it opens the accepted direct-matrix ZIP,
   which remains the only source of test gold, it validates the approved protocol SHA-256, the complete
   inventory of frozen files, the source snapshot and the freeze, access and evaluation chain. It then checks
   the training selections against the independent oracle and recomputes the accuracy, macro-F1, confusion
   matrices and ANLI per-round results of the 12 cells, the 6 StartLux reference cells and the 36 paired
   intervals, comparing each with the saved evaluation.
2. `replay_parameters.py` also uses SciPy, and neither scikit-learn nor the project code. It fits no model
   and opens no test gold, evaluation file or external ZIP. It rebuilds the TF-IDF vocabularies, IDF vectors
   and field vectors independently from each budget's training texts and replays all 36,800 probabilities
   and labels from the saved coefficients and intercepts. It accepts the formal run directory or a new
   directory extracted from the bundle after checking member paths and hashes.

Neither script re-encodes text with MiniLM; the parameter replay reads the saved field embeddings and checks
their alignment, shape, dtype and unit norms, and the implementation's self-audit
([../evidence/internal-audit.json](../evidence/internal-audit.json)) re-encoded 128 fields as a spot check.
This is a retrospective quality analysis with fixed classifiers and measures no serving performance. The 40
earlier LLM intervals and the 36 CPU intervals of this run are separate families, both uncorrected for
multiplicity.

## Inputs

| Input | Path | Identity |
|---|---|---|
| Formal CPU bundle | `<evidence-root>/records/bundles/cpu-matrix-formal-20261112-89bf19f06b31.zip` | SHA-256 `89bf19f06b31545246650467ce65acd1c3428364ae6a6e7f440d89739ce17d9a` |
| Direct-matrix bundle (evaluation inputs, test gold, StartLux predictions) | `<evidence-root>/records/bundles/direct-matrix-formal-20261112-045015-689c0b68f5cb.zip` | SHA-256 `689c0b68f5cb4fa094568ece96aea064e32de58aa8b78eea469db17a7e6875a2` |
| Frozen protocol | `configs/cpu_matrix_protocol.json` in this repository | SHA-256 `5cec1a95ab196356ce3f4f280a55d01a0a0ddcc675dd4cf83700c4b331a5fe04` |
| Approved freeze file | `freeze.json` of the run (checked by both scripts) | file SHA-256 `9259708f4b97718d443b5fa678428c1a855586217e7a2287f95b725d43f032db`, freeze hash `cc23a5f023afbeb08b66e84afcebe43a2822fd59873c158ad66be66c8b338bb5` |
| Training-selection oracle | `<evidence-root>/records/audits/cpu-matrix-2026-11-11/expected-training.json` | SHA-256 `f9da817a84b706f8d25c22d0aace5676947ffea159dad6887e1a9acaa668b489` |
| Run directory (parameter replay) | `<evidence-root>/results/aux-cpu-matrix-v1`, or a freshly extracted copy of the bundle | Its frozen files must match the freeze file |
| Environment | `.venv-cheap-baselines`, whose packages match [configs/cheap_baseline_requirements.txt](../../../configs/cheap_baseline_requirements.txt) and include NumPy and SciPy | Script SHA-256 values in `AUDIT_MANIFEST.json` |

## Command

Run the commands from the repository root; both scripts refuse an output file that already exists, so each
run needs a new output path.

```bash
EVIDENCE_ROOT=<evidence-root>
.venv-cheap-baselines/bin/python -I -B reports/cpu-matrix-2026-11-11/audit/recompute.py \
  --bundle "$EVIDENCE_ROOT/records/bundles/cpu-matrix-formal-20261112-89bf19f06b31.zip" \
  --matrix-bundle "$EVIDENCE_ROOT/records/bundles/direct-matrix-formal-20261112-045015-689c0b68f5cb.zip" \
  --protocol configs/cpu_matrix_protocol.json \
  --expected-protocol-sha256 5cec1a95ab196356ce3f4f280a55d01a0a0ddcc675dd4cf83700c4b331a5fe04 \
  --approved-freeze-sha256 9259708f4b97718d443b5fa678428c1a855586217e7a2287f95b725d43f032db \
  --training-oracle "$EVIDENCE_ROOT/records/audits/cpu-matrix-2026-11-11/expected-training.json" \
  --out /tmp/cpu-matrix-independent-new.json
```

`recompute.py` also accepts `--output-dir <completed-run-root>` in place of `--bundle`; in that case the
report must be written outside the run directory. The parameter replay, here run on the existing run
directory:

```bash
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
.venv-cheap-baselines/bin/python -I -B reports/cpu-matrix-2026-11-11/audit/replay_parameters.py \
  --run-dir "$EVIDENCE_ROOT/results/aux-cpu-matrix-v1" \
  --expected-freeze-hash cc23a5f023afbeb08b66e84afcebe43a2822fd59873c158ad66be66c8b338bb5 \
  --expected-freeze-sha256 9259708f4b97718d443b5fa678428c1a855586217e7a2287f95b725d43f032db \
  --output /tmp/cpu-matrix-parameter-replay-new.json
```

## Outputs and acceptance

The audit passes when both scripts exit with status 0: `recompute.py` writes a report with status `PASS`
(equal values for the 12 cells, the 6 references and the 36 intervals, within an absolute tolerance of
1e-12 for floating-point values), and `replay_parameters.py` writes status
`PASS_INDEPENDENT_PARAMETER_REPLAY` with identical labels for all 36,800 predictions. Any mismatch raises an
audit failure and a non-zero exit status, and no report is written.

Both scripts passed at acceptance, and their receipts are copied into `../evidence/`:

| Receipt | Content |
|---|---|
| [../evidence/independent-metrics.json](../evidence/independent-metrics.json) | Report of `recompute.py`: protocol, freeze, access and evaluation hashes, training fingerprints, the 12 cells, 6 references and 36 intervals |
| [../evidence/metrics-execution.json](../evidence/metrics-execution.json) | Execution record of `recompute.py` (exit status 0, script and report SHA-256, the SHA-256 of `matrix.csv`, `comparisons.csv` and `anli-per-round.csv`, original bundle unchanged) |
| [../evidence/metrics-negative-controls.json](../evidence/metrics-negative-controls.json) | Two negative controls on isolated copies of the bundle |
| [../evidence/parameter-replay.json](../evidence/parameter-replay.json) | Report of `replay_parameters.py`: 84 frozen artifacts verified, 36,800 predictions replayed, largest probability difference 3.33e-16 |

In the two negative controls, the correct count of `minilm1600-squad2` was changed from 2,362 to 2,363 in
one isolated ZIP, and the lower end of the S2 interval for MiniLM-1600 minus MiniLM-400 was raised by 0.01 in
another. In each copy the evaluation and the outer manifest were re-sealed while the approved freeze and the
frozen predictions stayed byte-identical, and both runs stopped with exit status 1 at the matching numeric
comparison. The original bundle was not modified. The entry point for re-running the fit itself is
`scripts/run_cpu_matrix.sh`, described in the experiment documentation and in the report
[../README.md](../README.md).
