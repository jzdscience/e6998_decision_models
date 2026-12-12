# 9B serving follow-up: larger front model or 9B fallback on ANLI (accepted 2026-11-10)

This retrospective follow-up to Study 3 (V3) measured how three fixed deployments serve the same ANLI
workload on one NVIDIA L40S (48 GB): StartLux-4B (StartLux-Decision-v1.1-4B-Instant) alone, StartLux-9B
(StartLux-Decision-v1.1-9B-Instant) alone, and a cascade in which StartLux-4B defers to Qwen3.5-9B under the
`class_conditional` policy that Study 3 froze. The inputs were the 3,200 ANLI test items that Study 3 and the
StartLux-9B size control had already scored. They were offered as open-loop Poisson arrivals at 10, 20, 40
and 80 requests/s for 120 s per cell, with three repeats per rate, which gives 36 cells and 162,801 offered
requests; 131,935 of them returned successfully and the other 30,866 were rejected by the client's
concurrency limit. The formal cells ran on 2026-11-09 and passed independent audit on 2026-11-10.

The primary metric, correct goodput, counts the requests answered correctly within a 500 ms SLO per second
of the 120 s window. The median correct goodput of direct StartLux-9B was higher than that of the cascade at
every tested rate (7.467, 15.333, 30.750 and 0.292 per second against 6.950, 12.758, 0.367 and 0.150;
medians of three repeats). At 80 requests/s direct StartLux-4B returned the most, with a median of 38.258
per second (range 30.225–40.658) at 500 ms and 58.408 per second at 1,000 ms. With three repeats per cell
the report gives medians and ranges and runs no significance test.

## Design

| Item | Setting |
|---|---|
| Workload | 3,200 ANLI test items from Study 3 (`data/examples.jsonl`, holdout split, SHA-256 `a470ad01…`), served in shuffled complete cycles; 90 Study 3 development inputs used only for warm-up and preflight |
| Deployments | StartLux-4B direct (GPU memory share 0.40); StartLux-9B direct (0.50); StartLux-4B front (0.40) with a Qwen3.5-9B fallback (0.50), both engines resident on the same GPU (0.90 in total) |
| Model revisions | StartLux-4B `416088f7`, StartLux-9B `18a17f73` (native temperature 1.1014), Qwen3.5-9B `c2022362`; snapshots reused read-only from the Study 1 (V1) installation, the size control and Study 3 |
| Cascade policy | Study 3's frozen `policies.qwen9b.class_conditional`, threshold 0.272907934835248, `policy_freeze.json` SHA-256 `28efefe7…`. On the 3,200 saved Study 3 predictions it defers 766 items (23.94%) and reaches 74.41% accuracy. It was chosen after Study 3's test results were known, as the most accurate frozen Study 3 cascade offline, and was then frozen and never re-selected from serving results |
| Serving stack | vLLM 0.31.0, BF16, `max_model_len` 8,192, prefix caching and chunked prefill disabled, StartLux frontend `--max-inflight 16`, Qwen with thinking disabled and a constrained JSON label output of at most 64 tokens; every vLLM engine launched with `--max-num-seqs 64` (revision 4) |
| Arrivals | Poisson at 10, 20, 40 and 80 requests/s, 120 s per cell, 3 repeats, 36 cells. For each repeat and rate the three deployments share one arrival table and sample order and run back to back; the rate order within a repeat and the deployment order within a repeat and rate are seeded shuffles (seed 6998) |
| Client | 16 workers; at most 64 requests in flight or queued, with further offers recorded as client rejections; one HTTP attempt per model call; each offer receives min(30 s, remaining drain) when a worker starts it; drain of up to 60 s |
| Cascade execution | Both stages share one monotonic deadline, and the fallback receives only the remaining budget. A failed front call is forced to the fallback (the Study 3 rule), a fallback failure fails the request, and any response that arrives after the deadline turns the request into a `deadline` without a fallback call |
| Cell isolation | Services were started fresh and warmed up serially on the 90 development inputs for every cell. After each cell the controller stopped its own process groups and confirmed an idle GPU (`services/<cell>/finished.json`) before the next cell started |
| Metrics | Correct goodput at a 500 ms (primary) and a 1,000 ms (secondary) SLO, scored from the labels actually returned, timed from scheduled arrival to final answer including client queueing and divided by 120 s; also offers, successes, rejections, latency percentiles, live deferral rate, KV capacity and sampled GPU memory |
| Primary endpoint and comparisons | Correct goodput at 500 ms, as median, minimum and maximum over three repeats per deployment and rate. The comparisons fixed in the protocol were StartLux-9B against the cascade at each rate on paired schedules with StartLux-4B alongside, every tested rate at which all three repeats have at least 99% of offers timely and successful, and live accuracy against the historical predictions for the same successful IDs |
| Gold | Study 3 sealed `holdout_gold.json` (SHA-256 `ed3525b7…`), read only after all 36 cells were frozen |
| Hardware | One Slurm allocation (job 1224376) on a Slurm GPU node with one NVIDIA L40S (48 GB). The engine-visible memory is 44.39 GiB, so a share of 0.40 is a budget of 17.76 GiB and 0.50 is 22.20 GiB |
| Protocol and code | `anli-upgrade-service-v1`, revision 4, [configs/upgrade_study_protocol.json](../../configs/upgrade_study_protocol.json); `decision_study/upgrade_study/` at source commit `7c81947`; entry point `scripts/run_upgrade_study.sh` |
| Result archives | Formal bundle `records/bundles/upgrade-formal-20261109-9baeca3eb7f8.zip`, SHA-256 `9baeca3eb7f84a86fdc1f63bc16114c1a91c756bbefe323840152d7901f91be7` (731 members); revision 4 preflight bundle `records/bundles/upgrade-preflight-r4-20261109-8adafb29ff45.zip`, SHA-256 `8adafb29ff4501e55c4a5c3e9572d97a63a5e6d82e63cf862d86b54d14589ce3` (103 members) |

### Protocol revisions before the formal run

Revision 1 was the design draft of 2026-11-08. Two reviews and one failed node preflight produced
revisions 2 to 4 before any formal cell ran, and revisions 3 and 4 each passed a software review before they
ran on the node.

1. Revision 2 followed a design review on 2026-11-08, which kept the three deployments, four rates, three
   repeats and per-cell restarts and asked for five changes. The 0.50 memory figures, extrapolated from
   single-model logs at 0.80, became estimates to be confirmed by a concurrent development preflight of all
   three deployments. The new two-service controller received an explicit lifecycle contract (allocation and
   idle-GPU checks, separate runtime-control roots and ports, one outer cleanup stack for both services). The
   two cascade stages share one request deadline. The historical replay (766 deferrals for
   `class_conditional`, 743 for the confidence policy) became a regression check, and live differences are
   reported as measurements. The protocol states that the cascade policy was selected after Study 3's test
   results were seen.
2. Revision 3 followed an implementation review that reproduced four failure paths with local probes.
   Worker processes of a partly started fallback were missing from the cleanup set; a cached preflight PASS
   was accepted without re-checking the raw evidence it cites; a child process that exited after its
   watchdog deadline could be accepted; and a response arriving after its budget could still count as a
   success, while the serial preflight and warm-up ran inside the controller. The repairs register process
   groups during startup, re-verify every preflight file at each reuse of a PASS and at formal start, cell
   completion and freeze, re-check the clock after a child exits, record late responses as `deadline`, and
   run the serial stages in bounded child processes. A confirmed stop also became a condition for a
   complete cell. The repaired test suite passed (411 passed, 11 skipped, 64 subtests).
3. Revision 4 followed the first node preflight under revision 3 (diagnostic exported at 06:25 UTC on
   2026-11-09). StartLux-4B passed with 90/90 serial answers, 310/310 concurrent answers within 500 ms,
   7.6 GiB of KV cache (203,075 tokens) and a 269 s startup. StartLux-9B at the 0.50 share loaded 16.8 GiB of
   weights, 0.39 GiB of CUDA graphs and 2.45 GiB of KV cache (65,104 tokens), and vLLM 0.31 then refused to
   start because the default `max_num_seqs` of 256 exceeded the 151 Mamba state blocks that fit in the
   share. The cascade did not run. Revision 4 kept every memory share, appended `--max-num-seqs 64` to each
   vLLM engine command and moved the output to a new directory. The client keeps at most 16 requests in
   flight per engine, and its `max_inflight` limit is 64. The revision 3 evidence is archived unchanged as
   `upgrade-preflight-r3-20261109-c9392e10dfad.zip` (112 audit checks passed) and was never reused. The
   revision 4 software review passed (417 passed, 11 skipped, 64 subtests).
4. The revision 4 preflight finished at 07:49 UTC on 2026-11-09 with all three deployments passing. The 36
   formal cells ran from 15:29 to 18:07 UTC the same day in one allocation, each with a single attempt and
   no interruption, and the sealed gold was first read at 18:08 UTC.

## Results

### Correct goodput

![Correct goodput of the three deployments at the 500 ms and 1,000 ms SLOs by tested rate, on a log scale. Markers are medians and whiskers the minimum and maximum of three repeats; open markers mark rates where at least one repeat was below 99% on time](figures/correct_goodput.png)

Correct answers per second within 500 ms, median [minimum, maximum] of three repeats. With three repeats,
these three numbers are the three measured values.

| Deployment (GPU memory share) | 10 requests/s | 20 requests/s | 40 requests/s | 80 requests/s |
|---|---:|---:|---:|---:|
| StartLux-4B direct (0.40) | 7.258 [7.200, 7.292] | 14.850 [14.125, 15.050] | 29.958 [29.267, 30.150] | 38.258 [30.225, 40.658] |
| StartLux-9B direct (0.50) | 7.467 [7.417, 7.692] | 15.333 [14.567, 16.083] | 30.750 [30.133, 31.017] | 0.292 [0.233, 0.400] |
| StartLux-4B → Qwen3.5-9B cascade (0.40 + 0.50) | 6.950 [6.825, 7.042] | 12.758 [12.367, 13.208] | 0.367 [0.208, 0.483] | 0.150 [0.133, 0.175] |

Correct answers per second within 1,000 ms:

| Deployment (GPU memory share) | 10 requests/s | 20 requests/s | 40 requests/s | 80 requests/s |
|---|---:|---:|---:|---:|
| StartLux-4B direct (0.40) | 7.258 [7.200, 7.292] | 14.850 [14.125, 15.108] | 29.958 [29.267, 30.150] | 58.408 [57.658, 59.600] |
| StartLux-9B direct (0.50) | 7.467 [7.417, 7.692] | 15.333 [14.567, 16.083] | 31.025 [30.158, 31.158] | 0.842 [0.550, 0.925] |
| StartLux-4B → Qwen3.5-9B cascade (0.40 + 0.50) | 7.308 [7.175, 7.392] | 14.558 [14.125, 15.400] | 0.908 [0.658, 1.108] | 0.250 [0.200, 0.383] |

Requests enter the window by scheduled arrival time, and each request is judged against its own SLO, so a
timely answer can finish shortly after the arrival window ends. Rejected requests and late correct answers
count as offers and stay out of the numerator.

The median of direct StartLux-9B exceeded that of the frozen cascade at all four tested rates. The cascade
fell below one timely correct answer per second at 40 requests/s and direct StartLux-9B did so at
80 requests/s, where direct StartLux-4B was clearly highest (38.258 per second at 500 ms and 58.408 at
1,000 ms). At 10–40 requests/s the StartLux-9B median exceeded the StartLux-4B median by 0.2–0.8 correct
answers per second at 500 ms and by up to 1.1 at 1,000 ms. Both deployments had at least 96.8% of offers on
time in every repeat at these rates, so the gap mainly reflects accuracy (pooled live accuracy 76.64%
against 74.17%).

### The 99% timely rule

The protocol's capacity rule requires that, in each of the three repeats, at least 99% of offers return
successfully within the SLO. The table lists every tested rate that meets the rule and, for each of the four
rates, the timely fraction of the worst repeat (10 / 20 / 40 / 80 requests/s).

| Deployment | Passing rates at 500 ms | Worst repeat at 500 ms | Passing rates at 1,000 ms | Worst repeat at 1,000 ms |
|---|---|---|---|---|
| StartLux-4B | 10, 40 | 100% / 96.88% / 100% / 50.66% | 10, 40 | 100% / 97.23% / 100% / 96.61% |
| StartLux-9B | 10, 20 | 100% / 100% / 98.87% / 0.42% | 10, 20, 40 | 100% / 100% / 100% / 0.92% |
| Cascade | none | 93.50% / 78.92% / 0.63% / 0.20% | 10 | 100% / 98.08% / 2.07% / 0.32% |

At 40 requests/s and 500 ms the median correct goodput of StartLux-9B (30.750) was slightly above that of
StartLux-4B (29.958). The worst StartLux-9B repeat was 98.87% on time and missed the rule, while StartLux-4B
was at 100% in all three repeats.

### Throughput, rejections and latency

At 80 requests/s the deployments differed mainly in how many requests they could process. Ranges over the
three repeats:

| Deployment at 80 requests/s | Successful returns per second (including late) | Client rejections (share of offers) | p95 latency of admitted requests |
|---|---:|---:|---:|
| StartLux-4B | 77.79–80.26 | 1.13–3.30% | 738.6–809.5 ms |
| StartLux-9B | 47.54–48.33 | 39.94–41.43% | 1,350.9–1,370.0 ms |
| Cascade | 34.77–35.08 | 56.40–57.17% | 2,652.3–2,682.0 ms |

Of the 162,801 offers, 131,935 returned successfully and 30,866 were rejected by the client's concurrency
limit; no model error, timeout, deadline or other failure status occurred. Over the three repeats, rejections
numbered 657, 11,801 and 16,462 at 80 requests/s for StartLux-4B, StartLux-9B and the cascade, 1,945 for the
cascade at 40 requests/s, and one in the StartLux-4B cell `r0-startlux4b-rate20`. The cascade deferred
23.31–24.71% of routed requests per cell (the same policy defers 766 of the 3,200 historical predictions,
23.94%), and its live routing agreed with the historical routing for 99.05–99.48% of requests per cell.

### Quality of live answers

Live accuracy is computed over successful requests and weighted by offer. Rejections and queueing change
which requests succeed under load, so live accuracy is compared with the historical predictions for the same
successful requests (same inputs, same multiplicities), and the full-pool historical accuracy is listed
separately.

| Deployment | Successful responses | Pooled live accuracy | Historical accuracy of the same successful subset | Per-cell live accuracy | Full-pool historical accuracy (3,200) |
|---|---:|---:|---:|---:|---:|
| StartLux-4B | 53,609 | 74.1741% | 74.1237% | 73.16–75.28% | 74.1875% |
| StartLux-9B | 42,466 | 76.6448% | 76.6401% | 76.16–77.44% | 76.6875% |
| Cascade | 35,860 | 74.1188% | 74.3419% | 73.43–75.80% | 74.40625% |

Per cell, live minus matched historical accuracy ranged from −0.17 to +0.26 pp for StartLux-4B, from −0.09
to +0.26 pp for StartLux-9B and from −0.59 to 0 pp for the cascade. Of the 3,200 inputs, 33 (StartLux-4B),
19 (StartLux-9B) and 49 (cascade) received more than one distinct live label.

### Memory and KV cache

The formal KV capacities come from the log of each engine start.

| Deployment / role | Share | Formal engine starts | Formal KV | Formal startup | Preflight KV (2026-11-09) | Sampled GPU peak per cell |
|---|---|---:|---|---|---|---|
| StartLux-4B direct | 0.40 | 12 | 8.78 GiB, 234,549 tokens | 79.0–142.1 s | 8.05 GiB, 215,147 tokens | 17.75–19.52 GiB |
| StartLux-9B direct | 0.50 | 12 | 4.22 GiB, 112,532 tokens | 84.0–181.2 s | 2.93 GiB, 78,039 tokens | 22.00–22.65 GiB |
| Cascade front, StartLux-4B | 0.40 | 12 | 8.78 GiB, 234,549 tokens | 79.0–119.0 s | 8.78 GiB, 234,549 tokens | 39.72–40.38 GiB (both engines) |
| Cascade fallback, Qwen3.5-9B | 0.50 | 12 | 4.22 GiB, 112,532 tokens | 72.0–129.7 s | 2.93 GiB, 78,039 tokens | 39.72–40.38 GiB (both engines) |

The GPU peaks come from periodic whole-card samples, about 110 per cell and 3,985 in all, every one from the
same device UUID; the table gives the range of the 12 per-cell peaks. Startup times are in
[resources.csv](resources.csv) at full precision.

### Preflight and formal cells

The revision 4 preflight ran about eight hours before the formal cells (07:35–07:49 UTC) and passed for all
three deployments. StartLux-4B and StartLux-9B each answered 310/310 concurrent development requests within
500 ms (p95 99.5 ms and 99.0 ms). The cascade preflight forced every request to the fallback, and 310/310
succeeded, 69 of them within 500 ms, with p50 624.6 ms and p95 969.1 ms. These latencies include both stages
and client scheduling and queueing. The preflight showed that the two engines can run co-resident under
concurrent load, and the formal cells measure the policy that defers about 24% of requests.

### The StartLux-4B cell at 20 requests/s

The cell `r0-startlux4b-rate20` had 78 requests later than 500 ms and one client rejection; its timely
fraction was 96.875% at 500 ms and 97.231% at 1,000 ms. The scheduled arrivals of the 78 late requests fall
between 110.6489 and 114.2715 s, a span of 3.6226 s. Their median client queueing was 1,271.92 ms, their
median worker time 228.20 ms and their median recorded model-call time 225.32 ms. The largest dispatch lag
was 162.52 ms and the largest gap between worker time and model-call time was 2,896.75 ms, so most of the
waiting happened outside the recorded model calls. Trace writing and the worker's start and end timing share
one lock, and the existing records cannot tell whether I/O, lock contention, JIT compilation or operating
system scheduling caused the delay. As the protocol requires, the cell was kept as measured and was not
repeated; every summary and the figure include it. Per-request timings are in
[evidence/metrics/stall_late_rows.csv](evidence/metrics/stall_late_rows.csv).

## Interpretation and limits

1. In this fixed configuration and at the four tested loads, direct StartLux-9B had a higher median correct
   goodput than the frozen cascade at every rate, and at 80 requests/s direct StartLux-4B was clearly ahead
   of both deployments that contain a 9B model.
2. Correct goodput measures correct output per unit time, and the 99% rule asks whether nearly every offer
   in every repeat was on time. The two metrics answer different questions, as the comparison at
   40 requests/s and 500 ms shows.
3. The pass sets describe only the four tested rates. StartLux-4B failed the rule at 20 requests/s and
   passed at 40, so the highest passing rate cannot be read as a continuous stable capacity or used to infer
   behaviour between tested rates.
4. The three deployments differ in memory share (0.40, 0.50 and 0.90), model and compute. The study compares
   three fixed deployments, so the differences cannot be attributed to model size, architecture, training
   data or co-residency, and the capacity of each deployment was not tuned separately.
5. Quality is retrospective on the ANLI test that Study 3 had already scored, and the cascade policy was
   chosen from Study 3's results. The policy is the most accurate frozen Study 3 cascade offline. Its
   serving results do not represent an upper bound on cascade serving performance.
6. The three repeats describe serving variability without a significance test, and repeated requests add no
   independent quality samples.
7. The conclusions are limited to this L40S, this client and vLLM configuration (16 workers, in-flight limit
   64, `max_num_seqs` 64, prefix caching disabled) and the four tested rates. No dollar cost was computed;
   resources are reported as memory shares, sampled memory and startup time.
8. The closeness of live and matched historical accuracy shows that labels at serving time broadly agree
   with the labels saved offline. No equivalence test was performed. Batch composition, numerical
   nondeterminism or route scores near the threshold could each produce the inputs with more than one live
   label, and the study did not separate these causes.
9. The "148 s overlap" in the cascade preflight receipt is the sum of pairwise intersections of front and
   fallback HTTP stage intervals across different requests (147.9986 s when recomputed independently), which
   counts the same time more than once. The wall-clock union of the intervals in which both interfaces had a
   request in flight is 14.7769 s. Both figures come from HTTP intervals, and neither shows whether GPU
   kernels ran concurrently.
10. The 9B engines had 2.93 GiB of KV cache in the revision 4 preflight and 4.22 GiB in every formal start,
    so preflight memory figures do not describe the formal configuration. For StartLux-9B, CUDA graph memory
    went from 0.39 GiB in the revision 3 preflight to 0.25 GiB in the revision 4 preflight while the KV cache
    went from 2.45 to 2.93 GiB; the two changes were observed together, and the KV change is not attributed
    to the graph memory alone.
11. The forced-deferral latencies of the cascade preflight are end-to-end results of two stages plus client
    scheduling and queueing. They show that concurrent development load can run, and the formal cells
    remain the measurement of the roughly 24% deferral policy.
12. Peaks between two GPU samples may be higher than the sampled peaks, and the samples cover the whole card
    without a per-process split.
13. The health endpoint reports `prefix_cache=true`, which conflicts with the launch arguments and the
    effective configuration (disabled), as it did in Study 3.
14. Each cell's `finished.json` stop receipt is checked for presence and content, and its hash is absent
    from `freeze.json`, which binds the completion, plan, start, warm-up and raw evidence files.
15. The hashes and recorded access times establish an internally consistent artifact chain; the audit had
    no operating-system record of file access.

## Files

| File | Content |
|---|---|
| [summary.csv](summary.csv) | 24 rows (deployment × rate × SLO): correct goodput of each repeat with median, minimum and maximum, timely fractions, the 99% flag, offered, successful, rejected and timely-correct totals, median p95 latency and live deferral rates |
| [quality.csv](quality.csv) | Live and matched historical accuracy per deployment, per-cell accuracy range and inputs with more than one live label |
| [resources.csv](resources.csv) | Formal and preflight KV capacity, startup time and sampled GPU peak per deployment and role |
| [figures/correct_goodput.png](figures/correct_goodput.png), [figures/correct_goodput.svg](figures/correct_goodput.svg) | The correct-goodput figure shown above |
| [build_tables.py](build_tables.py) | Builds the three CSV files from the receipts in `evidence/` with the standard library, after re-deriving the medians, pass sets and totals from the 36 cells and checking them against the accepted summaries |
| [render_figures.py](render_figures.py) | Draws the figure from `summary.csv`; byte-identical output needs the Matplotlib version pinned in [analysis/requirements-figures.txt](../../analysis/requirements-figures.txt) |
| [evidence/integrity-audit.json](evidence/integrity-audit.json) | Integrity audit receipt (2,097 checks): bundle identities, source and prepared files, token reports, preflight summaries, the cell inventory, the 52 engine starts and the stated limits |
| [evidence/metrics/audit-receipt.json](evidence/metrics/audit-receipt.json) | Metrics audit receipt: totals, raw checks, historical source checks, pass sets and the live and historical comparison |
| [evidence/metrics/recomputed.json](evidence/metrics/recomputed.json) | Recomputed metrics of all 36 cells and the 12 deployment × rate summaries |
| [evidence/metrics/cells.csv](evidence/metrics/cells.csv) | One row per cell: offers, successes, rejections, correct answers, goodput at both SLOs, timely fractions, p95 latency and label agreement |
| [evidence/metrics/stall-analysis.json](evidence/metrics/stall-analysis.json), [evidence/metrics/stall_late_rows.csv](evidence/metrics/stall_late_rows.csv) | Timing analysis of `r0-startlux4b-rate20` and the timings of its 78 late requests |
| [audit/README.md](audit/README.md), [audit/audit_integrity.py](audit/audit_integrity.py), [audit/audit_metrics.py](audit/audit_metrics.py), [audit/CHANGES_FROM_ACCEPTED.diff](audit/CHANGES_FROM_ACCEPTED.diff) | How to rerun the two independent audits, the two standard-library audit scripts and their differences from the accepted versions |
| [SHA256.json](SHA256.json) | SHA-256 of every file in this folder as integrated on 2026-11-10, of the two source bundles and of the acceptance receipt |

The `evidence/` files are byte-identical copies of the receipts accepted on 2026-11-10. `SHA256.json` also
lists the original Chinese report (`RESULTS_ZH.md`) and the original Chinese `audit/README.md`; both are
preserved at tag `course-submission-2026-11-22`, and the `audit/README.md` hash refers to that original text.

## Provenance

1. [records/upgrade-service-acceptance-2026-11-10.json](../../records/upgrade-service-acceptance-2026-11-10.json)
   records the independent acceptance of the preflight and formal bundles (status PASS, 2,097 integrity
   checks, no metric discrepancies) and the SHA-256 of the accepted audit scripts and receipts.
2. [records/BUNDLE_INDEX.json](../../records/BUNDLE_INDEX.json) identifies the revision 3 diagnostic bundle
   (`upgrade-preflight-r3-20261109-062535`), the revision 4 preflight bundle
   (`upgrade-preflight-r4-20261109-074915`) and the formal bundle (`upgrade-formal-20261109-180806`).
3. [audit/README.md](audit/README.md) describes the two independent audits, and
   `bash scripts/reproduce_cpu.sh --strict --only audits-9b,report-9b` reruns them and rebuilds the report
   tables and figure ([docs/REPRODUCIBILITY.md](../../docs/REPRODUCIBILITY.md), section 3).
4. The original report is preserved at tag `course-submission-2026-11-22`:
   https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/reports/upgrade-9b-serving-2026-11-09/RESULTS_ZH.md.
   The protocol and the results review are preserved at the same tag:
   https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/docs/UPGRADE_STUDY_PROTOCOL_ZH.md
   and
   https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/docs/UPGRADE_RESULTS_REVIEW_2026-11-10_ZH.md.
