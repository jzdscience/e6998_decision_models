# Direct-accuracy matrix completion: eight new LLM cells (accepted 2026-11-11)

Paper Table 2 places five LLMs (Kev-4B, StartLux-4B, StartLux-9B, Qwen3.5-4B and Qwen3.5-9B) on four
evaluation sets. Twelve of the 20 cells had accepted values from earlier studies, and this retrospective
follow-up measured the remaining eight. StartLux-9B (StartLux-Decision-v1.1-9B-Instant) and Qwen3.5-9B were
run on CLINC150 (15 banking intents plus out-of-scope, OOS) and on both SQuAD 2.0 answerability splits (S1,
the Study 1 (V1) test split; S2, the Study 2 (V2) fresh holdout), and Kev-4B on S2 and ANLI. With models,
prompts and labels held fixed, every input was predicted serially, giving 20,400 new test predictions, all of
which succeeded on the first request. Together with the 28,600 predictions of the 12 historical cells, the
matrix holds 20 cells and 49,000 test predictions, and the LLM rows of Table 2 need no further GPU run. The
node export is dated 2026-11-12 04:50:15 UTC (2026-11-11 local time), and the bundle was accepted on
2026-11-11.

StartLux-9B has the highest observed accuracy of the five LLMs on all four sets (95.83% on CLINC150, 92.15%
on S1, 93.65% on S2 and 76.69% on ANLI), between 0.900 and 2.500 points above StartLux-4B
(StartLux-Decision-v1.1-4B-Instant). Of its four 95% paired cluster bootstrap intervals against StartLux-4B,
the S1 interval, [0.051, 1.753] around +0.900 points, has the lower end closest to zero. Qwen3.5-9B has a
lower point estimate than StartLux-4B on all four sets, and Kev-4B is the least accurate of the five on every
set. The 40 paired intervals are descriptive and uncorrected for multiplicity.

## Design

| Item | Setting |
|---|---|
| Cells | 8 new cells with 20,400 predictions; 12 historical cells with 28,600 predictions reused unchanged |
| Evaluation sets | CLINC150 main test, 600 inputs (450 banking, 150 OOS), from Study 1's prepared file (SHA-256 `a0b699e5…`); S1, 2,000 questions from 35 articles of the official SQuAD 2.0 dev set (same Study 1 file); S2, 4,000 questions from 57 previously unused official train articles (Study 2 file, `f29fac85…`); ANLI official test R1–R3, 3,200 items with 2,854 normalised premises (Study 3 (V3) file, `a470ad01…`) |
| Input checks | Per split, the row count, the sorted sample-ID fingerprint, the whole-row fingerprint and the label order; rows carrying gold fields are rejected. The prepared `data/formal/*.jsonl` files are canonical re-serialisations, and `data/source_lines.json` records each row's original line number and the SHA-256 of its original bytes |
| Development inputs | Study 1 CLINC150 (64), Study 1 SQuAD (64) and Study 3 ANLI (90); sample and group IDs disjoint from every formal split; their answers are compared only between two passes and never with labels |
| StartLux-9B | Revision `18a17f73…`, native temperature 1.1014; new single-model vLLM 0.31.0 engine with GPU memory share 0.8 and `--max-num-seqs 64`; `think_mode=never`, `none_check` and `allow_none` false |
| Qwen3.5-9B | `Qwen/Qwen3.5-9B` revision `c2022362…`; the same vLLM setup; temperature 0, seed 6998, thinking disabled, a JSON schema whose label field is an enum of the saved labels, at most 64 output tokens |
| Kev-4B | `jaredpalmer/kev-4b` revision `139fdd94…` with base Qwen3.5-4B-Base `1001bb4d…` and code `2074cc44…`, native temperature 2.406050072164233; Study 1's accepted PyTorch primary profile (merged LoRA, fused kernels, CUDA graphs) through the unchanged Study 1 launcher, with the base weights read offline from the Study 1 Hugging Face cache |
| Requests and limits | Request bodies built by Study 1's `decision_request` and `qwen_request`, with criteria in the saved label order; Kev and StartLux return a full label distribution and Qwen one constrained label; context limit 8,192 tokens, output reserve Kev 0, StartLux 1 and Qwen 64 tokens, no truncation |
| Runtime equality | Each role's effective runtime configuration equals the earlier accepted run of the same checkpoint (Kev-4B against Study 1, Qwen3.5-9B against Study 3, StartLux-9B against the size control) apart from the GPU entry. The earlier standalone 9B runs used 0.8 without a sequence limit, so the new cells differ from them only in the `--max-num-seqs 64` engine flag |
| Collection | Concurrency 1; up to 2 attempts per input with a 120 s timeout and a 1 s retry delay. An input whose attempts all fail is a terminal error, counted wrong in the full denominator and never replaced, and a cell stops when terminal errors exceed 1% after 50 inputs |
| Smoke check | Before the formal inputs, in the same deployment, two serial passes over the cell's development inputs; argmax agreement of at least 0.98 and, for probability models, a mean maximum-probability difference of at most 0.01 and a p95 of at most 0.05 |
| Collection order | Fixed before any new result: StartLux-9B on CLINC150 then S2; Qwen3.5-9B on CLINC150 then S2; Kev-4B on S2 then ANLI; StartLux-9B on S1; Qwen3.5-9B on S1. Five formal deployments, plus one preflight deployment per role |
| Freeze and gold | `freeze.json` is written after all eight cells and their stop checks and binds the eight completion receipts and the 12 historical cells; `evaluation-access.json` follows, and only then is the gold read, with pinned file SHA-256 and per-ID subset fingerprints |
| Metric | Accuracy = correct / n over the fixed full denominator; terminal errors count wrong, and a missing prediction stops the evaluation |
| Intervals | All 10 model pairs per evaluation set on identical sample IDs, 40 intervals; paired percentile cluster bootstrap of the pooled question-weighted accuracy difference, 2,000 replicates, seed 6998. Clusters are CLINC150 inputs (600), SQuAD articles (35 for S1, 57 for S2) and ANLI normalised premises (2,854) |
| Multiplicity | 40 descriptive intervals without adjustment; with no true differences about 2 of 40 would exclude zero by chance. None is primary or confirmatory |
| Hardware | One Slurm allocation (job 2667194) on a Slurm GPU node with one NVIDIA L40S (48 GB), where the protocol requires at least 44,000 MiB; one model resident at a time. The formal 9B engines had 17.54 GiB of KV cache (469,099 tokens) each. The 9B serving follow-up used a 0.50 share, and this study used 0.8 |
| Protocol and code | `direct-matrix-v1`, revision 1, status `frozen_before_collection`, [configs/direct_matrix_protocol.json](../../configs/direct_matrix_protocol.json) (file SHA-256 `655aa727…`); `decision_study/direct_matrix/` at source commit `4b4e38a`; entry point `scripts/run_direct_matrix.sh` |
| Result archive | `records/bundles/direct-matrix-formal-20261112-045015-689c0b68f5cb.zip`, SHA-256 `689c0b68f5cb4fa094568ece96aea064e32de58aa8b78eea469db17a7e6875a2`, 11,144,379 bytes, 1,061 ZIP members (`bundle_manifest.json` and the 1,060 files it lists) |

The 12 historical cells come from Study 1 (the three 4B models on CLINC150 and S1), Study 2 (StartLux-4B
and Qwen3.5-4B on S2), Study 3 (StartLux-4B, Qwen3.5-4B and Qwen3.5-9B on ANLI) and the 2026-11-06 size
control (StartLux-9B on ANLI). Each was read through its own study's verifier and checked against the
whole-row and per-ID compact hashes pinned in the protocol, and the evaluation had to reproduce the accepted
correct counts listed there exactly. The compact hash fixes each ID's status and
prediction, so a changed label is refused even when the total stays the same. These verifiers read inputs,
predictions, receipts and the Study 2 and Study 3 calibration and validation labels, and no test gold.

## Results

### Run record

| Item | Record |
|---|---|
| Node source | Commit `4b4e38ab9c040fe7eb02ae5075e87c595399d980`, unchanged before and after the run |
| Allocation | Slurm job 2667194 with one L40S; preflight bundle exported at 01:52 UTC and formal bundle at 04:50 UTC on 2026-11-12 |
| Deployments | Five formal deployments between 03:55 and 04:49 UTC (first start to last verified stop), each with a stop record |
| Collection | Each of the 8 cells finished in one accepted attempt; all 20,400 inputs succeeded on the first request; 0 terminal errors and 0 recoveries |
| Order (UTC, 2026-11-12) | Freeze 04:49:55, gold-access receipt 04:50:12, evaluation 04:50:15, export 04:50:15 |
| Acceptance | Independent recomputation, integrity audit and frozen-code replay all PASS ([acceptance record](../../records/direct-matrix-formal-2026-11-11-acceptance.json)) |

### The 20-cell matrix

Accuracy (%) with the correct count in parentheses; † marks the eight cells collected in this follow-up.
Values are `correct`/`n` from [matrix.csv](matrix.csv), rounded half up to two decimals. Every cell has zero
failures.

| Evaluation set (n) | Kev-4B | StartLux-4B | StartLux-9B | Qwen3.5-4B | Qwen3.5-9B |
|---|---:|---:|---:|---:|---:|
| CLINC150 main test (600) | 77.50 (465) | 93.50 (561) | 95.83 (575) † | 88.00 (528) | 93.00 (558) † |
| SQuAD 2.0 S1 test (2,000) | 81.35 (1,627) | 91.25 (1,825) | 92.15 (1,843) † | 86.00 (1,720) | 86.65 (1,733) † |
| SQuAD 2.0 S2 holdout (4,000) | 80.55 (3,222) † | 91.78 (3,671) | 93.65 (3,746) † | 85.95 (3,438) | 87.60 (3,504) † |
| ANLI test (3,200) | 54.09 (1,731) † | 74.19 (2,374) | 76.69 (2,454) | 55.41 (1,773) | 66.22 (2,119) |

1. Both SQuAD rows are binary SQuAD 2.0 answerability. S1 and S2 name the study splits and are unrelated to
   SQuAD version numbers.
2. Paper Table 2 marks nine retrospective LLM cells with †, the eight cells above plus StartLux-9B on ANLI
   from the size control; each was collected after earlier studies had scored the same test set.
3. The twelve historical values equal the accepted counts pinned in the protocol, and the paper's twelve
   historical values are unchanged.
4. At acceptance the CPU rows of Table 2 had values only for CLINC150, because the CLINC classifiers
   (TF-IDF and MiniLM with logistic regression) were trained and evaluated within the CLINC protocol, and the
   report placed their SQuAD and ANLI cells outside this matrix. A separate protocol filled those twelve
   cells the same day ([../cpu-matrix-2026-11-11/README.md](../cpu-matrix-2026-11-11/README.md)).

### Selected descriptive comparisons

Paired accuracy differences in percentage points (first model minus second) with 95% paired cluster
bootstrap intervals in brackets. The point estimates are exact differences of correct counts rounded to
three decimals; the two that fall exactly on a rounding midpoint (+10.8125 and −1.3125) are written in full.
The interval ends come from [comparisons.csv](comparisons.csv), and where a comparison runs opposite to the
direction stored in the file, the sign and the two ends are swapped. All 40 intervals are in that file.

| Comparison | CLINC150 | S1 | S2 | ANLI |
|---|---|---|---|---|
| StartLux-9B − StartLux-4B | +2.333 [1.000, 3.667] | +0.900 [0.051, 1.753] | +1.875 [1.204, 2.517] | +2.500 [1.336, 3.813] |
| Qwen3.5-9B − Qwen3.5-4B | +5.000 [2.833, 7.333] | +0.650 [−0.918, 2.217] | +1.650 [0.232, 2.950] | +10.8125 [9.099, 12.531] |
| StartLux-4B − Qwen3.5-9B | +0.500 [−1.333, 2.333] | +4.600 [2.840, 6.268] | +4.175 [3.086, 5.370] | +7.969 [6.204, 9.787] |
| StartLux-9B − Qwen3.5-9B | +2.833 [1.333, 4.500] | +5.500 [3.799, 7.133] | +6.050 [4.945, 7.224] | +10.469 [8.775, 12.291] |
| Kev-4B − Qwen3.5-4B | −10.500 [−13.667, −7.500] | −4.650 [−6.794, −2.625] | −5.400 [−7.766, −2.907] | −1.3125 [−2.947, 0.312] |
| Kev-4B − StartLux-4B | −16.000 [−19.000, −13.000] | −9.900 [−11.918, −7.855] | −11.225 [−13.310, −9.060] | −20.094 [−21.845, −18.397] |

1. The four StartLux-9B − StartLux-4B differences are +2.333, +0.900, +1.875 and +2.500 points. On ANLI the
   difference and interval equal those of the 2026-11-06 size control, which the paper writes as 2.50
   (1.34–3.81).
2. Of the 450 CLINC150 banking queries, StartLux-9B answered 429 correctly (95.33%) and Qwen3.5-9B 411
   (91.33%); the corresponding 4B models answered 413 (91.78%) and 380 (84.44%). Of the 150 OOS queries,
   StartLux-9B recognised 146, Qwen3.5-9B 147 and each of the three 4B models 148. These counts come from the
   confusion matrices in [evidence/independent-metrics.json](evidence/independent-metrics.json).
3. Qwen3.5-9B has a higher point estimate than Qwen3.5-4B on all four sets, and the S1 interval includes
   zero. Qwen3.5-9B is below StartLux-4B on all four sets; on CLINC150 the gap is 0.500 points with an
   interval that includes zero, and no equivalence test was performed.
4. Kev-4B's four accuracies (77.50, 81.35, 80.55 and 54.09) are the lowest of the five LLMs, and on ANLI its
   interval against Qwen3.5-4B, [−2.947, 0.312], includes zero.

## Interpretation and limits

1. Every formal input belongs to a test set that earlier studies had scored. The eight new cells are
   descriptive and cannot confirm a model choice, a routing gain or general superiority.
2. The 40 intervals are uncorrected for multiplicity; with no differences between the models about 2 would
   exclude zero by chance. The matrix has no primary comparison.
3. Only direct accuracy was measured, with no fitting, tuning, calibration, routing or serving measurement.
   The primary comparisons of Studies 1 to 3 and all routing and serving numbers are unchanged, and the
   serial collection times do not represent throughput or SLO behaviour.
4. The matrix resamples CLINC150 inputs individually, while Study 1 resampled within classes. The two
   Study 1 intervals cited in the paper keep their original values, and the matrix gives slightly different
   intervals for the same comparison (StartLux-4B − Qwen3.5-4B): [3.500, 7.667] on CLINC150 against
   Study 1's [3.67, 7.33], and [3.561, 6.724] on S1 against [3.59, 6.82].
5. The comparisons are between published checkpoints with fixed prompts and interfaces, so each difference
   combines architecture, training data and interface. All three datasets are public and pretraining
   exposure is unknown. The results support no causal claim about architecture or training data and no
   equivalence claim.
6. In the integrity audit, the freeze-before-evaluation order rests on receipts and recorded times, with no
   operating-system record of file access. Three formal vLLM logs contain `EngineDeadError` during shutdown,
   after every request had been accepted, and the stop receipts written afterwards show an empty GPU. The StartLux frontend health endpoint reports `prefix_cache=true`
   while the engine flags, logs and effective configuration are `false`; the engine configuration is used.
7. The bundle keeps an earlier `last_error.json` from 2026-11-11 08:13:40 UTC, written when the Study 1
   runtime lock file was missing on the node, before the runtime was restored; it predates the preflight and
   the formal run.

## Files

| File | Content |
|---|---|
| [matrix.csv](matrix.csv) | The 20 cells: model, dataset, n, correct, accuracy, failures and source (`historical_reference` or `new_retrospective`) |
| [comparisons.csv](comparisons.csv) | The 40 paired intervals with cluster unit and count and the numbers of questions that only the candidate, only the reference, both or neither answered correctly |
| [evidence/independent-metrics.json](evidence/independent-metrics.json) | Independent recomputation receipt (standard library and NumPy, no `decision_study` import): 20,400 raw responses re-parsed, 816 shards and 28,600 historical rows checked, 20 accuracies, 40 intervals and 20 confusion matrices |
| [evidence/integrity-audit.json](evidence/integrity-audit.json) | Integrity audit with 64,518 assertions over the ZIP members, the rows and timestamps of the eight cells, the stop records of the five deployments, the allocation and the freeze order |
| [evidence/frozen-code-audit.json](evidence/frozen-code-audit.json) | Result of the production audit `python -m decision_study.direct_matrix audit`, run in a checkout whose protocol and source hashes equal those bound in the run settings (commit `4b4e38a`) |
| [evidence/metrics-negative-controls.json](evidence/metrics-negative-controls.json) | The two negative controls of the recomputation script |
| [audit/recompute.py](audit/recompute.py), [audit/README.md](audit/README.md) | The CPU recomputation script and how to run it |
| [SHA256.json](SHA256.json) | SHA-256 of the folder's files at acceptance, of the source bundle and of the acceptance record |

The recomputation needs only the original ZIP, NumPy and the frozen protocol JSON in this repository, with
no GPU, model or network. On 2026-11-11 it ran in `.venv-lab` (Python 3.13.3, NumPy 2.5.4) in about 1 s, and
its `matrix.csv` and `comparisons.csv` were byte-identical to the files in this folder. `SHA256.json` also
lists the original Chinese report (`RESULTS_ZH.md`) and the original Chinese `audit/README.md`; both are
preserved at tag `course-submission-2026-11-22`, and the `audit/README.md` hash refers to that original text.

## Provenance

1. [records/direct-matrix-acceptance-2026-11-10.json](../../records/direct-matrix-acceptance-2026-11-10.json)
   records the local software acceptance before the node run: 514 tests passed, 11 skipped and 64 subtests,
   17 isolated mutations, and a full CLI rehearsal with fake model services that produced no real
   predictions.
2. [records/direct-matrix-preflight-2026-11-11-acceptance.json](../../records/direct-matrix-preflight-2026-11-11-acceptance.json)
   accepts the node preflight (three roles PASS, 434 requests).
3. [records/direct-matrix-formal-2026-11-11-acceptance.json](../../records/direct-matrix-formal-2026-11-11-acceptance.json)
   accepts the formal bundle with status `COMPLETE_INDEPENDENTLY_VERIFIED_AND_RESCORED` and pins the SHA-256
   of the CSV files, the recomputation script and the evidence files.
4. [records/direct-matrix-integration-2026-11-11-acceptance.json](../../records/direct-matrix-integration-2026-11-11-acceptance.json)
   records the check of the 20 LLM values of paper Table 2 against this matrix, and
   [docs/RESULTS_MAP.md](../../docs/RESULTS_MAP.md) maps Table 2 and the matrix paragraphs of the paper to
   these files.
5. [records/BUNDLE_INDEX.json](../../records/BUNDLE_INDEX.json) lists the preflight bundle
   (`direct-matrix-preflight-20261112-015242`) and the formal bundle
   (`direct-matrix-formal-20261112-045015`); [audit/README.md](audit/README.md) describes the recomputation.
6. The original report is preserved at tag `course-submission-2026-11-22`:
   https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/reports/direct-matrix-2026-11-11/RESULTS_ZH.md.
   The protocol and runbook are preserved at the same tag:
   https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/docs/DIRECT_MATRIX_PROTOCOL_ZH.md
   and
   https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/docs/RUN_DIRECT_MATRIX_ZH.md.
