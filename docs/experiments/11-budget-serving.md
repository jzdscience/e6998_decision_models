# Budget-serving follow-up: online 10% cap on the StartLux-4B → StartLux-9B cascade

In Study 4 the secondary StartLux-4B → StartLux-9B front router at 18,000 labels answered 1,290 of
1,737 eligible dev inputs correctly at the exact offline 10% quota, against 1,263 for direct
StartLux-4B and 1,295 for direct StartLux-9B, while its frozen threshold deferred 438 inputs (25.22%).
This follow-up measured the quality and serving trade-off of that frozen cascade when a live
controller caps StartLux-9B calls causally at one per ten arrived offers, next to direct StartLux-4B,
direct StartLux-9B, the uncapped threshold and random deferral under the same cap. A live controller
cannot reproduce the whole-batch top-10% ranking, and the protocol made no advance promise of the
same accuracy.
The design (protocol `anli-budget-serving-v1` revision 1) was fixed on 2026-11-16 before any node run.
The study is retrospective because the cascade was chosen after a secondary Study 4 result had been
seen and all 1,737 inputs had been evaluated. It ran on 2026-11-17 and was accepted on 2026-11-18.

## Setup

| Item | Setting |
|---|---|
| Workload | The 1,737 eligible dev inputs (1,540 premise groups) of Study 4, offered in seeded, shuffled complete cycles; within each repeat and rate all five conditions receive the same Poisson arrival trace and input order. Repeated offers are workload instances of the same inputs |
| Models | StartLux-4B (revision `416088f77cfce09633906a3675c7cd2e5dabcf10`, native temperature 1.1103, service and engine ports 18380 and 18381) and StartLux-9B (revision `18a17f734966b213b2f00fa9c915e8b9af2a9b20`, native temperature 1.1014, ports 18390 and 18391), read-only from the existing installations; vLLM in BF16, `max_model_len` 8,192, `max_num_seqs` 64, no truncation, prefix cache off; no fine-tuning, quantization or model substitution |
| Frozen policy | Study 4 cell `startlux9b/n18000/front` from `fitting/models.json`: selected candidate 2, L2 0.01, threshold 0.027109315183045934, deferral when gain ≥ threshold. The gain is computed from the live StartLux-4B answer with the frozen `front_features` and two `score_head` calls; saved dev scores or deferral IDs are never used for routing. No head fitting, L2 selection, threshold calibration or controller selection took place |
| Conditions | `direct4b` (StartLux-4B, memory share 0.90), `direct9b` (StartLux-9B, 0.90), and three co-resident pair conditions with shares 0.40 + 0.50: `threshold` (StartLux-9B whenever gain ≥ threshold), `budget` (threshold candidates under the cap) and `random` (Bernoulli(0.10) candidates after StartLux-4B, under the same cap). Every condition is assigned one L40S |
| Budget rule | R(t) ≤ floor(O(t)/10), with O(t) the offers that have arrived in the cell, client-rejected ones included, and R(t) the StartLux-9B permits issued. The scheduler registers each offer under a lock before admission, and a worker gets a permit only if reserved < offered // 10, checked and incremented under the same lock. Permits start at zero, with no credit from future arrivals, no refund and no retry; failures consume permits, and counters restart in every warm-up, preflight stage and cell |
| Failure accounting | A denied valid candidate keeps the StartLux-4B answer. A failed StartLux-4B call is a forced candidate that still needs a permit in capped conditions and stays failed when denied. A permit granted after the shared deadline has run out stays charged and is recorded as unused. A StartLux-4B answer rejected by `front_features` is a `router_input` failure with no permit and no StartLux-9B call. An unusable HTTP 200 body (JSON `null`, non-JSON, non-UTF-8, over 1 MiB, invalid answer) is an `invalid_response` failure recorded with its phase. All failures stay in every denominator |
| Load | Poisson arrivals at 10, 20, 40 and 80 requests/s, 120-second windows, 3 repeats, 60 cells; rates shuffled within each repeat and the five conditions shuffled within each repeat and rate |
| Client and deadlines | 16 workers, at most 64 requests in flight, one HTTP attempt per model call. Scheduling delay and client queueing count toward the SLO. Once a worker starts, both stages share min(30 s, remaining drain), a late answer is a deadline failure and never starts the fallback, and an offer that finishes after its shared deadline is recorded as `offer_after_deadline`. Drain at most 60 s after the window, watchdog grace 5 s, cleanup reserve 180 s, startup at most 1,200 s per role |
| Warm-up | The first 30 of the 90 Study 3 (V3) train-source development inputs in `sample_id` order, served serially; pair conditions call both roles. No ledger carries over and warm-up is not formal evidence |
| Metrics | The primary metric is timely-correct answers per second at the 500 ms SLO, the number of correct labels actually returned within 500 ms in the 120-second offer window divided by 120. Secondary metrics are the same count at 1,000 ms; offered, admitted, rejected, failed, late and successful counts; accuracy among successful responses and correct answers per offer with explicit denominators; StartLux-9B attempts per offer, reservations, candidates, grants and denials; live rescues and harms where both stages answered; p50, p95 and p99 latency and queueing; GPU memory, model and router timing |
| Decision rule | The protocol defines no pass rule. Each cell reports its three repeats with median, minimum and maximum, and paired differences are taken per repeat. All prespecified cells are kept, the three repeats support no significance claim, and offline accuracy is never multiplied by throughput |
| Frozen before labels | All 60 cells' raw traces, budget ledgers and verified stops went into `freeze.json` before gold was parsed; earlier steps only hashed the gold file. The labels had already been viewed in Study 4 |
| Seeds | Protocol seed 20261116. Formal traces come from `make_schedule(workload, rate, 120, 20261116 + 1000 × repeat + rate)`, with the integer seed for arrival gaps and seed + 1,000,000 for the input shuffle; the preflight concurrency trace uses 20261116 + 424242 and the smoke trace 20261116 + 434343. Rate order uses `random.Random("20261116:rates:<repeat>")` and condition order `random.Random("20261116:conditions:<repeat>:<rate>")`. Random flags use `random.Random("20261116:random-candidates:r<repeat>-rate<rate>")` with one `rng.random() < 0.1` per offer (`"20261116:random-candidates:preflight-smoke"` for the smoke), written to `flags/` before measurement and independent of labels, scores and completion order |
| Hardware | A Slurm GPU node with one NVIDIA L40S (48 GB; 46,068 MiB total); the GPU model and driver are part of each role's run identity |
| Protocol file | [configs/budget_serving_protocol.json](../../configs/budget_serving_protocol.json) |
| Code | `decision_study/budget_serving/` (17 modules), `scripts/run_budget_serving.sh`, `scripts/archive_learnability_embeddings.py`; release commit `cb817901f35401855cea7bd92cccc8551f46044d` |

## How it was run

1. On 2026-11-16 the software was accepted locally and released on branch
   `anli-budget-serving-2026-11-16` (commit `cb817901`, parent `41dfb75`). The full suite in the release
   checkout gave 828 passed, 46 conditional skips and 64 subtests, and a whole-command simulation with
   fake Slurm, GPU and model services exercised the real controller, freeze, gold gate, audit and export;
   see [records/budget-serving-2026-11-16/](../../records/budget-serving-2026-11-16/README.md).
2. A separate checkout on the node was pinned to that commit, and inside an L40S allocation the study
   ran with `bash scripts/run_budget_serving.sh <runtime-root>`. The wrapper refuses a source directory
   inside the runtime root, uses `<runtime-root>/.venv-controller/bin/python`, clears `PYTHONHOME`,
   `PYTHONSTARTUP`, the user site, `HOURS_LEFT` and `DECISION_STUDY_DEADLINE_EPOCH`, sets `PYTHONPATH`
   to the checkout and confirms that `decision_study` imports from it. Remaining time is read only from
   the current Slurm job. Output goes to `<runtime-root>/results/aux-anli-budget-serving-v1`.
3. The program then works through these stages, continuing after each successful gate:
   1. It checks the fixed Study 4 files by SHA-256 (hashing the gold bytes without parsing labels),
      takes the 1,737 eligible dev inputs from `data/examples.jsonl`, checks their membership and the
      1,540 premise groups, loads the frozen head and threshold, and confirms the historical values
      87 of 900 and 438 of 1,737.
   2. It writes an immutable `study.json`, input copies, the 12 Poisson and complete-cycle schedules,
      the random flags and the fixed order of the 60 cells, and creates four run-control directories.
   3. It reads the actual Slurm job and remaining time and runs the native process-ownership self-test
      once per allocation.
   4. One supervised worker writes a raw tokenizer report for each of the four controls (direct4b,
      direct9b, pair4b, pair9b) covering the 1,737 formal and 90 development inputs without truncation.
   5. Three deployment preflights (direct4b, direct9b, pair) each serve the 90 development inputs
      serially, run a 30-second concurrency check at 10 requests/s (in the pair deployment every
      request calls both roles and is labelled `preflight_forced_both`), and run a 10-second policy
      smoke at 10 requests/s for each condition of the deployment (threshold, budget and random for
      the pair), each with a fresh ledger. Passing depends on engineering validity alone, meaning valid
      answers, no model, interface, timeout, deadline or client-rejection error, intact budget
      invariants, healthy services after load and a verified stop. The pair deployment must also show
      HTTP calls of both roles in flight at the same time as seen by the client, which says nothing
      about GPU kernel concurrency. Accuracy and goodput are not pass criteria.
   6. The 60 formal cells run in the fixed order. Each restarts its services (StartLux-4B first in the
      pair conditions), warms up on 30 development inputs, measures a 120-second window with a fresh
      ledger, drains for at most 60 s, stops the services and has the parent verify ownership and GPU
      cleanup.
   7. Once all 60 cells are accepted it writes `freeze.json`, then a gold access receipt bound to the
      freeze, reads gold for the 1,737 IDs, stores the pinned Study 4 gold bytes as
      `evaluation/source-gold.json`, evaluates, re-audits from the raw evidence and writes `REPORT.md`.
   8. It runs the optional archiving of the 176 Study 4 embedding arrays,
      `python -I -B scripts/archive_learnability_embeddings.py`, into
      `<output-root>/exports/learnability-embeddings/` (status `PASS_ARCHIVED_ONLY` or `INCOMPLETE`; the
      study result and exit code do not depend on it), exports the result bundle, split into
      `.partNNNN` pieces with a `*.parts.json` manifest above 48 MiB, and writes
      `exports/TRANSFER-*.json` with every file to download and its SHA-256.
4. The worst-case watchdog ceiling of an attempt is the number of roles × 1,200 s + serial inputs ×
   30 s + all windows and drains + 5 s grace + 180 s cleanup. An attempt starts only if the allocation
   has at least the ceiling plus 180 s left; otherwise the program writes a checkpoint.

   | Attempt | Ceiling (s) |
   |---|---:|
   | Tokenizer reports (four reports at 1,200 s each) | 4,985 |
   | direct4b or direct9b preflight | 4,245 |
   | Pair preflight | 5,585 |
   | Direct formal cell | 2,465 |
   | Pair formal cell | 3,665 |

5. `STUDY_COMPLETE` together with `RESULT BUNDLE: ...` and `TRANSFER MANIFEST: ...` marks a finished
   study. `STUDY_CHECKPOINT` exports a checkpoint bundle; in a new allocation the same command confirms
   a different job ID, uses `sacct` to prove the old job ended, repeats the ownership self-test and
   continues. `BLOCKED` with `DIAGNOSTIC BUNDLE: ...` keeps the failed attempt, and after investigation
   `bash scripts/run_budget_serving.sh <runtime-root> --retry-failed` opens a new `attempt-000N` once the
   failed attempt has a valid parent stop receipt. A change of source, protocol or runtime root requires
   a new output root, for example `--output-dir <runtime-root>/results/aux-anli-budget-serving-v1-r2`.
   Progress can be read with
   `<runtime-root>/.venv-controller/bin/python -B -m decision_study.budget_serving status --output-dir <runtime-root>/results/aux-anli-budget-serving-v1`.
6. The node reported completion at 10:30 UTC on 2026-11-17. All 60 cells ran in one Slurm job on one
   L40S with one driver version; the formal cells ran from 05:56:49 to 10:28:27 UTC (210 to 424 s each),
   the freeze was written at 10:29:00 and the gold access receipt at 10:29:22. The joined archive was
   stored as `records/bundles/budget-serving-complete-20261118-a7ea868624ab.zip` (SHA-256
   `a7ea868624abb356b9dc627bd180610f7098a890199ac5f2d001edb58225f939`, 96,952,826 bytes).
7. Acceptance verified the 9 transfer files and the 81 source files against the release and
   regenerated all 12 formal schedules exactly. The parts were joined and the official audit ran in the
   same release checkout:

   ```bash
   python3 -B -m decision_study.budget_serving join --manifest <path>/budget_serving_result-<id>.zip.parts.json \
     --target <path>/budget_serving_result-<id>.zip
   python3 -B -m decision_study.budget_serving audit --output-dir <extracted-bundle>
   ```

   The official audit (`PASS`) checks the source closure and configs byte for byte, regenerates traces
   and random flags from their seeds, and replays the freeze, plans, supervision and stop receipts,
   deployment commands, warm-ups, raw answers, live gains, ledgers, fallback journal and all metrics.
   An independent audit that uses only the standard library and NumPy then recomputed every value
   (`PASS_INDEPENDENT_SERVING_AUDIT`, 33 gates, 1,856,775 checks):

   ```bash
   .venv-cheap-baselines/bin/python -I -B scripts/audit_budget_serving_return.py \
     --extracted <extracted-serving-bundle> \
     --zip <evidence-root>/records/bundles/budget-serving-complete-20261118-a7ea868624ab.zip \
     --study4-root <study4-overlay> \
     --output <new-output-directory>
   ```

   The figures come from
   `.venv-lab/bin/python reports/budget-serving-2026-11-18/make_figures.py --input reports/budget-serving-2026-11-18 --output reports/budget-serving-2026-11-18`.
   Placeholders and the audit's checks are explained in the
   [report](../../reports/budget-serving-2026-11-18/README.md#reproduce-the-audit).

## Deviations and incidents

1. The last pre-release review round on 2026-11-16 led to five fixes. Freeze verification now
   recomputes every binding from disk, accepted receipts must list every earlier attempt so that none
   can be deleted, unusable HTTP 200 bodies become failures with a replayable decode phase, malformed
   answers with `NaN` or lone surrogates no longer break trace writing, and HTTP errors are classified
   before the size limit. The runbook also dropped a wrong statement that logs over 32 MiB would stay
   out of the bundle.
2. Execution details that the protocol JSON does not encode as numbers were fixed at software
   finalization and appended to the protocol text, and they did not change during the run. They cover
   the pair-control mapping (the pair preflight starts through `threshold`, and the three pair
   conditions share the pair controls), four tokenizer reports with 1,200 s each, the seed derivation
   listed above, the `router_input` and `invalid_response` failure rules, the GPU driver as part of the
   run identity (a node with another driver cannot join a started study), start margins that cover the
   full watchdog ceiling (about 64 minutes for a pair cell and 96 minutes for the pair preflight), an
   offline audit on the released source recorded in `study.json`, and a freeze that must match the
   full evidence inventory, the receipts and the source fingerprint.
3. The independent audit script failed in runs 01 to 05 because of its own reading format and check
   conditions, which were corrected; run-06 is the accepted run, and the failed runs are kept as
   diagnostics outside Git.
4. Rebuilt from timestamps alone, saturated cells show up to 18 instants per cell with 65 overlapping
   requests, because `measurement.py` records the dispatch time before taking one of the 64 in-flight
   slots and records completion before releasing it. Every such instant has an earlier request that
   completed between the offer's dispatch time and its worker start, so the limit of 64 always held.
5. During acceptance the report was corrected for MiB and GiB units, for the comparison of KV-cache
   concurrency estimates with `max_num_seqs`, for reporting measured SLO values in place of an
   aggregate compliance claim, and for using medians and repeat-specific comparisons.

## Results and evidence

The ledger kept StartLux-9B attempts at 0.09928 to 0.09996 per offer in the 12 capped cells, with
zero errors, deadline misses and unused permits across all 269,195 offers. At 20 and 40 requests/s the
capped cascade returned 0.11 to 0.29 more timely-correct answers per second within 500 ms than direct
StartLux-4B and 0.20 to 0.58 fewer than direct StartLux-9B in every repeat; at 80 requests/s direct
StartLux-4B kept 55.86 [55.65, 58.21] per second while every deployment calling StartLux-9B fell to
0.19 to 0.49 with 19.7% to 39.8% of offers rejected at 64 requests in flight. Tables, figures and
limits are in [reports/budget-serving-2026-11-18/README.md](../../reports/budget-serving-2026-11-18/README.md),
with the data in [summary.csv](../../reports/budget-serving-2026-11-18/summary.csv),
[cells.csv](../../reports/budget-serving-2026-11-18/cells.csv) and
[paired.csv](../../reports/budget-serving-2026-11-18/paired.csv), and acceptance in
[records/budget-serving-return-2026-11-18-acceptance.json](../../records/budget-serving-return-2026-11-18-acceptance.json).
The original protocol and runbook, preserved at tag `course-submission-2026-11-22`, are at
<https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/docs/BUDGET_SERVING_PROTOCOL_ZH.md>
and <https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/docs/RUN_BUDGET_SERVING_ZH.md>.

[All experiments](../EXPERIMENTS.md)
