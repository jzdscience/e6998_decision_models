# Study 2 (V2): routing policies on a fresh SQuAD holdout with open-loop serving (accepted 2026-11-03)

Study 2 (V2) reused the front model and fallback of Study 1 (V1), StartLux-4B
(StartLux-Decision-v1.1-4B-Instant) and Qwen3.5-4B, with unchanged revisions, native interfaces,
precision, prompts and runtime. It tested whether an online deferral policy frozen on Study 1's
validation split raises SQuAD 2.0 answerability accuracy on 4,000 questions from 57 SQuAD articles the
project had not used (S2), and it measured the serving cost of the frozen policy under open-loop
Poisson arrivals. The run collected 10,800 formal
predictions (2,800 Qwen3.5-4B predictions on Study 1's calibration and validation inputs, then 4,000
holdout predictions from each model) and 36 serving cells with 26,984 offered requests in two Slurm
allocations, each on a GPU node with one NVIDIA L40S (48 GB). The final bundle was exported at 00:28:52 PST on 2026-11-03
(08:28:52 UTC) and passed independent verification the same day.

Gain-aware routing answered 9 fewer of the 4,000 holdout questions correctly than confidence routing.
In the pre-specified primary comparison (gain minus confidence, both frozen at a 10% validation
deferral budget) the difference was −0.225 pp, with a 95% paired article bootstrap interval of
[−0.908, +0.478] pp from 2,000 replicates (seed 6998), and an independent recomputation reproduced the
saved result exactly; the interval includes zero. In serving, the frozen gain cascade's mean SLO
goodput was 10.233 and 24.167 requests/s at nominal rates of 10 and 25 requests/s and 4.889 requests/s
at 40 requests/s, where StartLux-4B alone reached 40.433 and Qwen3.5-4B alone 1.056.

## Design

| Item | Setting |
|---|---|
| Task | SQuAD 2.0 answerability: a binary label (answerable or unanswerable) for a passage and question. Answer-span EM/F1 is not computed. |
| Fitting data | The 2,800 Study 1 calibration and validation inputs, copied row by row with their labels. The 1,000 SQuAD calibration questions fit the routing heads, the 1,000 SQuAD validation questions freeze the thresholds and choose the candidate, and the 800 CLINC150 inputs are kept as exploratory data only. StartLux-4B's Study 1 predictions were reused; Qwen3.5-4B's were newly collected. |
| Holdout (S2) | 4,000 questions, 2,000 answerable and 2,000 unanswerable, from 57 articles of the pinned SQuAD 2.0 train file that no Study 1 split had used. Candidates excluded Study 1 sample IDs, normalized inputs and contexts; the manifest records 14,157 candidate questions. Selection followed `sha256(6998-solo-v2\|holdout\|sample_id)` order within each gold class, with the original text unchanged. Answerable candidates occur in all 57 articles and unanswerable ones in 33. |
| Models | StartLux-4B, revision `416088f77cfce09633906a3675c7cd2e5dabcf10` (front); Qwen3.5-4B, revision `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a` (fallback). vLLM 0.31.0, BF16, 8,192-token limit, no truncation, prefix caching disabled, up to 2 attempts and a 120 s timeout per request. No language-model weights were trained. |
| GPU memory share | 0.40 per model, also when both models were resident ([REPRODUCIBILITY.md](../../docs/REPRODUCIBILITY.md), section 4) |
| Policies | `confidence` scores 1 − the released maximum probability and fits nothing. `class_conditional` fits a logistic head for StartLux-4B correctness on the confidence logit and predicted class and scores 1 − P̂(StartLux-4B correct). `gain` fits one logistic head per model on the same features plus `log1p(input characters)` and scores P̂(Qwen3.5-4B correct) − P̂(StartLux-4B correct). `original_v1` is Study 1's refitted temperature and risk gate, unchanged, kept as a secondary descriptive reference. Heads use calibration-only standardization, L2 = 0.01 with an unpenalized intercept, and a Beta(1,1) constant model when the target has a single class. |
| Thresholds and selection | Each policy defers the highest-scoring whole score-tie groups on validation, up to the budget, and applies `score >= threshold` online. Runtime failures always defer, and any budget overrun they cause is recorded. The candidate with more correct validation cascade answers is selected (ties go to `class_conditional`); `gain` was selected at the 10% budget. |
| Budgets | 10% of validation (primary); 5% and 20% as pre-specified descriptive sensitivity analyses |
| Quality metrics | Question-weighted accuracy on the class-balanced holdout, actual deferrals, rescues, harms, net correct change against StartLux-4B, final failures and direct-model accuracy |
| Primary endpoint | Holdout accuracy(gain) − accuracy(confidence), both at the 10% validation budget, with a 95% paired percentile bootstrap that resamples whole articles (57 clusters) 2,000 times with seed 6998 |
| Serving conditions | `local_only` (StartLux-4B only), `resident_idle` (both models resident, StartLux-4B called), `selected_cascade` (both resident, frozen gain policy deferring) and `qwen_only` (Qwen3.5-4B only) |
| Serving design | 4 conditions × Poisson arrivals at 10, 25 and 40 requests/s × 3 rounds = 36 cells. Each cell has a 30 s offered window, 8 workers and at most 64 active plus queued requests, and the SLO is 500 ms from scheduled arrival to completion. The workload is 200 unique Study 1 validation inputs; arrival schedules match across conditions within a rate and round, and the condition order in each round is shuffled with a fixed seed. |
| Serving metric | SLO goodput = successful requests completed within 500 ms of scheduled arrival, divided by the 30 s offered window. Rejections and late completions count against it. Latency percentiles cover admitted requests from scheduled arrival to completion. |
| Hardware | Two Slurm allocations on different GPU nodes, each with one NVIDIA L40S (48 GB). The three r0 `selected_cascade` cells ran on the first card and the other 33 cells on the second, of the same model, driver and memory size. |
| Protocol | [configs/v2_protocol.json](../../configs/v2_protocol.json), status `preregistered_before_new_predictions` |
| Code | [decision_study/v2/](../../decision_study/v2/), entry point [scripts/run_v2.sh](../../scripts/run_v2.sh) |
| Result archive | `records/bundles/v2-complete-20261103-082852-f340f4b159cb.zip` under `<evidence-root>`, SHA-256 `f340f4b159cb21a0df35a6386db1800e263e85fc012ff85cd2449e7d21f2cdec` |

## Results

### Holdout quality

The 4,000 holdout questions were scored once, after the policy freeze. A rescue is a question that
StartLux-4B answered wrongly and Qwen3.5-4B correctly after deferral, and a harm is the reverse. The
direct-model rows and the original V1 gate are secondary descriptive references; direct Qwen3.5-4B
answers every input, so deferral does not apply to it.

| Policy or model | Correct | Accuracy | Actual deferral | Rescued | Harmed | Net vs StartLux-4B |
|---|---:|---:|---:|---:|---:|---:|
| StartLux-4B direct | 3,671/4,000 | 91.775% | — | — | — | — |
| Qwen3.5-4B direct | 3,438/4,000 | 85.950% | — | — | — | — |
| gain, frozen primary candidate | 3,664/4,000 | 91.600% | 383 (9.575%) | 0 | 7 | −7 |
| confidence, frozen primary reference | 3,673/4,000 | 91.825% | 440 (11.000%) | 93 | 91 | +2 |
| original V1 gate, secondary | 3,693/4,000 | 92.325% | 219 (5.475%) | 61 | 39 | +22 |

On the 1,000 validation questions, the same frozen thresholds had deferred 10.0% (gain) and 9.6%
(confidence), as recorded in the field `validation_deferral_rate` of
[study.json](../decision-lab-2026-11-04/study.json). On validation, gain answered 9 more questions
than confidence (+0.9 pp); on the holdout it answered 9 fewer. Its 383 deferrals rescued none and
harmed 7. Across the whole holdout, 119 questions were wrong for StartLux-4B and right for
Qwen3.5-4B, and 352 went the other way. Every gain score on the calibration and validation sets was
negative, so the fixed budget deferred the requests with the smallest predicted loss, which does not
guarantee a positive gain.

![Primary comparison: frozen gain policy minus confidence policy with its 95% paired article-bootstrap interval](primary_difference.png)

### Pre-specified budget sensitivity

The protocol listed the 5% and 20% budgets in advance as descriptive comparisons, and no correction
for multiplicity was applied. At the 5% target, `class_conditional`, which validation also selected at
that budget, reached 92.900%, 45 more correct answers than direct StartLux-4B, with an actual holdout
deferral of 6.500%.

| Validation target budget | Policy | Holdout accuracy | Actual deferral | Rescued / harmed |
|---|---|---:|---:|---:|
| 5% | confidence | 92.250% | 4.950% | 55 / 36 |
| 5% | class_conditional | 92.900% | 6.500% | 92 / 47 |
| 5% | gain | 91.725% | 4.850% | 0 / 2 |
| 10% | confidence | 91.825% | 11.000% | 93 / 91 |
| 10% | class_conditional | 91.725% | 11.625% | 105 / 107 |
| 10% | gain | 91.600% | 9.575% | 0 / 7 |
| 20% | confidence | 90.100% | 21.200% | 109 / 176 |
| 20% | class_conditional | 90.025% | 20.900% | 115 / 185 |
| 20% | gain | 91.550% | 17.725% | 0 / 9 |

### Open-loop serving

The workload replayed 200 fixed Study 1 validation inputs in 36 cells (four conditions, three nominal
rates, rounds r0 to r2). Of 26,984 offered requests, 25,998 were admitted and completed successfully
and 986 were rejected because the queue was full; no request failed or was retried. Together with
warm-up, 27,457 underlying model calls passed checks of their raw responses and frozen routing. Each
table cell gives the three-round mean and, in brackets, the lowest and highest round; these are
descriptive values, and the bracketed range carries no confidence-interval meaning. The p95 column is
the mean of the three per-round p95 latencies of admitted requests, measured from scheduled arrival to
completion, which differs from a p95 over all pooled requests.

| Condition | Nominal requests/s | Goodput, requests/s: mean [min, max] | Per-round p95, ms: mean [min, max] | Rejections, three rounds |
|---|---:|---:|---:|---:|
| StartLux-4B only | 10 | 9.944 [9.200, 10.400] | 487.3 [85.7, 1290.3] | 0 |
| StartLux-4B only | 25 | 24.289 [24.000, 24.433] | 111.6 [109.9, 114.8] | 0 |
| StartLux-4B only | 40 | 40.433 [40.067, 41.033] | 126.3 [122.7, 130.5] | 0 |
| Both resident, StartLux-4B called | 10 | 10.233 [10.067, 10.400] | 89.2 [87.4, 90.3] | 0 |
| Both resident, StartLux-4B called | 25 | 24.289 [24.000, 24.433] | 111.2 [110.6, 111.8] | 0 |
| Both resident, StartLux-4B called | 40 | 40.433 [40.067, 41.033] | 125.4 [122.3, 127.2] | 0 |
| Frozen gain cascade | 10 | 10.233 [10.067, 10.400] | 229.9 [227.5, 231.7] | 0 |
| Frozen gain cascade | 25 | 24.167 [23.900, 24.400] | 363.6 [350.6, 382.5] | 0 |
| Frozen gain cascade | 40 | 4.889 [1.700, 8.567] | 1970.4 [1927.6, 2000.0] | 325 |
| Qwen3.5-4B only | 10 | 10.233 [10.067, 10.400] | 248.8 [244.9, 255.2] | 0 |
| Qwen3.5-4B only | 25 | 23.833 [23.533, 24.367] | 434.2 [399.2, 473.8] | 0 |
| Qwen3.5-4B only | 40 | 1.056 [0.533, 1.533] | 2085.2 [2062.8, 2105.4] | 661 |

![SLO goodput by condition and nominal arrival rate, all rounds (left) and rounds r1 and r2 on one L40S (right)](slo_goodput.png)

At 40 requests/s, StartLux-4B alone and both models resident with Qwen3.5-4B idle each reached
40.433 requests/s, the frozen gain cascade 4.889 and Qwen3.5-4B alone 1.056. The cascade still
completed many requests, but queueing pushed most of them past 500 ms after their scheduled arrival;
4.889 counts only on-time successful requests and is neither the cascade's total completion
throughput nor its accuracy. Poisson arrival counts vary around the nominal rate, which makes goodput
slightly above 40 plausible. Under the same fixed configuration, the results support that the cascade
calling the fallback showed clear SLO overload at 40 requests/s and that keeping the fallback resident
without calling it showed no drop of comparable size.

### Device change across allocations

The three r0 `selected_cascade` cells ran on the L40S of the first allocation and the other 33 cells on
the L40S of the second. Both cards had the same model, driver and memory size, the frozen configuration
was identical, and the original three cells are kept byte for byte. The main tables use all three
rounds. A sensitivity analysis restricted to rounds r1 and r2, in which every condition ran on the
second card, matches the direction of the main result at 40 requests/s with fewer repeats.

| Condition, rounds r1 and r2, 40 requests/s | Goodput, requests/s: mean [min, max] |
|---|---:|
| StartLux-4B only | 40.133 [40.067, 40.200] |
| Both resident, StartLux-4B called | 40.133 [40.067, 40.200] |
| Frozen gain cascade | 6.483 [4.400, 8.567] |
| Qwen3.5-4B only | 1.317 [1.100, 1.533] |

The key `same_gpu_r1_r2` of [chart_data.json](chart_data.json) holds the r1 and r2 summaries for all
twelve condition and rate pairs.

### Dispatch stall in r0 `local_only` at 10 requests/s

In this cell, 26 consecutive requests out of 302 missed the SLO. They were scheduled to arrive between
2.491 s and 4.669 s into the measurement and were all dispatched between 4.767 s and 4.771 s; 20 of them
had already exceeded 500 ms before dispatch, and each needed less than 140 ms of worker execution. The
log's only inference JIT warning came before the measurement began, and the other two rounds logged the
same kind of warning. The evidence supports a client dispatch delay followed by a backlog and does not
support a direct attribution to JIT compilation, a cold start or the GPU. The cell stays in the main results
and was neither deleted nor rerun.

## Interpretation and limits

1. The primary interval [−0.908, +0.478] pp includes zero. The evidence does not confirm that gain
   routing improves on confidence routing, and it shows neither equivalence nor that gain is worse. The protocol promised no power to detect a 0.6 pp or any other given effect with 4,000
   questions. Only this paired comparison is inferential.
2. S2 consists of train-source articles the project had not used. They need not follow the
   distribution of the official dev or test data, and the study cannot show that the base models never
   saw them in pretraining, so the result does not transfer without qualification to the original test
   population. The class-balanced, question-weighted target also differs from a general production
   distribution. The 4,000 questions sit in 57 articles, with unanswerable questions in only 33 of them,
   which is why the interval resamples articles.
3. Gain and confidence deferred 9.575% and 11.000% of the holdout, so the primary comparison does not
   hold call volume equal. Thresholds kept their validation values and holdout quotas were not
   re-ranked.
4. Gain's +0.9 pp validation advantage over confidence did not carry over to the holdout. The negative
   gain scores help explain the policy design, and they fall short of a precise causal attribution.
   Changing thresholds or features on this holdout to claim a confirmatory improvement is ruled out.
5. The 119 questions that StartLux-4B missed and Qwen3.5-4B answered correctly show that Qwen3.5-4B's
   lower accuracy alone cannot explain every failure, and that complementary questions exist.
   Their existence does not show that a policy can find them without gold labels or Qwen3.5-4B's
   output, and more repeats of the same configuration would not fix the policy's failure to identify
   them.
6. The direct-model rows, the original V1 gate and the 5% and 20% budgets are descriptive and
   uncorrected for multiplicity. The 5% `class_conditional` policy (92.900%) deferred 6.500% of the
   holdout, so it cannot count as a strict 5% test budget; it is not promoted to a primary result and
   cannot borrow the gain cascade's measured speed. It merits later verification on a new evaluation
   set that has not been used, and further selection on this holdout is excluded.
7. Only the frozen gain cascade was served, so the serving results describe that cascade. They do not
   by themselves identify GPU contention, the KV cache or any other mechanism, and they give no general
   maximum-capacity estimate. Worker occupancy belongs to the client's eight workers. It is not GPU
   utilization. The retained VRAM peak is a sampled summary that cannot be
   reconstructed independently without the raw GPU samples.
8. Three of the 36 serving cells ran on a different physical L40S, and the r0 `local_only` cell at
   10 requests/s contains a client dispatch stall; both limitations are described above, and the
   affected cells remain in the all-round results.
9. The completion evidence does not explain why the first allocation's run stopped after three
   serving cells, and it does not show that the allocation was closed or what state the node is in.
10. The original report recommended that any extension compare a stronger fallback and a policy allowed to skip
    deferral when no positive gain is predicted, under a separate follow-up protocol, with Study 2 kept
    as a completed control. Study 3 (V3) took up both ideas on ANLI with Qwen3.5-4B and
    Qwen3.5-9B fallbacks ([Study 3 report](../v3-complete-2026-11-03/README.md)).

## Files

| File | Content |
|---|---|
| `README.md` | This summary |
| [chart_data.json](chart_data.json) | The primary difference as a proportion (`primary_difference_proportion`: estimate −0.00225, bounds, 57 clusters, 2,000 replicates, seed 6998) and per condition and rate serving summaries for all rounds (`all_rounds`, 12 rows) and for rounds r1 and r2 (`same_gpu_r1_r2`, 12 rows). Each row names its rounds and the number of distinct GPUs, then gives the mean, minimum and maximum over rounds of the offered, admitted, successful, failed, rejected, on-time, late and deferred counts, the actual offered rate, goodput, SLO, rejection and failure fractions, throughput per drained second, p50/p95/p99 of latency, client queue time, worker time and dispatch lag, the maximum dispatch lag, worker utilization, peak active workers, peak in-flight requests and drain time. |
| [primary_difference.png](primary_difference.png) | Figure of the primary comparison and its 95% interval |
| [slo_goodput.png](slo_goodput.png) | Figure of SLO goodput by condition and rate, all rounds and rounds r1 and r2 |
| [SHA256.json](SHA256.json) | SHA-256 of the source bundle, of the report files and of the audit scripts, receipts and CSV files under `.validation/v2-complete-2026-11-03-002852/`, which are kept outside Git. It also lists `RESULTS_ZH.md`, the original report text preserved at tag `course-submission-2026-11-22`. |

## Provenance

1. The accepted archive is indexed in [records/BUNDLE_INDEX.json](../../records/BUNDLE_INDEX.json) as
   `v2-complete-20261103-082852` (646 verified files, verified state
   `complete_independently_verified`), together with the two interim snapshots
   `v2-predictions-20261103-022657` and `v2-openloop-partial-20261103-072800`.
   [docs/REPRODUCIBILITY.md](../../docs/REPRODUCIBILITY.md), section 6, lists it as the Study 2 bundle.
2. All 646 manifest files and 647 safe, unique ZIP members passed size and hash checks. Against the
   previous interim bundle, 151 files were new and only 7 runtime files changed; the 449 prediction,
   data and freeze files and the 12 serving files already in that bundle were unchanged.
3. The 22 frozen Study 1 dependencies, the original V2 release and 50 earlier report and audit
   SHA-256 values were unchanged. The independent recomputation loaded the source code from the
   original release ZIP in an isolated directory, so later local V2 development changes could not
   stand in for the version that ran.
4. Before reading labels, the evaluation audit checked the freeze, the predictions, the first-access
   record, the self-hash of `evaluation.json` and the single evaluation receipt. It then parsed the
   already-evaluated sealed gold and recomputed every policy, budget, rescue and harm count and the
   2,000 article bootstraps.
5. The policy freeze preceded all holdout predictions. The last measurement drain ended at
   08:28:38.656 UTC and the services stopped at 08:28:39.441; the first recorded holdout access was at
   08:28:46.618 and the evaluation receipt at 08:28:50.192.
6. The new pilot and benchmark budget sessions closed normally, and the final benchmark run's
   controller time was 2,152.136 s. The original prediction entry's `closed=false` and an old
   initialization `last_error` are retained history and do not mean that the final return is
   incomplete. A full scan of the 25 new logs found no OOM and no
   ERROR before shutdown, and the `EngineDeadError` entries after shutdown match the SIGTERM cleanup
   sequence.
7. The audits are outside Git in `.validation/v2-complete-2026-11-03-002852/`: the archive audit, the
   independent evaluation recomputation, the 36-cell trace audit, the lifecycle and log audit, the
   per-cell, three-round and same-GPU CSV summaries and the scripts that produce them, all pinned in
   [SHA256.json](SHA256.json). The saved `evaluation.json` and `policy_freeze.json` are in the archive,
   extracted under `results/returned-v2-2026-11-03-002852/` of `<evidence-root>`.
8. [records/repo-adoption-2026-11-03.json](../../records/repo-adoption-2026-11-03.json) records the
   verification of the V2 release `decision-study-v2-2026-11-02-r1` (30 files and 22 required existing
   files) and the re-hash of the complete archive. The Decision Lab evidence
   [study.json](../decision-lab-2026-11-04/study.json) was built from the same bundle and reproduces the
   policy table and primary interval; its acceptance is
   [records/lab-2026-11-04.json](../../records/lab-2026-11-04.json).
9. [docs/RESULTS_MAP.md](../../docs/RESULTS_MAP.md) maps this report to the paper's Table 7 test
   columns, to Table 5 and Figures 2 and 4 together with the Lab evidence, and its serving data to
   Table 9 and Figure 5.
10. The original report, preserved at tag `course-submission-2026-11-22`:
    https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/reports/v2-complete-2026-11-03/RESULTS_ZH.md
