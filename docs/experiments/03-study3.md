# Study 3 (V3): ANLI routing with Qwen3.5-4B and Qwen3.5-9B fallbacks

In Study 2 (V2) the fixed-budget gain policy showed no advantage over confidence routing on the
independent holdout, and to fill its budget it sometimes deferred requests whose predicted net gain was negative.
Study 3 (V3) tested on a new task whether deferring only when the predicted gain is positive beats
confidence routing under the same 10% validation budget cap, and it compared Qwen3.5-4B and Qwen3.5-9B
fallbacks to see whether a larger fallback brings direct quality and complementarity that routing can
use. All 442 train and 35 dev articles of the pinned SQuAD 2.0 source had been used by Study 1 (V1) and
Study 2, so the study moved to ANLI three-way inference, which the project had not run. The protocol
was pre-specified on 2026-11-03 before any ANLI model prediction, with Qwen3.5-9B fixed as the primary
fallback whatever the validation or test outcomes, and the final bundle was accepted on 2026-11-03.

## Setup

| Item | Setting |
|---|---|
| Question | Does `positive_gain` routing with the Qwen3.5-9B fallback beat `confidence` routing with the same fallback on the full official ANLI test, both frozen at a 10% validation cap? |
| Task | ANLI three-way inference (entailment, neutral, contradiction), rounds R1 to R3, with no round chosen by results. Model input is the premise, the hypothesis and fixed label descriptions; the `reason` field, gold labels and adversarial metadata are never included. |
| Source | `anli_v1.0.zip` (URL in the protocol), SHA-256 `e5c058f2bb4e6190b0651badca2c590e45db95248f8b28cde674615ee40820bf` |
| Splits | Development 90 (10 per round × class) for exact-token checks and serial smoke, with no quality stopping rule; calibration 1,800 (200 per round × class) to fit both correctness models; validation 900 (100 per round × class) to freeze thresholds only; all three from the official train split. The holdout is the complete official test set of 3,200 items (R1/R2/R3 = 1,000/1,000/1,200), used once for the primary evaluation, in 2,854 normalized premise groups; a premise repeated across rounds keeps one `group_id`. The official dev split served only the source audit. |
| Leakage control | Official train and dev share premises with test, so the split names alone do not prevent leakage. All test UIDs are kept, and training candidates exclude test premises and normalized test inputs. Duplicate training inputs with conflicting labels are dropped as a group; same-label duplicates keep the lexicographically first UID. The remaining premises are assigned 60/30/10 to calibration, validation and development by a seeded hash, then each role draws its per-round × class quota without topping up any pool. The four roles share no premise or full input, and every exclusion and count is recorded in the manifest. Calibration, validation and development labels are stored apart from the holdout labels. |
| Models | StartLux-4B (`startlux-models/StartLux-Decision-v1.1-4B-Instant`, revision `416088f77cfce09633906a3675c7cd2e5dabcf10`, GPU memory share 0.40) as front model; Qwen3.5-4B (`Qwen/Qwen3.5-4B`, revision `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a`, 0.40) and Qwen3.5-9B (`Qwen/Qwen3.5-9B`, revision `c202236235762e1c871ad0ccb60c8ee5ba337b9a`, 0.80) as fallbacks. The three models ran sequentially. The 0.80 share is the pre-specified reservation for Qwen3.5-9B running alone, and whether the model would fit beside a 4B model was left open. |
| Inference | vLLM 0.31.0, BF16, 8,192-token limit, no silent truncation. Qwen models return constrained label JSON with temperature 0, seed 6998, thinking off and at most 64 output tokens; StartLux-4B uses its native choice interface with `think_mode=never`. Formal predictions run at concurrency 1 with up to 2 attempts and a 120 s timeout. An over-length input, a dependency mismatch or a resource shortage blocks the run, with no sample replacement, quantization, lower precision or silent model change. |
| Policies, per fallback | `confidence`: score 1 − the StartLux-4B maximum probability. `class_conditional`: logistic head for front-model correctness on the confidence logit and predicted-class one-hot, deferring by predicted error. `fixed_gain`: difference of the two correctness heads, filling the largest feasible set within the budget. `positive_gain`: the `fixed_gain` heads, with only scores strictly above zero eligible, so the budget may stay unused and a policy with no eligible request freezes at no deferral. The gain features are the logit of the released maximum probability, the three-class predicted one-hot and `log1p(state characters)`. Standardization and both logistic heads use calibration only, with L2 = 0.01, an unpenalized intercept and a Beta(1,1) constant model for a single-class target. No primary candidate is chosen among the four. |
| Thresholds | Descending complete score-tie groups up to the 10% validation cap; no holdout top-k or quota recomputation. A front-model runtime failure forces deferral, its budget overrun is reported, and failures are neither deleted nor scored as correct. |
| Metrics | Question-weighted accuracy, actual deferral, rescues, harms, failures and oracle complementarity, with R1, R2 and R3 also reported separately |
| Primary endpoint and decision rule | Holdout accuracy(`positive_gain`, Qwen3.5-9B) − accuracy(`confidence`, Qwen3.5-9B), both at the 10% validation cap; `positive_gain` may defer less, and the actual call volume is reported separately. An interval that spans zero means the improvement is unconfirmed and proves neither equivalence nor an ineffective policy. A no-deferral policy is a valid result when no request has positive predicted gain, and thresholds may not be changed afterwards to obtain deferrals or a positive result. Direct accuracies, the other policies with both fallbacks, per-round tables, rescues and harms, failures and oracle complementarity are descriptive, with no significance claims for uncorrected multiple comparisons. The oracle uses gold labels and cannot be deployed. |
| Frozen before which data | The three fitting jobs (8,100 predictions) were verified before the freeze, which binds the protocol, source code, data and the three fitting prediction sets; the three holdout jobs (9,600 predictions) followed. Only after the configuration, samples, shards, raw responses, smoke records and completion receipts of all six jobs passed was a first-access receipt bound to the freeze written, and only then was sealed gold read. Collection, `fit` and `status` never parse sealed gold, and sealing is a procedural control without encryption. After the first result, only idempotent recomputation with the same identity is allowed. |
| Seeds and sampling | Seed 6998. Premise role from `sha256(seed\|solo-v3-anli\|premise-role\|premise_hash)`, first 16 hex digits modulo 1,000,000: below 600,000 calibration, below 900,000 validation, otherwise development. Within each role, hash order per round × class. Qwen decoding seed 6998 at temperature 0; bootstrap seed 6998. |
| Interval method | 2,000 paired percentile bootstrap replicates over normalized premise groups; each replicate resamples whole groups with replacement, including groups that span rounds, and computes the pooled question-weighted difference, so R3's 1,200 items carry more weight than an equal-round average would give them |
| Smoke and stopping | Each model launch runs two serial passes over the 90 development inputs and keeps the raw responses, probabilities and failures (1,080 calls over the six launches of an uninterrupted run). These passes test repeat execution and the interface of the same model and prove no correctness against another implementation. The run stops on an exact-token preflight failure, a smoke failure, a model or runtime identity mismatch, or more than 1% terminal runtime errors after more than 50 new inputs; holdout accuracy never stops the run, replaces a model or changes a threshold. |
| Hardware and runtime | A Slurm GPU node with one NVIDIA L40S (48 GB) and 100 GB of host RAM. The two 4B snapshots, the Python environments and the CUDA toolkit are reused read-only; the Qwen3.5-9B weights (about 19.3 GB of parameters) and new caches go to `results/solo-v3/runtime-work/`. Each role has its own control plane. |
| Performance scope | Serial per-request collection latency and device and resource provenance only. No cascade performance claim is made, adding the two models' serial latencies gives no same-GPU cascade speed, and Study 2's gain-cascade speed is not carried over. A co-resident 9B cascade and longer open-arrival measurement would need a separately frozen configuration after development-only feasibility checks. |
| Completion criteria | Six valid completion receipts, the policy freeze, the first-access receipt, `evaluation.json` and the evaluation receipt. The intermediate bundles share the name `v3_bundle.zip` and are no proof of completion. |
| Protocol | [configs/v3_protocol.json](../../configs/v3_protocol.json), status `prespecified_before_anli_model_predictions`. The original Chinese protocol and runbook are preserved at tag `course-submission-2026-11-22`: [V3_PROTOCOL_ZH.md](https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/docs/V3_PROTOCOL_ZH.md) and [RUN_V3_ZH.md](https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/docs/RUN_V3_ZH.md). |
| Code | [decision_study/v3/](../../decision_study/v3/) (`cli.py`, `data.py`, `policies.py`, `stats.py`, `study.py`, `runtime.py`, `identity.py`), [scripts/run_v3.sh](../../scripts/run_v3.sh), [scripts/verify_v3_release.py](../../scripts/verify_v3_release.py), [scripts/build_v3_release.py](../../scripts/build_v3_release.py), tests `tests/test_v3_*.py`, release manifest [V3_RELEASE_MANIFEST.json](../../V3_RELEASE_MANIFEST.json) and release record [records/releases/v3-anli-2026-11-03.json](../../records/releases/v3-anli-2026-11-03.json) (release `decision-study-v3-anli-2026-11-03`, 25 new files and 22 required existing files) |

## How it was run

`<runtime-parent>` is the node directory that contains the runtime root `decision-study/`
(`<runtime-root>`).

1. The release package `decision-study-v3-ready.zip` adds only `decision_study/v3/`, the V3 scripts,
   documents, protocol and tests, and the prepared data under `results/solo-v3/`. It was placed beside
   the existing `decision-study/` directory, unpacked without overwriting files and verified read-only.

   ```bash
   cd <runtime-parent>
   unzip -n decision-study-v3-ready.zip
   cd decision-study
   .venv-controller/bin/python scripts/verify_v3_release.py
   ```

   The package neither repairs nor overwrites an existing V2 tree, and V3 imports no V2 code. The
   verifier accepts the earlier exporter SHA-256 that had been audited before and blocks any other
   unknown difference.
2. The study was started inside the running Slurm allocation with the `start` command.

   ```bash
   bash scripts/run_v3.sh start
   ```

   `start` reads `SLURM_JOB_ID`, accepts only that job's `RUNNING` record in `squeue` and sets the V3
   deadline to the reported `TIME_LEFT` minus five minutes. A second `start` in the same allocation
   resumes from the last completed stage without extending the deadline. The command uses no fixed 16,
   20 or 24 hours and no shell variable `HOURS_LEFT`, so a pasted command cannot be read as the
   duration. When the shell cannot query Slurm but the platform shows the real remaining time, the
   hours can be given explicitly; they must satisfy 0 < hours ≤ 24, and no five-minute margin is
   subtracted.

   ```text
   bash scripts/run_v3.sh start --session-hours-left <hours>
   ```

   Runs with non-default locations add `--v1-dir <v1-dir> --output-dir <v3-dir>` to every command, and
   the V3 output must stay outside the Study 1 and Study 2 output trees.
3. The pipeline ran in a fixed order and exported an intermediate bundle after each job.
   1. Bind the existing 4B weights, the vLLM environment and the repaired CUDA toolchain, and check the
      original file identities and the session.
   2. Collect StartLux-4B, Qwen3.5-4B and Qwen3.5-9B predictions on the 2,700 calibration and
      validation inputs, one model at a time, with an exact-token preflight before each launch and the
      two-pass serial smoke on the 90 development inputs after it.
   3. Fit and freeze the four policies for each fallback on the CPU; the primary method and fallback
      were fixed beforehand.
   4. Collect the three models' predictions on the 3,200 holdout inputs, one model at a time.
   5. After full verification, record the first label access, compute the primary comparison and the
      descriptive results, and export the final bundle.

   An uninterrupted run makes 17,700 formal predictions plus 1,080 development smoke calls. The three
   models are never resident together, and Qwen3.5-9B in BF16 reserves 80% of GPU memory on its own.
4. The same entry point resumes and inspects the run without redoing finished work.

   ```bash
   bash scripts/run_v3.sh pipeline
   bash scripts/run_v3.sh start --new-allocation
   bash scripts/run_v3.sh status
   bash scripts/run_v3.sh export
   ```

   Within the same allocation `pipeline` resumes the run, and `start --new-allocation` serves a real
   change of allocation once `SLURM_JOB_ID` points to the new job; it only updates the time limit and
   does not extend the old job. `status` and `export` show progress or re-export without starting a
   model. Resumption fills in only formal predictions that were not persisted, a service restart
   repeats the development smoke, and complete jobs whose evidence verifies are skipped without starting
   a service. Data, shards, the freeze and the first evaluation stay unchanged. A failure prints
   `BLOCKED` and the path of a diagnostic bundle, and a second pipeline must not run at the same time.
5. The run counts as complete only when both `FINAL BUNDLE` and `V3_COMPLETE` appear. The returned file
   was `<runtime-root>/results/solo-v3/exports/v3_bundle.zip`; it excludes the weights, environments and
   caches in `runtime-work` and keeps configurations, logs, raw responses, shards, policies, the
   label-access receipt and the evaluation receipt. A normal finish stops the study's services, and the
   platform allocation is managed separately.
6. The returned bundle was archived under its SHA-256 as
   `records/bundles/v3-return-20261103-232529-a8d0dc672d83.zip` in `<evidence-root>` and extracted to
   `results/returned-v3-2026-11-03-152529/`. Independent audits checked the archive against the release,
   checked identities and refitted the freeze, recomputed all statistics with a script that imports none
   of the project's scoring, routing or storage functions, and audited the runtime logs. The bundle
   entered [records/BUNDLE_INDEX.json](../../records/BUNDLE_INDEX.json) as
   `complete_independently_verified`, and the report's `SHA256.json` pins the audit files.

## Deviations and incidents

1. The study ran in a single Slurm allocation, about 71 min 55 s from initialization to final export,
   and its 18,780 calls had no failure and no retry. No protocol revision is recorded.
2. StartLux-4B's health metadata reports `prefix_cache` as true, while the launch command and both
   engine start-up logs disable prefix caching. The report keeps this metadata inconsistency as
   recorded and relies on the actual launch configuration; the original health response was not
   rewritten.
3. Refitting the freeze locally with NumPy 2.5.4 gave 65 floating-point differences, the largest
   8.88e−16, while every validation metric and every fit and holdout routing decision matched. The
   original freeze and its hash were kept, and the statistics were recomputed with the original frozen
   parameters.
4. Before GPU work, the V3 runtime validates the isolated `cuda-13.0-flashinfer-curand10.4.0.35`
   toolchain against
   [configs/cuda_build_toolkit_13_0_flashinfer.txt](../../configs/cuda_build_toolkit_13_0_flashinfer.txt)
   and runs `scripts/cuda_toolchain_preflight.py`. This is the toolchain from the Study 1 pilot repairs
   described under Study 2, Deviations and incidents, item 2.

## Results and evidence

With the Qwen3.5-9B fallback, `positive_gain` froze at zero deferral and scored 74.188% on the 3,200
ANLI test items, equal to direct StartLux-4B, while `confidence` scored 73.594% and deferred 23.219% of
the test items after 10% on validation. The primary difference was +0.594 pp, 95% interval
[−0.528, +1.674] pp. Qwen3.5-9B alone scored 66.219% and Qwen3.5-4B alone 55.406%. The
[report README](../../reports/v3-complete-2026-11-03/README.md) has all tables and limits,
[chart_data.json](../../reports/v3-complete-2026-11-03/chart_data.json) the figure data, and
[records/BUNDLE_INDEX.json](../../records/BUNDLE_INDEX.json) the archive identity and verified state.

[All experiments](../EXPERIMENTS.md)
