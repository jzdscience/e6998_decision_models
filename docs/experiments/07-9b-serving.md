# 9B serving follow-up: larger front model or 9B fallback on ANLI

Study 3 (V3) froze its routing policies on ANLI, and its primary `positive_gain` policy deferred nothing. The
StartLux-9B size control of 2026-11-06 then found direct StartLux-9B (StartLux-Decision-v1.1-9B-Instant)
2.50 points more accurate than StartLux-4B (StartLux-Decision-v1.1-4B-Instant), 95% CI 1.34 to 3.81, and more
accurate than every evaluated cascade with a 9B generative fallback. Both were sequential quality
measurements, and no 9B deployment had been measured under serving load. This follow-up compared two ways of
upgrading a StartLux-4B service on the same L40S, workload, arrival process and client: replacing the front
model with StartLux-9B, or keeping StartLux-4B and adding a Qwen3.5-9B fallback. It asked which deployment
returns more timely correct answers per second at each arrival rate, and at which tested rates every repeat
keeps at least 99% of requests timely and successful. Deployments, rates, metrics and comparisons were fixed
in protocol `anli-upgrade-service-v1` before the formal cells. The study is retrospective, because Study 3
had already scored the ANLI test and the cascade policy was chosen from those results. It was accepted on
2026-11-10.

## Setup

| Item | Setting |
|---|---|
| Data | 3,200 ANLI test items from Study 3 (holdout split of `data/examples.jsonl`, SHA-256 `a470ad01…`), served in shuffled complete cycles; 90 Study 3 development inputs for warm-up and preflight only; Study 3 sealed gold (SHA-256 `ed3525b7…`) |
| Models | StartLux-4B `416088f7`, StartLux-9B `18a17f73` (native temperature 1.1014), Qwen3.5-9B `c2022362`; weights reused read-only from the Study 1 (V1) installation, the size control and Study 3, with no download |
| Conditions | StartLux-4B direct (GPU memory share 0.40), StartLux-9B direct (0.50), and a cascade of StartLux-4B (0.40) with a Qwen3.5-9B fallback (0.50) resident on the same GPU |
| Cascade policy | Study 3's frozen `policies.qwen9b.class_conditional`, threshold 0.272907934835248, policy file SHA-256 `28efefe7…`; on the saved Study 3 predictions it defers 766 of 3,200 items (23.94%) at 74.41% accuracy. A front response is normalised to the role `startlux4b` before routing, a malformed router input is recorded as `router_input` and never routed, and a failed front call is forced to the fallback |
| Load and client | Poisson arrivals at 10, 20, 40 and 80 requests/s, 120 s per cell, 3 repeats, 36 cells; 16 workers; at most 64 requests in flight or queued, with excess offers rejected; one HTTP attempt per model call; per-offer budget min(30 s, remaining drain) from worker start; drain of up to 60 s; both cascade stages share one monotonic deadline |
| Metrics | Correct goodput (requests answered correctly within the SLO, scored from returned labels, divided by 120 s) at a 500 ms primary and a 1,000 ms secondary SLO, timed from scheduled arrival and including client queueing; offers, successes, rejections, latency percentiles, live deferral, KV capacity, sampled GPU memory and startup time |
| Primary endpoint and decision rule | Correct goodput at 500 ms as median, minimum and maximum over three repeats. The comparisons fixed in advance were StartLux-9B against the cascade at each rate on paired schedules, with StartLux-4B alongside; every tested rate at which all three repeats have at least 99% of offers timely and successful, written as "all pass up to 80" or "none among the tested rates" in the two extreme cases and never called maximum stable capacity; live accuracy against the historical predictions of the same successful IDs. No significance test |
| Frozen before data | Protocol revision 4, the arrival tables and run order, and the three preflight PASS receipts, whose hashes are bound into every cell plan. The preflight never compared goodput or read test gold, and the gold was read only after all 36 cells were frozen. Legitimate label differences or missed SLOs could not trigger threshold changes, dropped repeats or reruns |
| Seeds and sampling | Seed 6998 for the arrival schedules and sample sequences; for each repeat and rate the three deployments share one arrival table and sample order and run back to back; seeded shuffles of the rate order within a repeat and of the deployment order within a repeat and rate |
| Intervals | None; the three repeats describe serving variability and are summarised by median and range |
| Hardware and runtime | One Slurm allocation (job 1224376) on a Slurm GPU node with one NVIDIA L40S (48 GB); vLLM 0.31.0, BF16, `max_model_len` 8,192, prefix caching and chunked prefill off, StartLux frontend `--max-inflight 16`, Qwen thinking off with constrained JSON labels of at most 64 tokens, `--max-num-seqs 64` on every vLLM engine; fresh services and a 90-input serial warm-up per cell, with a confirmed stop before the next cell |
| Protocol file | [configs/upgrade_study_protocol.json](../../configs/upgrade_study_protocol.json) (`anli-upgrade-service-v1`, revision 4) |
| Code package | `decision_study/upgrade_study/` (`identity`, `runtime`, `launcher`, `client`, `cell`, `study`, `cli`) at source commit `7c81947`; entry point `scripts/run_upgrade_study.sh`; tests in `tests/test_upgrade_study.py` |

## How it was run

1. Before the node run, the implementation was accepted on a CPU-only Mac. The upgrade-study tests covered
   the policy replay, the shared deadline and late responses, service cleanup (including a half-started
   launch and a worker that ignores SIGTERM), plans, metrics, resume checks, stop confirmation, watchdogs and
   the timing of the gold read. A CLI rehearsal on the real Study 1, Study 3 and size-control evidence
   replaced only the GPU launcher, `nvidia-smi`, the hardware doctor, the CUDA toolchain check, the tokenizer
   run, the model services and the legacy environment scope, and shortened the schedule to one 2 s cell per
   deployment. The final software review passed with 417 tests passed, 11 skipped and 64 subtests.
2. A clean source checkout on the GPU node, pinned to the accepted commit, ran the preflight against the
   existing runtime directory, which holds the controller environment and the Study 1, Study 3 and
   size-control results:

   ```bash
   bash scripts/run_upgrade_study.sh <runtime-root> --preflight-only
   ```

   The script runs `prepare`, `init-runtime` and `preflight` into `<runtime-root>/results/aux-anli-upgrade-service-v1-r2`
   and requires at least 30 minutes of allocation before each condition. Each deployment was cold-started
   once with the formal commands, shares and token limits. The preflight counted tokens for all 3,200 formal
   and 90 development inputs per role without truncation, sent the 90 development inputs serially in an owned
   child process (watchdog 90 × 30 s plus 5 s), and ran a concurrent check of 16 workers at 10 requests/s for
   30 s in which the cascade forced every request to the fallback (`preflight_forced_deferral`). Errors,
   timeouts, deadlines, failed health checks, OOM or engine exit, a missed watchdog, a failed stop check, and
   for the cascade a lack of overlap between the two engines or a success that skipped the fallback marked
   the condition FAIL. The run printed `PREFLIGHT_COMPLETE`, and the bundle `exports/upgrade_study_bundle.zip`
   was returned for review. A transient failure allows `--retry-preflight`; OOM, insufficient KV cache or
   engine exit require a new protocol revision.
3. After the preflight was accepted, the same checkout ran the formal measurement:

   ```bash
   bash scripts/run_upgrade_study.sh <runtime-root>
   ```

   `start` re-verified the prepared files and the three PASS receipts against their raw evidence and ran the
   36 cells in the fixed order, each requiring at least 18 minutes of remaining allocation. Every cell
   restarted its services, warmed up on the 90 development inputs in an owned child process, offered 120 s of
   open-loop Poisson arrivals, drained for up to 60 s and stopped its services. The controller then signalled
   only residual members of its own process groups that started after the deployment began, confirmed an
   idle GPU and wrote `services/<cell>/finished.json`. After all 36 cells were complete and frozen, the
   controller read the gold, evaluated and exported the bundle, printing `UPGRADE_STUDY_COMPLETE`.
4. Recovery options existed and were not needed. `--resume-interrupted` re-verifies completed cells from
   their raw traces, plans and resource files and adds a new attempt for an interrupted cell;
   `--new-allocation` registers a different Slurm job and never extends the old deadline; a measured cell
   without a confirmed stop keeps its `complete.json` as `unaccepted-complete.json` and is measured again on
   resume. `python -m decision_study.upgrade_study status|export|evaluate --output-dir <output-dir>` inspects,
   exports or evaluates an existing output without measuring.
5. The returned bundles were archived by SHA-256 under `records/bundles/` in the evidence root and indexed
   in [records/BUNDLE_INDEX.json](../../records/BUNDLE_INDEX.json), and the repository verifiers at `7c81947`
   re-checked the settings, the three preflight receipts, all 36 cells, the freeze and
   the evaluation identity. Two independent standard-library audits then read the raw ZIPs, an integrity
   audit with 2,097 checks and a metric replay of all 36 cells from the raw traces and sealed gold. Their
   receipts are pinned in [records/upgrade-service-acceptance-2026-11-10.json](../../records/upgrade-service-acceptance-2026-11-10.json),
   and `bash scripts/reproduce_cpu.sh --strict --only audits-9b,report-9b` reruns the portable audits and the
   report tables ([REPRODUCIBILITY.md](../REPRODUCIBILITY.md), section 3).

## Deviations and incidents

1. The design draft (revision 1) was revised three times on 2026-11-08 before any formal cell. A design
   review made the 0.50 memory figures estimates for a preflight to confirm, added an explicit lifecycle contract for the
   two-service controller, introduced the shared cascade deadline and turned the historical replay into a
   regression check (revision 2). An implementation review found four failure paths, reproduced with local
   probes: an unregistered fallback worker after a half-started launch, a cached preflight PASS accepted
   without its raw evidence, a child process accepted after its watchdog deadline, and late responses
   counted as successes. Their repairs made revision 3.
2. The first node preflight (revision 3, source commit `fe7f9d2`, diagnostic at 06:25 UTC on 2026-11-09)
   passed StartLux-4B and failed StartLux-9B at engine start. vLLM 0.31 refused the default `max_num_seqs` of
   256 because only 151 Mamba state blocks fit in the 0.50 share (KV cache 2.45 GiB, 65,104 tokens). The
   cascade did not run, the failed process group was registered and the stop check found no residue.
   Revision 4 kept all shares, added `--max-num-seqs 64` to every vLLM engine and used a new output
   directory. The revision 3 output is archived as `upgrade-preflight-r3-20261109-c9392e10dfad.zip` and was
   never reused.
3. The revision 4 preflight passed for all three deployments. The formal run finished every cell in one
   attempt within one allocation without interruption.
4. The cell `r0-startlux4b-rate20` had 78 requests later than 500 ms and one client rejection, with most of
   the waiting outside the recorded model calls and the cause not isolated. It was kept as measured and is
   included in every summary.
5. The results review narrowed several readings of the returned data. The pass sets describe tested rates
   only, live accuracy is compared with the matched historical subset, the KV cache of the preflight
   (2.93 GiB for the 9B engines) differs from every formal start (4.22 GiB), the forced-deferral preflight
   latency is an end-to-end figure, and the preflight's "148 s overlap" is a sum of pairwise HTTP interval
   intersections whose wall-clock union is 14.7769 s.
6. The health endpoint reports `prefix_cache=true` while the launch arguments and effective configuration
   disable it, and the per-cell `finished.json` stop receipts are checked separately from the hashes bound
   in `freeze.json`. Both points are disclosed in the report.

## Results and evidence

Median correct goodput at 500 ms was 7.467, 15.333, 30.750 and 0.292 per second for direct StartLux-9B
against 6.950, 12.758, 0.367 and 0.150 for the cascade at 10, 20, 40 and 80 requests/s; at 80 requests/s
direct StartLux-4B reached 38.258 (58.408 at 1,000 ms). Passing rates under the 99% rule at 500 ms were
{10, 40} for StartLux-4B, {10, 20} for StartLux-9B and none for the cascade. The report is
[reports/upgrade-9b-serving-2026-11-09/README.md](../../reports/upgrade-9b-serving-2026-11-09/README.md), the data
are in [summary.csv](../../reports/upgrade-9b-serving-2026-11-09/summary.csv) and
[evidence/metrics/cells.csv](../../reports/upgrade-9b-serving-2026-11-09/evidence/metrics/cells.csv), and the
acceptance record is
[records/upgrade-service-acceptance-2026-11-10.json](../../records/upgrade-service-acceptance-2026-11-10.json).

[All experiments](../EXPERIMENTS.md)
