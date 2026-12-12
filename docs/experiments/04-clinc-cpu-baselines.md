# CLINC CPU baselines with TF-IDF and frozen MiniLM classifiers

Study 1 (V1) compared three 4B LLMs on the CLINC150 banking task (15 banking intents plus out-of-scope,
OOS). The CPU baselines, the cheap classification baselines of the project plan, asked what quality a
supervised classifier reaches on the same 16-class task with a fixed label budget and how much CPU
training and batch-prediction time it needs. Two experiments each fixed their recipes in a
machine-readable protocol before the node run. `clinc-tfidf400-v1` fitted TF-IDF features with
logistic regression on 400 labels. `clinc-cheap-v1` added TF-IDF on 1,600 labels and frozen MiniLM
(all-MiniLM-L6-v2) embeddings with 400 or 1,600 labels, to compare features at equal budgets and
budgets at equal features. Both are retrospective, because earlier analyses had already viewed the
Study 1 test and stress inputs, and both were accepted on 2026-11-04 (America/Los_Angeles) after
independent audits.

## Setup

| Item | Setting |
|---|---|
| Conditions | TF-IDF-400 (`clinc-tfidf400-v1`); TF-IDF-1600, MiniLM-400 and MiniLM-1600 (`clinc-cheap-v1`). One fixed recipe per condition; the second experiment used TF-IDF-400 as a historical reference without refitting it. |
| Training data | Calibration 400: the Study 1 calibration split, 20 per banking intent plus 100 OOS (25% OOS), with labels from the Study 2 (V2) fitting file. Full 1,600: the official CLINC banking training data (15 × 100) plus the official `oos_train` set (100), 6.25% OOS; it contains the calibration 400 and 60 earlier engineering-development texts, and shares no sample ID or normalized text with the evaluation pools. |
| Evaluation data | Validation 400 (diagnostic only), main test 600 (450 banking + 150 OOS), OOS-only stress 850 (recall only), historical mixed stress 1,300 (the 450 main-test banking inputs plus the 850 OOS inputs). 1,850 predictions per condition, 7,400 in all. |
| TF-IDF features | Word unigrams and bigrams, lowercase, token pattern `(?u)\b\w\w+\b`, no stop words, no feature cap, raw term frequency, smoothed IDF, L2 row normalization, fitted on the training texts only |
| MiniLM features | `sentence-transformers/all-MiniLM-L6-v2` at revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, unquantized ONNX, attention-mask mean pooling and L2 normalization, 384 dimensions, at most 256 tokens with longer inputs rejected and never truncated; one shared pass over the 3,450 training and evaluation inputs |
| Classifier | Multinomial logistic regression, L2, `C=1`, `lbfgs`, `tol=1e-4`, `max_iter=1000`, intercept, no class weights; a convergence warning counts as a failure |
| Comparators | Study 1 predictions of Kev-4B, Qwen3.5-4B and StartLux-4B (StartLux-Decision-v1.1-4B-Instant), matched by sample ID |
| Metrics | Accuracy, 16-class macro-F1, banking accuracy, OOS precision, recall and F1, confusion matrices; the OOS-only pool is reported as recall |
| Primary endpoint and decision rule | Main-test accuracy with paired counts, descriptive only; no significance, equivalence or non-inferiority test and no decision rule |
| Frozen before the gold was read | Vocabulary, IDF, coefficients, training IDs, parameters, environment and all predictions. Evaluation verified the freeze, wrote an evaluation-access receipt and only then read the Study 1 gold. Validation selected no parameter or threshold, and a changed recipe would have needed a new protocol identity and output directory. |
| Seeds and sampling | Seed 6998; the Study 1 sample IDs and label order were kept and nothing was resampled |
| Intervals | None computed |
| Hardware and runtime | Linux x86_64 CPU, Python 3.11.5, one thread, no GPU; ONNX Runtime 1.31.1 on `CPUExecutionProvider` with batch size 32 for the encoder |
| Protocol files | [configs/clinc_tfidf400_protocol.json](../../configs/clinc_tfidf400_protocol.json) and [configs/clinc_cheap_protocol.json](../../configs/clinc_cheap_protocol.json); package pins in [configs/baseline_cpu_requirements.txt](../../configs/baseline_cpu_requirements.txt) (7 packages) and [configs/cheap_baseline_requirements.txt](../../configs/cheap_baseline_requirements.txt) (24 packages) |
| Code | `decision_study/baselines/` at commit `797aff1`; `decision_study/cheap_baselines/` at commit `1b70899` |

## How it was run

Both experiments ran on the CPU of the remote Linux node from `<source-checkout>`, a clean clone pinned
to the delivered commit, while `<runtime-root>` held the Study 1 inputs and the earlier environments.
Neither needed a GPU allocation of its own.

1. Before each node run, software tests on artificial full-size fixtures and a preflight on the real
   inputs checked the data roles and source hashes without opening the Study 1 gold (27 tests and 4
   detected mutations for the first experiment; 65 tests and 9 detected mutations for the second).
   The preparation records are
   [records/light-baseline-preparation-2026-11-04.json](../../records/light-baseline-preparation-2026-11-04.json)
   and [records/cheap-baselines-preparation-2026-11-04.json](../../records/cheap-baselines-preparation-2026-11-04.json).
2. TF-IDF-400 used a separate CPU environment and one launcher:

   ```bash
   cd <source-checkout>
   <runtime-root>/.venv-controller/bin/python -m venv .venv-baselines
   .venv-baselines/bin/python -m pip install -r configs/baseline_cpu_requirements.txt
   .venv-baselines/bin/python -m pip check
   bash scripts/run_light_baseline.sh run \
     --v1-dir <runtime-root>/results/solo-v1 \
     --v2-dir <source-checkout>/results/solo-v2 \
     --output-dir <runtime-root>/results/aux-clinc-tfidf400-v1
   ```

   `run` fits and freezes, evaluates and exports in sequence. `fit` and `evaluate` with the same three
   paths run the stages separately, and a final `run` verifies and reuses their outputs before writing
   `exports/light_baseline_bundle.zip`. The script reads only the two input directories, initializes no
   session and loads no LLM.
3. The three conditions of `clinc-cheap-v1` ran from one entry point:

   ```bash
   bash scripts/run_cheap_baseline_suite.sh <runtime-root>
   ```

   It checks that the worktree is clean, creates `.venv-cheap-baselines` with the controller's Python
   (3.11–3.13), installs the pinned binary wheels (the ONNX Runtime Linux wheel needs x86_64 and glibc
   2.28 or later), downloads and prepares the training-only data from the pinned CLINC source, downloads
   and verifies the eight MiniLM files (about 90.9 MB), runs the preflight, fits the three conditions
   and then freezes, evaluates and exports. After printing `RESULT BUNDLE` it leaves
   `<runtime-root>/results/aux-clinc-cheap-v1/exports/cheap_baseline_bundle.zip`. For diagnosis the
   stages run one at a time through `bash scripts/run_cheap_baselines.sh` with the subcommands
   `prepare`, `download-model`, `preflight`, `fit`, `evaluate` and `bundle` (`--help` lists the
   arguments); `preflight` checks data, dependencies and model identity without fitting or reading the
   gold.
4. Both launchers verify and reuse complete outputs on a repeated call. A hash mismatch, a convergence
   failure, an incomplete output or an identity change stops the run and keeps the directory, and the
   freeze, the access receipt and the locks are never deleted to force a rerun.
5. The returned bundles were archived by SHA-256 as
   `records/bundles/light-baseline-20261105-064105-7fcd28785a06.zip` and
   `records/bundles/cheap-baselines-20261105-073350-7f00178c7bd1.zip`. Independent scripts that import
   no production code then checked identity, recomputed all metrics, replayed the saved classifier
   parameters and, for MiniLM, replayed the ONNX encoder; their receipts are in the two report folders
   and the acceptance records are
   [records/light-baseline-acceptance-2026-11-04.json](../../records/light-baseline-acceptance-2026-11-04.json)
   and [records/cheap-baselines-acceptance-2026-11-04.json](../../records/cheap-baselines-acceptance-2026-11-04.json).
   The rerun commands are in [reports/light-baseline-2026-11-04/audit/README.md](../../reports/light-baseline-2026-11-04/audit/README.md)
   and [reports/cheap-baselines-2026-11-04/audit/README.md](../../reports/cheap-baselines-2026-11-04/audit/README.md).

The original Chinese protocols and runbooks are preserved at tag `course-submission-2026-11-22`:
[LIGHT_BASELINE_PROTOCOL_ZH.md](https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/docs/LIGHT_BASELINE_PROTOCOL_ZH.md),
[RUN_LIGHT_BASELINE_ZH.md](https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/docs/RUN_LIGHT_BASELINE_ZH.md),
[CHEAP_BASELINES_PROTOCOL_ZH.md](https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/docs/CHEAP_BASELINES_PROTOCOL_ZH.md)
and [RUN_CHEAP_BASELINES_ZH.md](https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/docs/RUN_CHEAP_BASELINES_ZH.md).

## Deviations and incidents

1. No protocol was revised after it was fixed, and each experiment returned one complete bundle; the
   bundle index lists no diagnostic or partial bundle for either.
2. In both bundles the saved protocol JSON differs in bytes from the source config and parses to
   identical content, which the identity audits recorded as a serialization difference.
3. During acceptance the TF-IDF-400 report was revised to clarify the Qwen3.5-4B supervision and to
   update its scope header before the independent report review passed.
4. The ONNX encoder replay on a Mac differed from the original Linux embeddings by at most 2.98e−7 and
   changed no label of either MiniLM head; the original matrix and predictions stayed in place.

## Results and evidence

Main-test accuracy was 73.83% for TF-IDF-400, 84.50% for TF-IDF-1600, 90.67% for MiniLM-400 and 93.17%
for MiniLM-1600, against 93.50% for StartLux-4B in Study 1. MiniLM-1600 had higher banking accuracy
(95.11% against 91.78%) and lower OOS recall (87.33% against 98.67%) than StartLux-4B, and moving from
400 to 1,600 labels raised main-test accuracy and lowered mixed-stress accuracy for both feature types.
The reports are [reports/light-baseline-2026-11-04/README.md](../../reports/light-baseline-2026-11-04/README.md)
and [reports/cheap-baselines-2026-11-04/README.md](../../reports/cheap-baselines-2026-11-04/README.md), and
the data are the `summary.csv` files and `metrics-audit.json` receipts in those two folders.

[All experiments](../EXPERIMENTS.md)
