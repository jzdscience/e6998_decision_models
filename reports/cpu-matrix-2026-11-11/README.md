# SQuAD and ANLI CPU completion: twelve CPU cells of Table 2 (accepted 2026-11-11)

The four CPU rows of paper Table 2 had values only on CLINC150 (15 banking intents plus out-of-scope, OOS),
because the original baseline protocols trained and evaluated those classifiers on CLINC150 alone. This
retrospective follow-up filled the twelve remaining cells on SQuAD 2.0 answerability, with S1 the
Study 1 (V1) test split of 2,000 questions and S2 the Study 2 (V2) holdout of 4,000, and on the ANLI test of
3,200 items. Four fixed recipes combine TF-IDF or frozen MiniLM (all-MiniLM-L6-v2) text-pair features with
logistic regression trained on 400 or 1,600 task labels. Each recipe was fitted once per task, 8 fits in
all, and each SQuAD classifier scored both S1 and S2. The run produced 36,800 new test predictions on a
local Mac CPU without a GPU and left the four CLINC150 CPU cells, the 20 LLM cells and every routing and
serving result unchanged. It was accepted on 2026-11-11 (America/Los_Angeles; the evidence timestamps are
07:30–07:45 UTC on 2026-11-12).

The classifiers scored 52.10–59.05% on the two class-balanced SQuAD splits and 34.25–36.00% on ANLI, whose
most frequent class covers 33.44% of the items. Against StartLux-4B (StartLux-Decision-v1.1-4B-Instant) and
StartLux-9B on the same inputs, the 24 paired differences range from −32.725 to −42.4375 points, and every
95% paired cluster bootstrap interval lies below zero, the upper end closest to zero being −28.66 for
MiniLM-1600 minus StartLux-4B on S2. On CLINC150, MiniLM-1600 answered 559 of 600 against 561 for
StartLux-4B. The 36 intervals are descriptive, uncorrected for multiplicity and conditional on the single
fitted model per condition.

## Design

| Item | Setting |
|---|---|
| Recipes | `tfidf400` and `tfidf1600`: word unigram and bigram TF-IDF field pairs with 400 or 1,600 task labels; `minilm400` and `minilm1600`: frozen all-MiniLM-L6-v2 field pairs with 400 or 1,600 task labels |
| Fits and cells | 8 fits (4 recipes × 2 tasks), 12 cells and 36,800 predictions; one SQuAD classifier per recipe scores both S1 and S2 |
| SQuAD training pool | 2,000 rows from Study 2's prepared calibration (1,000) and validation (1,000) sets, from 347 official train articles, half of them answerable. The former validation set serves only for fitting, so the protocol has no validation set and no tuning or threshold selection |
| ANLI training pool | 1,800 rows of Study 3 (V3) calibration data (200 per round and label, 1,352 normalised premise groups). The pool inherits Study 3's exclusion of training rows that share a normalised premise or input with any official test round and its handling of duplicates and label conflicts; Study 3's validation (900) and development (90) rows stay unused |
| Labels and selection | Fitting labels from the pinned `data/fit_gold.json` of each prepared set. Rows are ranked by `sha256("6998\|cpu-matrix-v1\|<task>\|<sample_id>")` with `sample_id` breaking ties, within strata (answerable and unanswerable for SQuAD; R1–R3 × entailment, neutral and contradiction for ANLI). Quotas follow `divmod(budget, number of strata)`, with the remainder going to the first strata in order; each stratum contributes a prefix, so the 400 rows are a subset of the 1,600; training order is ascending `sample_id`; TF-IDF and MiniLM of one task and budget use the same rows |
| Evaluation inputs | `data/formal/squad1.jsonl`, `squad2.jsonl` and `anli.jsonl` from the accepted direct-matrix bundle (SHA-256 `689c0b68…`), with pinned member SHA-256, row counts and group counts (35 articles, 57 articles, 2,854 premise groups); the S2 and ANLI files were also compared row by row with the Study 2 and Study 3 holdout rows |
| Leakage checks | Before fitting, the training pools and evaluation sets were compared by sample ID, article or premise group, normalised first-field text and normalised full input, and S1 and S2 by article and paragraph (normalisation by NFKC, case folding and whitespace folding); every intersection was 0 |
| Text fields | SQuAD `Passage:` and `Question:`, ANLI `Premise:` and `Hypothesis:`, parsed with an exact prefix and a single delimiter, reassembled and re-hashed; only these two fields enter the features, and instructions, criteria, labels, IDs, articles, rounds and source fields stay out |
| Pair descriptor | `L2([u, v, \|u−v\|, u∘v])` of the two field vectors u and v, computed in float64, with no fitted scaling or dimension reduction |
| TF-IDF features | The CLINC options (word unigrams and bigrams, lowercase, token pattern `(?u)\b\w\w+\b`, `min_df` 1, no vocabulary cap, smoothed IDF, L2 rows), with vocabulary and IDF fitted per task and budget on the two fields of that budget's training rows (2N documents) and kept sparse. Vocabularies hold 45,162 and 137,705 terms for SQuAD and 22,433 and 63,712 for ANLI |
| MiniLM features | all-MiniLM-L6-v2 revision `1110a243…` with the eight files pinned in the CLINC baselines, ONNX on the CPU, one thread, batch 32. Each field's content tokens are split into consecutive chunks of at most 254, each encoded with CLS and SEP (at most 256 tokens); the raw attention-mask mean of each chunk, including CLS and SEP, is weighted by the chunk's content tokens, and the field vector receives one L2 normalisation and is stored as float32. Nothing is truncated, one shared encoding serves all recipes, budgets and tasks, and the descriptor has 1,536 dimensions |
| Classifier | Logistic regression with `C=1`, L2 (`l1_ratio=0`), `lbfgs`, `tol=1e-4`, `max_iter=5000`, an intercept, no class weights, `random_state=6998` and one thread; a `ConvergenceWarning` or reaching `max_iter` blocks the run. Probabilities are stored in the protocol's label order, and ties go to the earlier label |
| Metrics | Accuracy (correct over the fixed n), macro-F1, per-label precision, recall and F1, and confusion matrices; ANLI per-round accuracy as a diagnostic |
| Comparisons | 36 listed before fitting: 24 CPU recipes minus StartLux-4B or StartLux-9B, 6 MiniLM minus TF-IDF at a matched budget and 6 budget 1,600 minus 400 within a family. Paired percentile cluster bootstrap (the direct-matrix method), 2,000 replicates, seed 6998, over 35 articles (S1), 57 articles (S2) and 2,854 premise groups (ANLI); descriptive and unadjusted, with about 2 of 36 expected to exclude zero by chance |
| LLM references | StartLux-4B and StartLux-9B per-ID predictions read through pinned compact hashes; the recomputed correct counts had to equal the accepted 1,825 and 1,843 (S1), 3,671 and 3,746 (S2) and 2,374 and 2,454 (ANLI) |
| Freeze and gold | `freeze.json` records the SHA-256 of every file in `prepared/`, `preflight/`, `features/` and `fit/`; `evaluate` re-hashes them and writes `evaluation-access.json` before first reading the gold from the direct-matrix bundle, and the CPU bundle holds no gold |
| Hardware and runtime | Local Mac CPU (Darwin arm64), CPython 3.13.3, scikit-learn 1.9.1, onnxruntime 1.31.1 (CPUExecutionProvider), NumPy 2.3.5, single-threaded BLAS and inference. The batch timings were about 67.8 s for the shared MiniLM encoding of 20,736 unique fields (21,083 chunks) and about 3.4 s for the 8 fits with 36,800 predictions |
| Protocol and code | `cpu-matrix-v1`, revision 1, status `approved_before_formal_fitting`, [configs/cpu_matrix_protocol.json](../../configs/cpu_matrix_protocol.json) (SHA-256 `5cec1a95…`). The implementation in `decision_study/cpu_matrix/` was uncommitted at run time (recorded commit `5db9d56`, `experiment_files_committed: false`), so the 22 hash-verified source files under `code/` in the bundle are the reproducible source; entry point `scripts/run_cpu_matrix.sh` |
| Result archive | `records/bundles/cpu-matrix-formal-20261112-89bf19f06b31.zip`, SHA-256 `89bf19f06b31545246650467ce65acd1c3428364ae6a6e7f440d89739ce17d9a`, 54,211,276 bytes, 113 ZIP members (`bundle_manifest.json` and the 112 files it lists) |

### Training sets

| Training set | Rows | Articles or premise groups | Original role | Labels |
|---|---:|---:|---|---|
| SQuAD 400 | 400 | 236 articles | calibration 209, validation 191 | answerable 200, unanswerable 200 |
| SQuAD 1,600 | 1,600 | 341 articles | calibration 801, validation 799 | answerable 800, unanswerable 800 |
| ANLI 400 | 400 | 376 groups | calibration 400 | entailment 134, neutral 133, contradiction 133 |
| ANLI 1,600 | 1,600 | 1,244 groups | calibration 1,600 | entailment 534, neutral 533, contradiction 533 |

The ANLI quotas are 45 for four strata and 44 for five at the 400 budget, and 178 for seven strata and 177
for two at 1,600, so the ANLI labels are close to balanced without being equal; by round, the 400 set has
135, 133 and 132 rows from R1, R2 and R3. The ID fingerprints of the four sets match the protocol and an
independent selection oracle written before fitting. A preflight over all 20,736 unique fields counted
1,112,210 content tokens and 21,083 chunks. The 332 fields that needed more than one chunk are all SQuAD
passages, the longest with 789 content tokens in 4 chunks, and no token was dropped. Single-chunk fields
match the publisher's pooling, with a largest smoke-test difference of 1.17e-7. The 8 fits converged in 6
to 28 iterations without a convergence warning.

## Results

### The twelve new cells

Accuracy (%) with the correct count in parentheses; † marks the twelve cells of this follow-up, whose
values are `correct`/`n` from [matrix.csv](matrix.csv), rounded half up to two decimals. The CLINC150 column
comes from the original CLINC baselines ([../cheap-baselines-2026-11-04/summary.csv](../cheap-baselines-2026-11-04/summary.csv))
and the StartLux rows from the direct-accuracy matrix ([../direct-matrix-2026-11-11/matrix.csv](../direct-matrix-2026-11-11/matrix.csv));
both keep their accepted values.

| Recipe (labels per task) | CLINC150 main (600) | S1 test (2,000) | S2 holdout (4,000) | ANLI test (3,200) |
|---|---:|---:|---:|---:|
| TF-IDF + LR (400) | 73.83 (443) | 52.90 (1,058) † | 54.15 (2,166) † | 34.25 (1,096) † |
| TF-IDF + LR (1,600) | 84.50 (507) | 52.65 (1,053) † | 57.40 (2,296) † | 36.00 (1,152) † |
| MiniLM + LR (400) | 90.67 (544) | 55.50 (1,110) † | 52.10 (2,084) † | 35.06 (1,122) † |
| MiniLM + LR (1,600) | 93.17 (559) | 56.85 (1,137) † | 59.05 (2,362) † | 35.25 (1,128) † |
| StartLux-4B (reference) | 93.50 (561) | 91.25 (1,825) | 91.78 (3,671) | 74.19 (2,374) |
| StartLux-9B (reference) | 95.83 (575) | 92.15 (1,843) | 93.65 (3,746) | 76.69 (2,454) |

1. The 400 and 1,600 in the recipe names are label budgets per task. The CLINC150 column comes from the
   original CLINC classifiers, and the SQuAD and ANLI columns from the text-pair classifiers fitted in this
   run, which are separate models.
2. S1 holds 1,000 answerable and 1,000 unanswerable questions and S2 2,000 of each. ANLI holds 1,070
   entailment, 1,068 neutral and 1,062 contradiction items, so the most frequent class covers 33.44%.
3. S1 and S2 are scored by the same SQuAD classifiers. S1 comes from 35 articles of the official dev set and
   S2 from 57 previously unused official train articles; the training pool also comes from train articles
   and shares no article with either split.
4. The StartLux per-ID predictions, read through their pinned hashes, gave correct counts of 1,825 and 1,843
   on S1, 3,671 and 3,746 on S2 and 2,374 and 2,454 on ANLI, equal to the accepted values. All twelve new
   cells have zero failures.

Macro-F1:

| Recipe | S1 | S2 | ANLI |
|---|---:|---:|---:|
| TF-IDF + LR (400) | 0.5230 | 0.5369 | 0.3397 |
| TF-IDF + LR (1,600) | 0.5265 | 0.5736 | 0.3599 |
| MiniLM + LR (400) | 0.5548 | 0.5191 | 0.3506 |
| MiniLM + LR (1,600) | 0.5684 | 0.5895 | 0.3525 |

TF-IDF-400 leans towards predicting answerable on both SQuAD splits (1,224 of 2,000 on S1 and 2,398 of 4,000
on S2) and predicted contradiction only 814 times on ANLI. Per-label precision, recall, F1 and the confusion
matrices are in [evidence/independent-metrics.json](evidence/independent-metrics.json).

### The 36 pre-listed paired comparisons

Paired accuracy differences in percentage points (first minus second) with 95% paired cluster bootstrap
intervals in brackets, from 2,000 resamples with seed 6998 over 35 articles (S1), 57 articles (S2) and 2,854
normalised premise groups (ANLI). Point estimates are exact differences of correct counts written with all
their decimals (with n of 2,000, 4,000 and 3,200 every difference is a terminating decimal), and the interval
ends come from [comparisons.csv](comparisons.csv), rounded to two decimals. The protocol listed these 36
comparisons before fitting, and the interval family was not extended to other pairs.

CPU recipes minus StartLux (24):

| Comparison | S1 | S2 | ANLI |
|---|---|---|---|
| TF-IDF-400 − StartLux-4B | −38.35 [−41.76, −34.57] | −37.625 [−40.86, −33.95] | −39.9375 [−42.06, −37.72] |
| TF-IDF-1600 − StartLux-4B | −38.60 [−41.49, −35.51] | −34.375 [−37.91, −30.73] | −38.1875 [−40.23, −35.95] |
| MiniLM-400 − StartLux-4B | −35.75 [−39.00, −32.01] | −39.675 [−44.24, −35.30] | −39.125 [−41.29, −36.81] |
| MiniLM-1600 − StartLux-4B | −34.40 [−37.54, −30.79] | −32.725 [−36.78, −28.66] | −38.9375 [−41.08, −36.63] |
| TF-IDF-400 − StartLux-9B | −39.25 [−42.94, −35.38] | −39.50 [−42.70, −35.78] | −42.4375 [−44.48, −40.23] |
| TF-IDF-1600 − StartLux-9B | −39.50 [−42.51, −36.22] | −36.25 [−39.76, −32.60] | −40.6875 [−42.86, −38.59] |
| MiniLM-400 − StartLux-9B | −36.65 [−40.09, −32.76] | −41.55 [−46.39, −37.05] | −41.625 [−43.84, −39.36] |
| MiniLM-1600 − StartLux-9B | −35.30 [−38.51, −31.58] | −34.60 [−38.78, −30.46] | −41.4375 [−43.61, −39.15] |

The 24 point estimates lie between −32.725 and −42.4375, and every interval lies below zero; the upper end
closest to zero is −28.66, for MiniLM-1600 minus StartLux-4B on S2.

Comparisons among the CPU recipes (12); the first two rows compare feature families at a matched budget and
the last two compare budgets within a family:

| Comparison | S1 | S2 | ANLI |
|---|---|---|---|
| MiniLM-400 − TF-IDF-400 | +2.60 [−0.76, 5.61] | −2.05 [−6.44, 1.83] | +0.8125 [−1.29, 2.88] |
| MiniLM-1600 − TF-IDF-1600 | +4.20 [1.32, 6.93] | +1.65 [−1.32, 4.53] | −0.75 [−2.86, 1.40] |
| TF-IDF-1600 − TF-IDF-400 | −0.25 [−2.27, 1.64] | +3.25 [0.47, 5.61] | +1.75 [−0.03, 3.45] |
| MiniLM-1600 − MiniLM-400 | +1.35 [−0.70, 3.18] | +6.95 [3.18, 10.70] | +0.1875 [−1.55, 1.82] |

1. MiniLM-1600 exceeds TF-IDF-1600 by 4.20 points on S1, and on S2 the 1,600-label recipes exceed the
   400-label ones by 3.25 (TF-IDF) and 6.95 (MiniLM) points; these are the three intervals of the 12 that
   exclude zero.
2. On ANLI the TF-IDF budget comparison has a lower end of −0.03 and includes zero, and the other eight
   intervals include zero as well. An interval that includes zero does not show that two recipes are
   equal, and no equivalence test was performed.
3. Raising the labels of the same SQuAD classifiers from 400 to 1,600 gives two intervals above zero on S2
   and two intervals that include zero on S1. The study did not separate the cause of this difference.

### ANLI accuracy by round (diagnostic)

Accuracy (%) with the correct count in parentheses, from [anli-per-round.csv](anli-per-round.csv); these
are diagnostics without intervals.

| Recipe | R1 (1,000) | R2 (1,000) | R3 (1,200) |
|---|---:|---:|---:|
| TF-IDF + LR (400) | 37.70 (377) | 34.50 (345) | 31.17 (374) |
| TF-IDF + LR (1,600) | 37.60 (376) | 36.30 (363) | 34.42 (413) |
| MiniLM + LR (400) | 34.20 (342) | 36.10 (361) | 34.92 (419) |
| MiniLM + LR (1,600) | 35.70 (357) | 35.20 (352) | 34.92 (419) |

## Interpretation and limits

1. MiniLM-1600 answered 559 of 600 CLINC150 queries and StartLux-4B 561 of 600. On SQuAD answerability and
   ANLI the four fixed recipes score 32.725 to 42.4375 points below StartLux-4B and StartLux-9B, with all 24
   intervals below −28. The near-parity on CLINC150 did not extend to these fixed probes of answerability and
   inference.
2. The two SQuAD splits are class-balanced, and the four recipes score 52.10% to 59.05% on them. On ANLI,
   where the most frequent class covers 33.44%, they score 34.25% to 36.00%, which is 0.8125 to 2.5625 points
   above always predicting that class; this difference lies outside the 36 comparisons and has no interval.
3. The probes are frozen MiniLM or TF-IDF pair features with logistic regression, trained on 400 or 1,600
   task labels without tuning, and the conclusions cover only these recipes. The study evaluated no
   fine-tuned encoder, cross-encoder or QA or NLI specialist model and ran no hyperparameter search, so the
   results say nothing about other CPU methods on answerability or inference.
4. The CPU classifiers train a classification head on 400 or 1,600 task labels while the LLM cells are
   zero-shot inference, so each gap reflects both the model and the training condition.
5. Chunk pooling brings every token of a long passage into the MiniLM features, while the chunks have no
   attention to one another. The TF-IDF field pairs are a task-adapted lexical baseline and differ from the
   CLINC single-utterance recipe.
6. S1 was scored in Study 1, S2 in Study 2 and ANLI in Study 3 and the direct-accuracy matrix. Isolation
   covers this run only, in which every classifier and prediction was frozen before the first test-label
   read, and the twelve cells are retrospective descriptions that confirm nothing new.
7. The 36 intervals are conditional on the single fitted model per condition, so they include no training
   sample or initialisation uncertainty, and they are uncorrected for multiplicity; with no differences
   among the conditions about 2 of 36 would exclude zero by chance. None is a primary endpoint, and the 40
   LLM intervals of the direct-accuracy matrix form a separate family and stay unchanged.
8. Under this protocol the former SQuAD validation set serves only for fitting, and no independent
   validation set exists.
9. This run evaluated accuracy only and measured no serving performance. The batch timings come from a
   local Mac and are not comparable with serving latency or SLO goodput on the L40S, and the paper's CPU
   serving conclusions apply to CLINC150 only.
10. The comparisons involve fixed recipes and published LLM checkpoints. All three datasets are public, and
    the pretraining exposure of each model is unknown.
11. The acceptance record keeps two process events. A bookkeeping assertion on an approval status string
    failed, the shell launched the fit as planned, and the approval record for the fit was therefore
    completed after the fit had started; the methods, the predictions and the timing of the gold read did
    not change. During encoding an empty-output-directory check was briefly added to the source and was
    restored to the reviewed bytes before fitting, and the encoding process had already loaded the original
    module.
12. The protocol was approved before `prepare`, and against the review draft only its `status` field
    changed. Before any formal fit, the chunk aggregation rule (raw chunk means, content-token weighting,
    one L2 normalisation) and `max_iter=5000` replaced the provisional wording of the task description
    (normalising each chunk vector first, `max_iter=1000`). No feature, budget, regularisation or chunking
    rule changed after test results were read.

## Files

| File | Content |
|---|---|
| [matrix.csv](matrix.csv) | The 12 cells: recipe, feature family, budget, evaluation set, fit, n, correct, accuracy, macro-F1 and failures |
| [comparisons.csv](comparisons.csv) | The 36 paired intervals with cluster unit and count and the numbers of questions that only the candidate, only the reference, both or neither answered correctly |
| [anli-per-round.csv](anli-per-round.csv) | Correct counts and accuracy of the four recipes on ANLI rounds R1–R3 |
| [evidence/independent-metrics.json](evidence/independent-metrics.json) | Independent numerical recomputation (standard library and NumPy, no project import): training sets, evaluation inputs, the 36,800 probabilities and labels, the 12 cells with confusion matrices, the 6 StartLux references and the 36 intervals |
| [evidence/metrics-execution.json](evidence/metrics-execution.json), [evidence/metrics-negative-controls.json](evidence/metrics-negative-controls.json) | Execution record of the recomputation and its two negative controls, in which a changed correct count or interval end in an isolated copy made the recomputation fail at the matching numeric comparison |
| [evidence/parameter-replay.json](evidence/parameter-replay.json) | Independent parameter replay without project code or scikit-learn: the four training-only TF-IDF vocabularies, IDF vectors and field vectors rebuilt from the training texts and equal to the saved values, and all 36,800 probability vectors of the 8 models recomputed from the saved parameters with identical labels and a largest difference of 3.33e-16 |
| [evidence/input-acceptance.json](evidence/input-acceptance.json) | Input acceptance before fitting: 25,287 checks, training selections equal to the independent oracle, zero group and input overlap between training and evaluation, matching token statistics |
| [evidence/internal-audit.json](evidence/internal-audit.json) | Self-audit of the implementation: saved-model replay, an independent TF-IDF analyser, deterministic refits of the 8 models (coefficient difference 0), an encoding spot check of 128 fields (64 single-chunk and 64 multi-chunk, largest difference 1.6e-7) and a rescoring against the gold |
| [audit/recompute.py](audit/recompute.py), [audit/replay_parameters.py](audit/replay_parameters.py), [audit/README.md](audit/README.md) | The two independent audit scripts and how to run them |
| [AUDIT_MANIFEST.json](AUDIT_MANIFEST.json) | SHA-256 of the scripts, CSV files and receipts in this folder, with the bundle SHA-256 and the acceptance record |

`AUDIT_MANIFEST.json` also lists the original Chinese report (`RESULTS_ZH.md`) and the original Chinese
`audit/README.md`; both are preserved at tag `course-submission-2026-11-22`, and the `audit/README.md` hash
refers to that original text. Evidence outside Git lives under the evidence root:
`records/bundles/cpu-matrix-formal-20261112-89bf19f06b31.zip` (the formal bundle),
`records/bundles/direct-matrix-formal-20261112-045015-689c0b68f5cb.zip` (evaluation inputs, test gold and
StartLux reference predictions), `records/audits/cpu-matrix-2026-11-11/expected-training.json` (the
independent training-selection oracle written before fitting, SHA-256 `f9da817a…`) and
`results/aux-cpu-matrix-v1/` (the run directory). The recomputation needs no GPU, model or network.

## Provenance

1. [records/cpu-matrix-2026-11-11-acceptance.json](../../records/cpu-matrix-2026-11-11-acceptance.json)
   accepts the run with status `COMPLETE_INDEPENDENTLY_VERIFIED_AND_RESCORED`, records the freeze at
   07:36:37 UTC, the gold-access receipt at 07:38:50 UTC and the evaluation at 07:38:51 UTC on 2026-11-12,
   keeps the two process events among its qualifications and pins the SHA-256 of the evidence files.
2. [records/cpu-matrix-integration-2026-11-12-acceptance.json](../../records/cpu-matrix-integration-2026-11-12-acceptance.json)
   records the integration into paper Table 2 (12 new values, 20 LLM and 4 CLINC150 CPU values unchanged)
   and the test results (139 relevant tests passed, 41 isolated mutants caught).
3. [records/BUNDLE_INDEX.json](../../records/BUNDLE_INDEX.json) lists the bundle
   `cpu-matrix-formal-20261112-89bf19f06b31`, and [docs/RESULTS_MAP.md](../../docs/RESULTS_MAP.md) maps the
   CPU cells of Table 2 and the related paper paragraphs to these files.
4. [audit/README.md](audit/README.md) gives the two independent audit commands.
5. The original report is preserved at tag `course-submission-2026-11-22`:
   https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/reports/cpu-matrix-2026-11-11/RESULTS_ZH.md.
   The protocol and runbook are preserved at the same tag:
   https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/docs/CPU_MATRIX_PROTOCOL_ZH.md
   and
   https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/docs/RUN_CPU_MATRIX_ZH.md.
