# SQuAD and ANLI CPU completion

After the direct-accuracy matrix completion, paper Table 2 still had twelve empty cells, the CPU rows on
SQuAD 2.0 answerability (S1, the Study 1 (V1) test split; S2, the Study 2 (V2) holdout) and on the ANLI test
of Study 3 (V3). The original CLINC150 baseline protocols had trained and evaluated the CPU classifiers on
CLINC150 alone, so those cells had never been evaluated. Protocol `cpu-matrix-v1` defined separate training
pools, text-pair features and scoring for the two new tasks, while the four CLINC150 CPU cells, the 20 LLM
cells and all routing and serving results stayed unchanged. The extension is retrospective, because all
three evaluation sets had been scored in earlier studies; isolation holds for this run only, in which every
classifier and prediction was frozen before the first test-label read. The protocol was approved before the
formal fit, the run took place on a local Mac CPU, and the results were accepted on 2026-11-11.

## Setup

| Item | Setting |
|---|---|
| Data and splits | The evaluation sets are S1 2,000 (35 official dev articles), S2 4,000 (57 previously unused official train articles) and ANLI test 3,200 (2,854 normalised premise groups), read from the accepted direct-matrix bundle with pinned member hashes. The training pools hold SQuAD 2,000 rows (Study 2 calibration 1,000 and validation 1,000, 347 official train articles, half answerable, all used for fitting only) and ANLI 1,800 rows (Study 3 calibration, 200 per round and label, 1,352 premise groups) |
| Models | Four recipes (TF-IDF-400, TF-IDF-1600, MiniLM-400 and MiniLM-1600), each a text-pair descriptor with logistic regression; 8 fits (4 recipes × 2 tasks), one SQuAD classifier per recipe scoring both S1 and S2, 12 cells and 36,800 predictions. The references are the StartLux-4B (StartLux-Decision-v1.1-4B-Instant) and StartLux-9B per-ID predictions from the direct-accuracy matrix |
| Features | Two text fields per input (passage and question, or premise and hypothesis) combined as `L2([u, v, \|u−v\|, u∘v])`. TF-IDF uses the CLINC options with vocabulary and IDF fitted per task and budget on that budget's training fields; MiniLM (all-MiniLM-L6-v2, revision `1110a243…`, ONNX on the CPU, one thread, batch 32) uses chunks of at most 254 content tokens, raw chunk means weighted by content tokens and one L2 normalisation, with no truncation |
| Classifier | Logistic regression, `C=1`, L2, `lbfgs`, `tol=1e-4`, `max_iter=5000`, intercept, no class weights, `random_state=6998`, one thread; a convergence warning or reaching `max_iter` blocks the run |
| Metrics | Accuracy over the fixed n, macro-F1, per-label precision, recall and F1, confusion matrices, ANLI per-round accuracy as a diagnostic |
| Primary endpoint and decision rule | None. The 36 comparisons listed before fitting (24 CPU minus StartLux-4B or StartLux-9B, 6 MiniLM minus TF-IDF at a matched budget, 6 budget 1,600 minus 400 within a family) are descriptive and unadjusted, with about 2 of 36 expected to exclude zero by chance; they support no equivalence, significance-winner, routing, serving or general CPU-capability claim |
| Frozen before data | The protocol (status `approved_before_formal_fitting`, SHA-256 `5cec1a95…`), the selection rule and the four selected training sets (ID fingerprints in the protocol, matched by an oracle written before fitting), the features, the classifier settings and the comparison list. `freeze.json` hashes every file of `prepared/`, `preflight/`, `features/` and `fit/`, and `evaluate` re-hashes them and writes `evaluation-access.json` before first reading the gold |
| Seeds and sampling | Training rows ranked by `sha256("6998\|cpu-matrix-v1\|<task>\|<sample_id>")` within strata (two labels for SQuAD, three rounds × three labels for ANLI), with `divmod` quotas and nested prefixes so the 400 rows lie inside the 1,600; `random_state=6998` for the classifier |
| Intervals | Paired percentile cluster bootstrap of the pooled question-weighted accuracy difference, 2,000 replicates, seed 6998, over 35 articles (S1), 57 articles (S2) and 2,854 premise groups (ANLI); conditional on the single fitted model per condition |
| Hardware and runtime | Local Mac CPU (Darwin arm64), CPython 3.13.3, scikit-learn 1.9.1, onnxruntime 1.31.1, NumPy 2.3.5, BLAS and inference single-threaded, no GPU; batch timings 67.8 s for the shared encoding and 3.4 s for fitting and prediction |
| Protocol file | [configs/cpu_matrix_protocol.json](../../configs/cpu_matrix_protocol.json) (`cpu-matrix-v1`, revision 1) |
| Code package | `decision_study/cpu_matrix/`, uncommitted at run time (recorded commit `5db9d56`); the bundle's `code/` holds the 22 hash-verified source files that ran; entry point `scripts/run_cpu_matrix.sh`, which uses the `.venv-cheap-baselines` interpreter and sets all thread counts to 1; tests in `tests/test_cpu_matrix_*.py` |

## How it was run

1. The inputs were the existing `.venv-cheap-baselines` environment, whose 24 package versions match
   [configs/cheap_baseline_requirements.txt](../../configs/cheap_baseline_requirements.txt), the eight pinned
   MiniLM files (kept in the ignored directory `.validation/cheap-baselines-2026-11-04/model` of the
   checkout), the Study 2 and Study 3 prepared directories and the direct-matrix bundle. The output went to a
   new empty directory outside the source tree, the inputs and the model directory. The protocol hash and the
   new tests were checked first:

   ```bash
   cd <repo>
   shasum -a 256 configs/cpu_matrix_protocol.json
   .venv-cheap-baselines/bin/python -m pytest -q tests/test_cpu_matrix_units.py \
     tests/test_cpu_matrix_lifecycle.py tests/test_cpu_matrix_real_smoke.py
   ```

2. The first segment ran up to the freeze and read no test label:

   ```bash
   OUT=<evidence-root>/results/aux-cpu-matrix-v1
   caffeinate -i bash scripts/run_cpu_matrix.sh run --output-dir "$OUT" \
     --v2-dir <evidence-root>/results/solo-v2-prepared \
     --v3-dir <evidence-root>/results/solo-v3-prepared \
     --matrix-bundle <evidence-root>/records/bundles/direct-matrix-formal-20261112-045015-689c0b68f5cb.zip \
     --model-dir <repo>/.validation/cheap-baselines-2026-11-04/model \
     --stop-after fit | tee <run-log>.json
   ```

   `prepare` checked the pinned inputs, parsed the text fields, selected the training rows and ran the
   leakage checks (all four overlap counts 0). `preflight` counted 20,736 unique fields, 21,083 chunks and
   332 multi-chunk fields (longest 789 tokens in 4 chunks) and ran a handwritten encoding smoke test.
   `encode` produced the shared `[20736, 384]` MiniLM matrix, and `fit` trained the 8 classifiers, wrote the
   36,800 predictions, replayed them from the saved artefacts and wrote `freeze.json`. Each stage writes to a
   private staging directory, renames it on success, keeps a failed stage as `<stage>.failed-<time>-<pid>`,
   holds an exclusive lock on the output directory and stops if the protocol, source, environment or encoder
   identity differs from the one recorded by `prepare`.
3. At the review gate the freeze file was hashed (`shasum -a 256 "$OUT/freeze.json"`, together with
   `bash scripts/run_cpu_matrix.sh status --output-dir "$OUT"`), and its SHA-256
   `9259708f4b97718d443b5fa678428c1a855586217e7a2287f95b725d43f032db` was approved before evaluation. An
   independent input acceptance with 25,287 checks had passed before the fit.
4. The second segment evaluated, self-audited and exported:

   ```bash
   bash scripts/run_cpu_matrix.sh evaluate --output-dir "$OUT"
   bash scripts/run_cpu_matrix.sh audit --output-dir "$OUT"
   bash scripts/run_cpu_matrix.sh bundle --output-dir "$OUT"
   ```

   `evaluate` re-hashed the frozen artefacts, wrote `evaluation-access.json`, read the gold from the
   direct-matrix bundle and wrote the 12 cells, 6 StartLux references and 36 intervals. `audit` replayed
   every probability from the saved parameters, rebuilt TF-IDF with an independent analyser, refitted the
   8 classifiers deterministically, re-encoded 128 fields as a spot check and rescored against the gold.
   `bundle` wrote `exports/cpu_matrix_bundle.zip` with a per-member hash manifest and the hash-verified source
   under `code/`, without gold. Repeating any stage on a completed directory only verifies it
   (`VERIFIED_EXISTING`).
5. Acceptance relied on two independent scripts that import no project code,
   `reports/cpu-matrix-2026-11-11/audit/recompute.py` (numerical recomputation from the bundles) and
   `reports/cpu-matrix-2026-11-11/audit/replay_parameters.py` (TF-IDF rebuilt from the training texts and all 36,800 probabilities replayed
   from the saved parameters, largest difference 3.33e-16), plus two numeric negative controls. Their
   commands are in [reports/cpu-matrix-2026-11-11/audit/README.md](../../reports/cpu-matrix-2026-11-11/audit/README.md),
   and the receipt is [records/cpu-matrix-2026-11-11-acceptance.json](../../records/cpu-matrix-2026-11-11-acceptance.json).

## Deviations and incidents

1. Revision 1 of the protocol was approved before `prepare`, and against the review draft only its `status`
   field changed. Before any formal fit, the chunk aggregation rule (raw chunk means, content-token weights,
   one L2 normalisation) and `max_iter=5000` replaced the provisional wording of the task description
   (normalising each chunk first, `max_iter=1000`).
2. A bookkeeping assertion on an approval status string failed, and the shell then launched the fit as
   planned, so the approval record for the fit was completed after the fit had started. The methods, the
   predictions and the timing of the gold read were unchanged.
3. An empty-output-directory check was briefly added to the source during encoding and restored to the
   reviewed bytes before fitting; the encoding process had already loaded the original module.
4. The implementation was uncommitted when it ran (recorded commit `5db9d56`,
   `experiment_files_committed: false`), and the bundle carries the 22 hash-verified source files that ran.
5. Testing found 139 relevant tests passing and 41 isolated mutants caught. The first full-repository run
   had 587 passed, 1 failed, 14 skipped and 64 subtests; the failing node-runtime recovery rehearsal test
   found an ignored `__pycache__` in its temporary clone because Python wrote bytecode, and a targeted rerun
   with `python -B` passed. The original full-suite invocation is not recorded as passing.

## Results and evidence

The classifiers scored 52.10–59.05% on S1 and S2 and 34.25–36.00% on ANLI (most frequent class 33.44%); the
24 differences from StartLux-4B and StartLux-9B ran from −32.725 to −42.4375 points, all intervals below zero
with the closest upper end at −28.66, while MiniLM-1600 answered 559 of 600 CLINC150 queries against 561 for
StartLux-4B. The report is
[reports/cpu-matrix-2026-11-11/README.md](../../reports/cpu-matrix-2026-11-11/README.md), the data are in
[matrix.csv](../../reports/cpu-matrix-2026-11-11/matrix.csv),
[comparisons.csv](../../reports/cpu-matrix-2026-11-11/comparisons.csv) and
[anli-per-round.csv](../../reports/cpu-matrix-2026-11-11/anli-per-round.csv), and the acceptance record is
[records/cpu-matrix-2026-11-11-acceptance.json](../../records/cpu-matrix-2026-11-11-acceptance.json).

[All experiments](../EXPERIMENTS.md)
