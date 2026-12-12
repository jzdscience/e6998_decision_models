# StartLux-9B size control on ANLI

Study 3 (V3) compared StartLux-4B (StartLux-Decision-v1.1-4B-Instant), Qwen3.5-4B and Qwen3.5-9B on
the official ANLI test. The size control adds StartLux-9B on the same 3,200 items and reuses the
accepted predictions of the other three models, so that the same-family step from 4B to 9B and the
family difference at the 9B size can be read side by side. Protocol `size-control-anli-v1` was fixed
on 2026-11-05 and fits no policy, tunes nothing and selects no route. Study 3 had already evaluated
these items, so the comparison is a retrospective fixed-recipe control, and it makes no claim of an
unseen confirmation or of an architecture-causal effect. The collection ran on 2026-11-06 and was
accepted on 2026-11-07.

## Setup

| Item | Setting |
|---|---|
| Data | The Study 3 ANLI official test, 3,200 items (R1 1,000, R2 1,000, R3 1,200), with the Study 3 prompts and label order; the 90 Study 3 development inputs for smoke passes only. All 3,290 inputs were length-checked with the official renderer and tokenizer, and an over-length input would have stopped the run. |
| New model | StartLux-9B, `startlux-models/StartLux-Decision-v1.1-9B-Instant` at revision `18a17f734966b213b2f00fa9c915e8b9af2a9b20`, with `config.json`, `decision_config.json` and the weight index pinned by SHA-256; BF16, native choice temperature 1.1014 (StartLux-4B uses 1.1103), `max_model_len` 8192, bidirectional, `think_mode` never, `none_check` and `allow_none` false, prefix caching disabled, no truncation |
| Reference models | StartLux-4B, Qwen3.5-4B and Qwen3.5-9B, 3,200 predictions each from the Study 3 archive, verified against their recorded hashes and paired by item |
| Collection | Serial (concurrency 1), at most 2 attempts per item, 120 s timeout, results saved atomically every 25 items; errors count as wrong answers |
| Metrics | Pooled accuracy, failures, accuracy per round, and paired counts of items only StartLux-9B or only the reference answered correctly |
| Primary endpoint and decision rule | Primary descriptive comparison StartLux-9B − Qwen3.5-9B, secondary StartLux-9B − StartLux-4B, every round reported. There is no decision rule and no equivalence or causal claim, and no checkpoint, round or rerun was chosen by accuracy. |
| Frozen before data | The run configuration was frozen after the GPU check and before the formal predictions. The Study 3 gold, pinned by SHA-256, was read only after all predictions were complete and the first evaluation-access receipt was written. |
| Interval method | Paired percentile bootstrap over normalized premises, 2,000 replicates, seed 6998; a premise that appears in several rounds is resampled jointly; the estimand is the pooled question-weighted accuracy difference |
| Hardware and runtime | A Slurm GPU node with one NVIDIA L40S (48 GB), one resident model, the existing vLLM 0.31.0 environment with the fixed StartLux plugin and CUDA toolchain, GPU memory share 0.8; the run stops if the GPU already has a compute process |
| Protocol file | [configs/size_control_protocol.json](../../configs/size_control_protocol.json) |
| Code | `decision_study/size_control/` at commit `8b5370d8aea7ed57dc42c92f4fe07bcf023a8e07` |

## How it was run

`<runtime-root>` is the node's runtime directory with the controller environment and the completed
Study 3 output, and `<source-checkout>` is a clean clone at the delivered commit.

1. The size control ran as the second stage of `bash scripts/run_followup_suite.sh <runtime-root>`,
   after the 60 service cells of section 5. To run it alone, the entry point is:

   ```bash
   cd <source-checkout>
   export PYTHON_BIN=<runtime-root>/.venv-controller/bin/python
   bash scripts/run_size_control.sh start \
     --v1-dir <runtime-root>/results/solo-v1 \
     --v3-dir <runtime-root>/results/solo-v3 \
     --output-dir <runtime-root>/results/aux-size-control-v1-r2
   ```

   `--v3-dir` has to be the complete Study 3 output with its six prediction jobs, policy freeze and final
   evaluation. The remaining time comes from `SLURM_JOB_ID` and `squeue` with a 5-minute margin, or from
   `--session-hours-left` where the cluster cannot be queried; a new Slurm session needs a changed job
   ID and `--new-allocation`.
2. Replacing `start` with a stage name runs one stage with the same three paths: `prepare` verifies and
   copies the public inputs and the Study 3 predictions without reading the test gold; `init-runtime`
   binds the isolated run and session metadata; `download` fetches the pinned 9B checkpoint (about
   19.3 GB of tensors); `smoke` runs the GPU and token checks and the two development passes and
   freezes the configuration; `collect` produces the 3,200 formal predictions; `evaluate` scores a
   complete, frozen collection; `status` checks the state without reading the gold or using the GPU;
   `export` writes the current state, which may be partial; `pipeline` continues through all stages in an
   initialized session.
3. Each start ran 90 × 2 serial smoke calls and saved every attempt. Formal predictions were saved every
   25 items, and a restart verifies the configuration against the freeze and skips saved sample IDs. The
   completion record binds all predictions, raw responses, exact-token records and the smoke results.
4. The configuration froze at 17:04:55 UTC on 2026-11-06, the first formal prediction came at
   17:09:02, the last at 17:11:24, the evaluation-access receipt at 17:11:36 and the evaluation at
   17:11:38. If an access receipt had existed without a final evaluation, the program would have stopped
   for review.
5. `SIZE_CONTROL_COMPLETE` marks the end of the pipeline. The bundle
   `<runtime-root>/results/aux-size-control-v1-r2/exports/size_control_bundle.zip` was archived as
   `records/bundles/size-control-complete-20261106-f427f7762bac.zip` (SHA-256
   `f427f7762bac745d9316cb02195c09f98ab551794de1da047509be7f9fe7d1ed`, 166 members), without weights or
   environments.
6. Acceptance verified the archive, 32 source files and the Study 3 reference hashes, re-parsed the raw
   responses, rescored all four models and redid the premise bootstrap independently of the project
   code. A standard-library recount on 2026-11-07 matched the correct counts and the four paired counts.
   The audit commands are in [reports/followups-2026-11-06/audit/README.md](../../reports/followups-2026-11-06/audit/README.md),
   and the acceptance record is
   [records/followups-acceptance-2026-11-06.json](../../records/followups-acceptance-2026-11-06.json).

The original Chinese protocol and runbook are preserved at tag `course-submission-2026-11-22`:
[SIZE_CONTROL_PROTOCOL_ZH.md](https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/docs/SIZE_CONTROL_PROTOCOL_ZH.md)
and [RUN_SIZE_CONTROL_ZH.md](https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/docs/RUN_SIZE_CONTROL_ZH.md).

## Deviations and incidents

1. The startup repair of 2026-11-05 (section 5, commit `8b5370d`) also covered this experiment, which
   therefore wrote to the new output directory `aux-size-control-v1-r2`; the blocked first start had not
   reached the size control.
2. The health endpoint reported `prefix_cache` as true, while the launch flag `--no-enable-prefix-caching`,
   the engine log and the plugin log show caching disabled. Study 3 had the same conflict. The launch
   configuration is taken as authoritative, the original health response is kept, and the runtime audit
   is recorded as `PASS_WITH_DISCLOSED_METADATA_CONFLICT`.
3. An `EngineDeadError` appears in the shutdown log after the service was deliberately stopped, when all
   3,200 predictions had already completed.
4. The collection had no errors or retries, both smoke passes gave identical argmax labels, and the
   3,290 inputs were 177–356 tokens long with no truncation.

## Results and evidence

StartLux-9B answered 2,454 of 3,200 items correctly (76.69%), 2.50 percentage points (pp) above
StartLux-4B (95% interval [1.34, 3.81]) and 10.47 pp above Qwen3.5-9B ([8.78, 12.29]), and it was above
StartLux-4B in each of the three rounds. The 3,200 formal predictions took 141.8 s of serial collection. The report is
[reports/followups-2026-11-06/README.md](../../reports/followups-2026-11-06/README.md), and the data are
[size-evaluation.json](../../reports/followups-2026-11-06/size-evaluation.json) and
[evidence/size/metrics-audit.json](../../reports/followups-2026-11-06/evidence/size/metrics-audit.json).

[All experiments](../EXPERIMENTS.md)
