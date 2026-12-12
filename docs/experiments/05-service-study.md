# CPU/GPU service study under a 500 ms SLO

The CLINC CPU baselines timed one CPU batch, and those timings could not be compared with the GPU
services of Study 1 (V1); their report proposed measuring MiniLM as a CPU deployment with the same
inputs, arrivals, concurrency and end-to-end clock. Protocol `clinc-service-v1`, fixed on 2026-11-05
before any new measurement, served four direct deployments with one CLINC150 workload, a common client
and a 500 ms service-level objective (SLO), and counted the correct responses delivered on time from
the actual HTTP outputs. The CLINC test inputs had been evaluated in Study 1 and in the CPU baselines,
so the quality component is retrospective, and the five repeats measure service variability. The
measurement ran on 2026-11-05 and 2026-11-06 in two Slurm allocations and was accepted on 2026-11-07;
errata to the report followed on 2026-11-08.

## Setup

| Item | Setting |
|---|---|
| Conditions | MiniLM-400 and MiniLM-1600 on the CPU (the frozen all-MiniLM-L6-v2 encoder and saved logistic-regression heads of the CPU baselines; one numeric thread, batch size 1, real tokenization and encoding per request with no cache) and StartLux-4B (StartLux-Decision-v1.1-4B-Instant) and Qwen3.5-4B on the GPU (fixed Study 1 revisions, BF16, Study 1 interface and prompts, thinking disabled). Direct services only, with no router or cascade. |
| Data | The 600 CLINC main-test inputs of Study 1 (450 banking, 150 out-of-scope), sent in shuffled complete cycles; the 64 CLINC development inputs for warm-up only |
| Load | Poisson arrivals at 5, 25 and 100 requests/s; the four conditions share one arrival schedule and sample order per repeat and rate (15 schedules); 180 s per cell, 5 repeats, 60 cells, 3 hours of offered window and 469,804 offered requests |
| Order | Conditions within each repeat and rates within each condition were shuffled in advance |
| Client | 16 workers, at most 64 requests active or queued, one HTTP attempt per offer, 30 s timeout; offers rejected by the full client count in the denominator |
| Metrics | Timely correct outputs per second (correct responses completed within 500 ms of the scheduled arrival, divided by 180 s), completions per second, rejections, per-cell latency p50, p95 and p99; each condition and rate is summarized by the median, minimum and maximum over the five repeats |
| Primary endpoint and decision rule | Timely correct goodput per condition and rate, described by its median and range; no test or decision rule. No confidence intervals, because repeated requests are not independent samples. |
| Frozen before data | Protocol, rates, order, the 15 schedules and the 60-cell plan before the measurement; quality was scored only after all 60 cells were frozen and an evaluation-access receipt was written, and collection never read the gold. No rate was added after the results were seen. |
| Seeds | Protocol seed 6998, from which the arrival schedules, sample orders and cell orders are derived |
| Cell isolation | Fresh service and serial 64-input warm-up per cell, drain of at most 60 s after the window, a parent watchdog with 5 s grace, and the service stopped before the next cell; startup lies outside the offered window and is recorded separately |
| Hardware and runtime | A Slurm GPU node with one NVIDIA L40S (48 GB) and an AMD EPYC 7643 CPU; vLLM 0.31.0 with a GPU memory share of 0.4 and one GPU service resident at a time, StartLux front end limited to 16 requests in flight; CPU services on port 18120 with the CPU environment `.venv-cheap-baselines`. Resource samples cover CPU affinity, process CPU time and RSS, and GPU memory, utilization and power. |
| Protocol file | [configs/service_study_protocol.json](../../configs/service_study_protocol.json) |
| Code | `decision_study/service_study/` at commit `8b5370d8aea7ed57dc42c92f4fe07bcf023a8e07` |

## How it was run

`<runtime-root>` is the node's runtime directory with the controller environment, the 4B weights and
the earlier results, and `<source-checkout>` is a clean clone at the delivered commit.

1. Before any cell the suite verifies the accepted CPU-baseline artifacts in
   `<runtime-root>/results/aux-clinc-cheap-v1`, the eight MiniLM files in
   `<runtime-root>/results/aux-clinc-cheap-v1-inputs/model` and the existing environments, which it
   neither installs nor upgrades. The `prepare` stage writes the 600 inputs, the 64 warm-up inputs,
   the 15 shared schedules and the 60-cell list without reading the Study 1 gold.
2. One command ran the service study and then the StartLux-9B size control (section 6) serially on
   the single GPU:

   ```bash
   cd <source-checkout>
   bash scripts/run_followup_suite.sh <runtime-root>
   ```

   It reads the remaining allocation time from `SLURM_JOB_ID` and `squeue` and keeps a 5-minute margin,
   and it stops without touching other processes if the GPU already runs a compute process.
3. Each cell starts its service, warms it up on the 64 development inputs, offers the scheduled
   requests for 180 s, drains, and stops the owned process group. The completion receipt binds the plan,
   the per-request traces, the worker occupancy and the resource samples.
4. Rerunning the same command in the same allocation verifies and skips completed cells. After a real
   change of Slurm job the command takes `--new-allocation`, which refuses an unchanged job ID. An
   interrupted cell is resumed only with an explicit `--resume-interrupted`, which starts a new attempt
   and keeps the old one. If an evaluation-access receipt exists without a final evaluation, the
   program stops for review.
5. The service stage can be inspected and exported on its own:

   ```bash
   export PYTHON_BIN=<runtime-root>/.venv-controller/bin/python
   bash scripts/run_service_study.sh status --output-dir <runtime-root>/results/aux-clinc-service-v1-r2
   bash scripts/run_service_study.sh export --output-dir <runtime-root>/results/aux-clinc-service-v1-r2
   ```

   The CLI also provides `prepare`, `init-runtime`, `pipeline` and `evaluate`; `prepare` and `start`
   need `--v1-dir`, `--bundle-dir`, `--model-dir`, `--cpu-python` and `--output-dir`, and
   `--session-hours-left` supplies the remaining hours when `squeue` cannot be queried.
6. `FOLLOWUPS_COMPLETE` marks that both pipelines reached their final evaluation; `MEASUREMENT BUNDLE`
   and `DIAGNOSTIC BUNDLE` mark intermediate or fault snapshots. The final bundle
   `<runtime-root>/results/aux-clinc-service-v1-r2/exports/service_study_bundle.zip` was archived as
   `records/bundles/service-complete-20261106-d212c130c707.zip` (SHA-256
   `d212c130c707a30fc9b99be759e0ec4386000b21fca0792dbe2867b619e0998b`, 776 members).
7. Acceptance combined archiving with full CRC and SHA-256 checks, independent audits on 2026-11-06
   that re-parsed all 390,571 successful responses and recomputed every saved metric, a rerun of the
   four audit scripts from the repository on 2026-11-07 (13 of 14 outputs byte-identical, one differing
   only in an archive path) and a standard-library recount from the raw traces. The audit commands
   are in [reports/followups-2026-11-06/audit/README.md](../../reports/followups-2026-11-06/audit/README.md),
   and `bash scripts/reproduce_cpu.sh --only audits-1106` reruns them against the tracked receipts.
   The acceptance record is
   [records/followups-acceptance-2026-11-06.json](../../records/followups-acceptance-2026-11-06.json).

The original Chinese protocol and runbook are preserved at tag `course-submission-2026-11-22`:
[SERVICE_STUDY_PROTOCOL_ZH.md](https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/docs/SERVICE_STUDY_PROTOCOL_ZH.md)
and [RUN_FOLLOWUPS_ZH.md](https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/docs/RUN_FOLLOWUPS_ZH.md).

## Deviations and incidents

1. The first start on 2026-11-05 at commit `81e390c` stopped before any service ran. The full
   pip-freeze check of the first planned cell found 201 of the 202 expected lines; the fresh checkout no
   longer exposed the old runtime's `decision-study==0.1.0` metadata, and all other bytes were identical.
   No cell ran, and the diagnostic bundle was archived
   ([records/service-startup-diagnosis-2026-11-05.json](../../records/service-startup-diagnosis-2026-11-05.json)).
   Commit `8b5370d` added `decision_study/runtime_compat.py`, which keeps the new checkout first on the
   import path and puts the original project root second so that the existing metadata is found. The
   expected hashes stayed unchanged, the failed output directory was kept, and the run continued in new
   `-r2` output directories ([records/followups-runtime-repair-2026-11-05.json](../../records/followups-runtime-repair-2026-11-05.json)).
2. The one-second probe of the CPU port stopped the suite with `Could not verify that port 18120 is
   unused: timed out` before the next CPU cell started. Errors are recorded at 2026-11-05 23:43:55 UTC
   and 2026-11-06 08:32:42 UTC. After the first stop `ss` and `pgrep` showed no listener or process,
   and rerunning the same command verified and skipped the completed cells
   ([records/service-port-interruption-2026-11-05.json](../../records/service-port-interruption-2026-11-05.json)).
   The probe ran before any attempt was created, so the stops left no interrupted attempt, and each of
   the 60 cells has one complete attempt.
3. The measurement used two allocations, 47 cells in Slurm job 66103994 and 13 in job 66376166, on
   nodes with different L40S devices and CPU affinity sets. Only the 5 requests/s group of repeat r3
   is split across them, with MiniLM-400 on the second node.
4. On 2026-11-06 an 80 MB intermediate service bundle (31 completed cells, SHA-256
   `165134a176c5df7228d1dc51453220b8073ed1c1f3403161490cc4e6321246e4`) was found on the analysis
   machine. It was overwritten through iCloud by the final bundle of the same name before it could be
   archived by SHA, and only its metadata remain
   ([records/service-local-transfer-2026-11-06.json](../../records/service-local-transfer-2026-11-06.json)).
5. The final service bundle (about 150 MB) was too large for chat upload and was copied to the
   analysis machine directly; a split-transfer tool prepared meanwhile is documented in
   [records/service-chunk-transfer-2026-11-06.json](../../records/service-chunk-transfer-2026-11-06.json).
6. Errata of 2026-11-08 corrected four statements of the original report (all services meeting the
   SLO at 25 requests/s, MiniLM using about 0.5 CPU core, startup time and memory units, and batching as
   the cause of GPU label changes) without changing data, audits or figures; the report README lists
   them.

## Results and evidence

At 100 requests/s the median timely correct outputs per second were 93.43 for MiniLM-1600, 90.92 for
MiniLM-400, 0.46 for StartLux-4B and 0.09 for Qwen3.5-4B; the GPU services still completed 64.71 and
47.48 requests per second, almost all after 500 ms. At 25 requests/s the medians ranged from 22.01 to
23.52, and Qwen3.5-4B finished 22,332 of 22,591 offers (98.85%) on time. The report is
[reports/followups-2026-11-06/README.md](../../reports/followups-2026-11-06/README.md), and the data are
[aggregates.csv](../../reports/followups-2026-11-06/evidence/service/aggregates.csv),
[cells.csv](../../reports/followups-2026-11-06/evidence/service/cells.csv) and
[resource-summary.csv](../../reports/followups-2026-11-06/evidence/service/resource-summary.csv).

[All experiments](../EXPERIMENTS.md)
