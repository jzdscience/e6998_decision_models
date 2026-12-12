# Study 2 (V2): routing policies on a fresh SQuAD holdout with open-loop serving

Study 2 (V2) asked whether a fixed online deferral policy, fitted and frozen on the calibration and
validation data of Study 1 (V1), improves accuracy on SQuAD 2.0 articles the project had not used, and
what the policy costs when it is actually served. StartLux-4B (StartLux-Decision-v1.1-4B-Instant) and
Qwen3.5-4B kept their Study 1 revisions, native interfaces, precision, prompts and runtime, and no
language-model weights were trained. The protocol and its machine-readable configuration (status
`preregistered_before_new_predictions`) were frozen in the V2 release of 2026-11-02, before any new
model prediction or holdout evaluation, so the study is pre-specified. The final bundle was accepted on
2026-11-03 after independent verification.

## Setup

| Item | Setting |
|---|---|
| Question | On a fresh SQuAD holdout, does the validation-selected online routing policy beat the validation-frozen confidence policy at a 10% validation deferral budget, and what does the frozen cascade cost under open-loop load? |
| Task | SQuAD 2.0 answerability: a binary label (answerable or unanswerable) for a passage and question. Answer-span EM/F1 is not computed. |
| Fitting data | 2,800 Study 1 calibration and validation inputs copied row by row with their labels. The 1,000 SQuAD calibration questions fit the routing heads, the 1,000 SQuAD validation questions freeze the thresholds and choose the candidate, and the 800 CLINC150 inputs (400 calibration, 400 validation) are exploratory data that support no new confirmatory CLINC conclusion. StartLux-4B's Study 1 predictions are reused; Qwen3.5-4B predictions on all 2,800 inputs were newly collected. |
| Holdout (S2) | 4,000 questions, 2,000 answerable and 2,000 unanswerable, from the 57 articles of the pinned SQuAD 2.0 train file that no Study 1 split used (their original pool assignment was development 50, calibration 5, validation 2). The manifest records 14,157 candidate questions after excluding Study 1 sample IDs, normalized inputs and contexts; answerable candidates occur in all 57 articles and unanswerable ones in 33. Exact tokenization was checked before any model ran, with no silent truncation or replacement. |
| Data files | `data/examples.jsonl` (2,800 fitting and 4,000 holdout inputs without gold), `data/fit_gold.json` (fitting labels), `sealed/holdout_gold.json` (holdout labels), `data/manifest.json` (sources, selection rules, roles, file hashes, protocol and preparation-code identity) |
| Serving workload | 200 unique Study 1 SQuAD validation inputs chosen by a fixed hash; the holdout labels stay sealed |
| Models | StartLux-4B (`startlux-models/StartLux-Decision-v1.1-4B-Instant`, revision `416088f77cfce09633906a3675c7cd2e5dabcf10`) as front model and Qwen3.5-4B (`Qwen/Qwen3.5-4B`, revision `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a`) as fallback. Kev-4B's Study 1 results are kept; an optional `holdout_kev` job exists, and the default pipeline does not run it. |
| Out of scope | ANLI, a 9B fallback, three-model agreement routing, post-deferral arbitration and live web inference |
| Policies | `confidence`: score 1 − released maximum probability, nothing fitted. `class_conditional`: logistic head for StartLux-4B correctness on the confidence logit and predicted class, score 1 − P̂(StartLux-4B correct). `gain`: one logistic head per model on those features plus `log1p(input characters)`, score P̂(Qwen3.5-4B correct) − P̂(StartLux-4B correct). `original_v1`: Study 1's refitted temperature and risk gate, unchanged, as a secondary descriptive reference. Router inputs are the current input and the StartLux-4B output already produced, never Qwen3.5-4B's output, gold or future inputs. Heads use calibration-only standardization, L2 = 0.01 with an unpenalized intercept, and a Beta(1,1) constant model for a single-class target. |
| Budgets, thresholds, selection | Primary budget 10% of validation; 5% and 20% as pre-specified descriptive sensitivity analyses. Each policy defers the highest-scoring whole score-tie groups on validation up to the budget and applies `score >= threshold` online, with explicit defer-all and accept-all states. Runtime failures always defer and any resulting budget overrun is recorded. Between `class_conditional` and `gain`, the higher validation cascade correct count wins, and ties go to `class_conditional`. Holdout quotas are never recomputed. |
| Quality metrics | Question-weighted accuracy on the class-balanced holdout, and for each policy the actual deferrals, rescues (StartLux-4B wrong, Qwen3.5-4B right after deferral), harms (the reverse), net correct change, final failures and direct-model accuracy |
| Primary endpoint and decision rule | Holdout accuracy(selected policy) − accuracy(confidence), both at the 10% validation budget, with a 95% interval. An interval that includes zero means the evidence does not confirm an improvement, and the protocol forbids reading it as equivalence or as proof of no benefit. No power was promised for a 0.6 pp or any other effect with 4,000 questions. Direct models, the original gate and the other budgets are descriptive, with no significance claims for uncorrected multiple comparisons. |
| Frozen before which data | Qwen3.5-4B fitting predictions came first. The heads were fitted on calibration, the thresholds and candidate fixed on validation, and `policy_freeze.json` (selected policy, baseline, candidates per budget, validation results, data, code, calibration and runtime identities) was written before any holdout prediction. The serving cells used the frozen policy on validation inputs. `evaluate` verifies the freeze before it opens the sealed labels and records the first access in `holdout_access.json` with an evaluation receipt; afterwards only idempotent verification of the same frozen identity and inputs is allowed. Sealing works through the study procedure and the code's checks, without encryption or file permissions. Preparation read labels only to build the balanced sample and validate the data. |
| Seeds and sampling | Holdout selection in `sha256(6998-solo-v2\|holdout\|sample_id)` order within each gold class; serving workload = the first 200 SQuAD validation inputs in a fixed hash order with seed 6998; Poisson arrival offsets from seed 6998 + 100 × round + rate index, so the four conditions of one round and rate share one schedule; condition order shuffled per round with seed 6998 + round |
| Interval method | Paired percentile bootstrap over articles: 2,000 replicates, each resampling articles with replacement together with all their selected questions and recomputing the question-weighted difference, which keeps within-article correlation; seed 6998; 95% level; 57 clusters |
| Serving design | Conditions `local_only` (only StartLux-4B resident and called), `resident_idle` (both resident, only StartLux-4B called), `selected_cascade` (both resident, frozen policy deferring) and `qwen_only`; Poisson arrivals at 10, 25 and 40 requests/s; 3 rounds; 36 cells. Each cell has a 30 s offered window (18 minutes in total, excluding start-up, warm-up and drain), 8 workers, at most 64 active plus queued requests and a 500 ms SLO from scheduled arrival to completion. A full queue records a rejection, and the arrival generator never blocks, so offered load is not reduced. Start-up and warm-up are recorded separately, and draining is bounded. System results are reported only for the selected policy that was measured, because equal deferral rates do not imply equal serving cost. |
| Serving metrics | SLO goodput = successful requests within the SLO per offered-window second, with every offered, rejected and failed request in the denominator; successful throughput per offered-window second and per drained second; p50/p95/p99 arrival-to-completion latency of admitted requests, failed ones included; rejections reported separately. Worker occupancy events are reconciled with per-request execution times, and that reconciliation is not used to claim that Little's law identifies GPU contention or capacity loss. |
| Hardware and runtime | A Slurm GPU node with one NVIDIA L40S (48 GB) and 100 GB of host RAM. vLLM 0.31.0, BF16, 8,192-token limit, no truncation, prefix caching disabled, GPU memory share 0.40 per model also when both are resident, up to 2 attempts and a 120 s timeout per prediction. The control plane `results/solo-v2/runtime-control/` reuses Study 1's installed weights and environments, and every GPU command starts with the CUDA toolchain preflight. |
| Completion criteria | Matched receipts for the three prediction jobs, a valid policy freeze, 36 cells with raw traces and occupancy records, and an `evaluation.json` whose sealed identity matches. A ZIP, a CPU mock run or a single output file is no proof of a successful remote run. |
| Protocol | [configs/v2_protocol.json](../../configs/v2_protocol.json). The original Chinese protocol and runbook are preserved at tag `course-submission-2026-11-22`: [V2_PROTOCOL_ZH.md](https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/docs/V2_PROTOCOL_ZH.md) and [CONTINUE_V2_ZH.md](https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/docs/CONTINUE_V2_ZH.md). |
| Code | [decision_study/v2/](../../decision_study/v2/) (`cli.py`, `data_v2.py`, `policies.py`, `study.py`, `openloop.py`, `runner_v2.py`, `identity.py`), [scripts/run_v2.sh](../../scripts/run_v2.sh), [scripts/verify_v2_release.py](../../scripts/verify_v2_release.py), tests `tests/test_v2_*.py`, release manifest [V2_RELEASE_MANIFEST.json](../../V2_RELEASE_MANIFEST.json) (release `decision-study-v2-2026-11-02-r1`). The package also holds the first CPU Decision Lab (`lab-build`, `lab`), which replays Study 1 evidence only; the Study 2 and Study 3 views came later in `decision_study/lab/` ([records/lab-2026-11-04.json](../../records/lab-2026-11-04.json)). |

## How it was run

`<runtime-parent>` is the node directory that contains the runtime root `decision-study/`
(`<runtime-root>`).

1. The release package `decision-study-v2-ready.zip` holds a top-level `decision-study/` with the V2
   module, scripts, documents and the prepared `results/solo-v2/data/` and `results/solo-v2/sealed/`.
   It was unpacked without overwriting existing files and verified read-only.

   ```bash
   cd <runtime-parent>
   unzip -n decision-study-v2-ready.zip
   cd decision-study
   .venv-controller/bin/python scripts/verify_v2_release.py
   ```

   The verifier stops if an existing V2 file differs and also checks the frozen Study 1 source files
   and toolchain entry points. The node needed no new SQuAD download, no Gradio and no change to the
   model environments.
2. In a newly obtained allocation, the runtime was initialized with the remaining hours that the
   platform showed.

   ```bash
   read -rp "Remaining hours shown by the platform: " HOURS_LEFT
   bash scripts/run_v2.sh init-runtime \
     --new-allocation --session-hours-left "$HOURS_LEFT" \
     --v1-dir results/solo-v1 --output-dir results/solo-v2

   bash scripts/run_v2.sh status \
     --v1-dir results/solo-v1 --output-dir results/solo-v2
   ```

   `--new-allocation` records the confirmation that the allocation is new; it creates no job and does
   not probe the deadline. Initialization writes `results/solo-v2/runtime-control/` and leaves every
   Study 1 session, prediction, calibration and analysis file untouched.
3. The whole study then ran through the `pipeline` command.

   ```bash
   bash scripts/run_v2.sh pipeline \
     --v1-dir results/solo-v1 --output-dir results/solo-v2
   ```

   The pipeline runs these steps in a fixed order.
   1. Qwen3.5-4B predictions on the 2,800 fitting inputs (job `qwen_fit`).
   2. CPU fitting, validation selection and freezing of the online policy.
   3. StartLux-4B and Qwen3.5-4B predictions on the 4,000 holdout questions (jobs `holdout_startlux`
      and `holdout_qwen`), without scoring.
   4. The 36 open-loop cells on the validation workload with the frozen selected policy.
   5. Verification of the freeze and prediction identities, the first opening of the holdout labels,
      and the primary comparison with its article-cluster interval.
   6. Export of the result bundle.

   Each prediction job first reruns the Study 1 development cases serially on the new allocation,
   compares them with the Study 1 serial smoke reference and checks exact tokenizer lengths. A
   mismatch stops the job; no model, precision or data substitution happens. Prediction shards are
   journaled so an interrupted job resumes, and a changed configuration or source file is refused with
   nothing overwritten.
4. Within a valid allocation, rerunning the same `pipeline` command resumes and skips completed jobs
   and cells whose identity matches. Single steps use the same directories and release.

   ```bash
   bash scripts/run_v2.sh run --job qwen_fit \
     --v1-dir results/solo-v1 --output-dir results/solo-v2
   bash scripts/run_v2.sh fit \
     --v1-dir results/solo-v1 --output-dir results/solo-v2
   bash scripts/run_v2.sh run --job holdout_startlux \
     --v1-dir results/solo-v1 --output-dir results/solo-v2
   bash scripts/run_v2.sh run --job holdout_qwen \
     --v1-dir results/solo-v1 --output-dir results/solo-v2
   bash scripts/run_v2.sh benchmark \
     --v1-dir results/solo-v1 --output-dir results/solo-v2
   bash scripts/run_v2.sh evaluate \
     --v1-dir results/solo-v1 --output-dir results/solo-v2
   bash scripts/run_v2.sh export \
     --v1-dir results/solo-v1 --output-dir results/solo-v2
   ```

   After an allocation ends, a new allocation is initialized with `init-runtime --new-allocation` and
   its real remaining hours, and completed results with matching identity are kept. After the freeze,
   `fit` only verifies and returns the existing policy, and `evaluate` with the same identity is an
   idempotent check. Changing the policy or the sample after seeing the holdout requires a new
   prospective protocol.
5. The outputs sit under `results/solo-v2/`, and `<runtime-root>/results/solo-v2/exports/v2_bundle.zip`
   was returned for acceptance. The pipeline tries to export after the main collection and on every
   normal or abnormal exit, and the bundle excludes weights and environments.

   | Path | Content |
   |---|---|
   | `predictions-jobs/qwen_fit/` | 2,800 predictions, smoke and completion receipts |
   | `predictions-jobs/holdout_startlux/` | 4,000 StartLux-4B holdout predictions |
   | `predictions-jobs/holdout_qwen/` | 4,000 Qwen3.5-4B holdout predictions |
   | `policy_freeze.json` | Selected policy, thresholds, fits and source identities |
   | `openloop/` | 36 cells with raw traces, occupancy events and settings |
   | `holdout_access.json` | Freeze and manifest identity used at the first evaluation |
   | `evaluation.json` | Primary comparison, 95% article-cluster interval and descriptive metrics |
   | `diagnostics/last_error.json` | Stage and traceback of the latest failure |
   | `exports/v2_bundle.zip` | Result and diagnostic bundle |

6. Every returned bundle was archived under its SHA-256 in `records/bundles/` of `<evidence-root>` and
   indexed in [records/BUNDLE_INDEX.json](../../records/BUNDLE_INDEX.json). For the final bundle
   `v2-complete-20261103-082852-f340f4b159cb.zip`, independent audits loaded the V2 source from the
   original release ZIP in an isolated directory. They checked the 646 manifest files, the sample
   identities and failure counts of every job, the configuration and traces of all 36 cells, the freeze
   binding and the evaluation denominators, and then recomputed every policy metric and the 2,000
   article bootstraps from the raw predictions and the evaluated sealed gold. The bundle entered the
   index as `complete_independently_verified`, and the report's `SHA256.json` pins the audit files.

## Deviations and incidents

1. On 2026-11-02 the first read-only release check on the node stopped with
   `File differs from release: decision_study/artifacts.py`. The node held an older exporter version of
   that file that had been shipped and audited earlier; the file is imported by the CUDA preflight, and
   Study 2 uses its own exporter. The repaired release `decision-study-v2-2026-11-02-r1` accepts exactly
   two recorded earlier SHA-256 values for that file and keeps every science file strict, and no model
   experiment was rerun for the repair. The pre-repair manifest and verifier are kept in
   [records/release-repairs/v2-release-r1/before/](../../records/release-repairs/v2-release-r1/before/), and
   [TROUBLESHOOTING.md](../TROUBLESHOOTING.md) lists the error.
2. Study 2's GPU commands validate and reuse the isolated CUDA 13.0 build toolchain with cuRAND
   ([configs/cuda_build_toolkit_13_0_flashinfer.txt](../../configs/cuda_build_toolkit_13_0_flashinfer.txt))
   through the preflight in `scripts/run_with_cuda_tools.py`. That toolchain came from the Study 1 pilot
   on 2026-11-01 and 2026-11-02, when Qwen3.5-4B's FlashInfer sampling JIT first failed because the
   model environment mixed nvcc, crt and nvvm 13.4.92 with CUDA runtime 13.0.96, and then failed on a
   missing `curand.h`. The second repair revision installed nvcc, crt and nvvm 13.0.88 with runtime
   13.0.96 from NVIDIA's cuda-toolkit 13.0.3 metadata into a directory outside the model environment,
   and the third added `nvidia-curand` 10.4.0.35 in a new directory; the sampling check and the
   Qwen3.5-4B smoke then passed on 2026-11-02. The "V2" and "V3" in the names of those recovery notes
   count repair revisions and are unrelated to the study numbering; the notes are preserved at tag
   `course-submission-2026-11-22`
   ([RECOVER_QWEN_CUDA_V2_ZH.md](https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/docs/history/RECOVER_QWEN_CUDA_V2_ZH.md),
   [RECOVER_QWEN_CUDA_V3_ZH.md](https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/docs/history/RECOVER_QWEN_CUDA_V3_ZH.md)).
3. The first allocation's pipeline completed the 10,800 predictions and the policy freeze; an interim
   export taken before the serving step (`v2-predictions-20261103-022657`) was verified as
   `prediction_completions_present_performance_and_evaluation_absent`. The run then ended after the
   three r0 `selected_cascade` cells. The terminal returned to the prompt without a visible error, and
   the next export (`v2-openloop-partial-20261103-072800`) held 3 of the 36 cells and no evaluation. The
   completion evidence does not explain the cause of this exit. After a new allocation was confirmed,
   the runtime was re-initialized with `init-runtime --new-allocation`, and `benchmark`, `evaluate` and
   `export` finished the study. The three completed cells passed their completion check and were
   skipped, the other 33 cells ran on a second L40S of the same model, driver and memory size, and the
   final bundle kept the 449 prediction, data and freeze files and the 12 earlier serving files byte for
   byte. The report therefore adds a sensitivity analysis restricted to rounds r1 and r2, in which all
   conditions ran on the second card.
4. In r0 `local_only` at 10 requests/s, a client dispatch stall made 26 consecutive requests out of 302
   miss the SLO; their worker execution stayed below 140 ms. The cell stays in the main results without
   deletion or rerun.
5. The protocol, data, models, policy freeze and evaluation code were not changed after the freeze, and
   no GPU step was rerun to obtain a better result.

## Results and evidence

On the 4,000 S2 questions, gain routing scored 91.600% and confidence routing 91.825%, with deferral
rates of 9.575% and 11.000%; the primary difference was −0.225 pp, 95% interval [−0.908, +0.478] pp.
At 40 requests/s the frozen gain cascade's mean SLO goodput was 4.889 requests/s, against 40.433 for
StartLux-4B alone and 1.056 for Qwen3.5-4B alone. The
[report README](../../reports/v2-complete-2026-11-03/README.md) has the full tables and limits,
[chart_data.json](../../reports/v2-complete-2026-11-03/chart_data.json) the serving summaries, and
[records/BUNDLE_INDEX.json](../../records/BUNDLE_INDEX.json) the archive identity and verified state.

[All experiments](../EXPERIMENTS.md)
