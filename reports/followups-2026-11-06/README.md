# CPU/GPU service study and StartLux-9B size control (accepted 2026-11-07)

Two follow-up experiments ran on a Slurm GPU node with one NVIDIA L40S (48 GB) at source commit
`8b5370d8aea7ed57dc42c92f4fe07bcf023a8e07`; their bundles returned on 2026-11-06 and were accepted on
2026-11-07 (America/Los_Angeles). `clinc-service-v1` measured four direct services on the 600-input
CLINC150 main test of Study 1 (V1): MiniLM-400 and MiniLM-1600 (all-MiniLM-L6-v2 features with
logistic-regression heads) on the CPU, and StartLux-4B (StartLux-Decision-v1.1-4B-Instant) and
Qwen3.5-4B on the GPU. All 60 cells and 469,804 offered requests completed as specified. At 100
requests/s MiniLM-1600 returned a median of 93.43 correct outputs per second within the 500 ms SLO,
against 0.46 for StartLux-4B and 0.09 for Qwen3.5-4B under the same load. At 5 requests/s every request
of every service finished within 500 ms. At 25 requests/s MiniLM-400, MiniLM-1600 and StartLux-4B again
finished every request on time, Qwen3.5-4B finished 22,332 of 22,591 on time (98.85%), and the median
timely correct outputs ranged from 22.01 to 23.52 per second.

`size-control-anli-v1` ran StartLux-9B on the 3,200 ANLI test items of Study 3 (V3). It reached 76.69%
accuracy, 2.50 percentage points (pp) above StartLux-4B (95% interval [1.34, 3.81]) and 10.47 pp above
Qwen3.5-9B ([8.78, 12.29]). Both bundles were archived by SHA-256 and passed independent audits on
2026-11-06. On 2026-11-07 the audit scripts were rerun from the repository and reproduced the original
receipts apart from one archive-path field, and a separate standard-library recount from the raw traces
and prediction shards agreed. This README applies the errata of 2026-11-08, which are listed at the
end.

## Design

### Service study (`clinc-service-v1`)

| Item | Setting |
|---|---|
| Conditions | Four direct services, with no router and no cascade. MiniLM-400 and MiniLM-1600 are the frozen MiniLM encoder and saved logistic-regression heads of 2026-11-04 ([cheap-baselines-2026-11-04](../cheap-baselines-2026-11-04/README.md)) running on the CPU with one numeric thread and batch size 1; every request was tokenized and encoded, with no prediction lookup or embedding cache. StartLux-4B and Qwen3.5-4B use the fixed Study 1 revisions in BF16 with the Study 1 interface and prompts and thinking disabled; one service at a time occupied the L40S with a vLLM GPU memory share of 0.4, and the StartLux front end allowed 16 requests in flight. |
| Workload | The 600 CLINC main-test inputs of Study 1 (450 banking, 150 out-of-scope, OOS) with their original IDs and texts, sent in shuffled complete cycles |
| Arrivals | Poisson at 5, 25 and 100 requests/s. For each repeat and rate the four conditions share one arrival schedule and one sample order (15 schedules); seed 6998. |
| Cells | 4 conditions × 3 rates × 5 repeats = 60 cells of 180 s each: 3 hours of offered window and 469,804 offered requests. Repeated requests add no independent quality samples. |
| Order | Within each repeat the conditions, and within each condition the rates, were shuffled in advance with a fixed seed |
| Client | 16 workers, at most 64 requests active or queued, one HTTP attempt per offer, 30 s timeout. Offers rejected because the client was full count in the denominator. |
| SLO | At most 500 ms from the scheduled arrival to the observed completion, including generator lag, client queueing and HTTP |
| Drain and watchdog | Up to 60 s after the arrival window; the parent process stops the cell and its services if the cell has not exited 5 s after that |
| Cell isolation | A fresh service for every cell, warmed up serially on the 64 CLINC development inputs (60 of which belong to the 1,600-label training pool and serve only as warm-up), and stopped before the next cell. Startup, warm-up, drain and export lie outside the offered window and are recorded separately. |
| Metrics | Timely correct outputs per second (correct responses completed within 500 ms, divided by 180 s), completions per second, rejections, latency p50, p95 and p99 per cell. Each condition and rate is summarized by the median, minimum and maximum over the five repeats; latency summaries are medians of per-cell quantiles. Quality was scored on the actual HTTP responses after all 60 cells were frozen. |
| Resources | CPU model (AMD EPYC 7643 in both allocations), CPU affinity, owned-process CPU time and RSS, and GPU memory, utilization and power samples. A missing sample is recorded as unavailable. |
| Protocol and code | [configs/service_study_protocol.json](../../configs/service_study_protocol.json); `decision_study/service_study/` |

### Size control (`size-control-anli-v1`)

| Item | Setting |
|---|---|
| New model | StartLux-9B, `startlux-models/StartLux-Decision-v1.1-9B-Instant` at revision `18a17f734966b213b2f00fa9c915e8b9af2a9b20`; BF16, native choice temperature 1.1014 (StartLux-4B uses 1.1103), vLLM 0.31.0, GPU memory share 0.8, `max_model_len` 8192, bidirectional, `think_mode` never, `none_check` and `allow_none` false, prefix caching disabled, no truncation |
| Reference models | StartLux-4B, Qwen3.5-4B and Qwen3.5-9B predictions taken from the Study 3 archive (`records/bundles/v3-return-20261103-232529-a8d0dc672d83.zip`), checked against their recorded hashes and paired by item |
| Data | The Study 3 ANLI official test, 3,200 items (R1 1,000, R2 1,000, R3 1,200), with the Study 3 prompts and label order. The 90 development inputs served only for two serial smoke passes (180 calls) that check repeatability. All 3,290 inputs were length-checked with the official renderer and tokenizer. |
| Collection | Serial (concurrency 1), at most 2 attempts per item, 120 s timeout; an error counts as a wrong answer |
| Comparisons | Primary descriptive comparison StartLux-9B − Qwen3.5-9B, secondary StartLux-9B − StartLux-4B; every round reported |
| Interval | 2,000-replicate paired percentile bootstrap over normalized premises (2,854 clusters; a premise that appears in several rounds is resampled jointly), seed 6998; the estimand is the pooled question-weighted accuracy difference |
| Frozen in advance | The run configuration was frozen before the formal predictions. Nothing was fitted, and no threshold or routing was involved. The gold labels were read only after all predictions were complete. |
| Protocol and code | [configs/size_control_protocol.json](../../configs/size_control_protocol.json); `decision_study/size_control/` |

### Archives

| Item | Service study | Size control |
|---|---|---|
| Archive under the evidence root | `records/bundles/service-complete-20261106-d212c130c707.zip` | `records/bundles/size-control-complete-20261106-f427f7762bac.zip` |
| SHA-256 | `d212c130c707a30fc9b99be759e0ec4386000b21fca0792dbe2867b619e0998b` | `f427f7762bac745d9316cb02195c09f98ab551794de1da047509be7f9fe7d1ed` |
| Bytes / members | 156,888,964 / 776 | 4,984,446 / 166 |
| Extracted directory | `results/returned-service-complete-2026-11-06` | `results/returned-size-control-complete-2026-11-06` |
| Slurm allocation | 66103994 (47 cells) and 66376166 (13 cells) | 66376166 |
| First gold read | 2026-11-06 17:01:35 UTC, after all 60 cells had ended at 17:00:42 | 2026-11-06 17:11:36 UTC, after the last prediction at 17:11:24 |

## Results

### Service study

The table gives medians over the five repeats, with the minimum and maximum in brackets as the spread
between repeats. The p95 column is the median of the per-cell p95 values. Completions per second count
successful responses divided by 180 s, on time or not. Accuracy is the median per-cell accuracy among
successful outputs. The values come from [evidence/service/aggregates.csv](evidence/service/aggregates.csv).

| Condition | Rate (requests/s) | Timely correct per s | Completed per s | p95 (ms) | Rejected / offered | Accuracy of successful outputs |
|---|---:|---:|---:|---:|---:|---:|
| MiniLM-400 (CPU) | 5 | 4.52 [4.47, 4.68] | 4.98 | 7.3 | 0 / 4,518 | 90.54% |
| MiniLM-400 (CPU) | 25 | 22.80 [22.28, 23.12] | 25.16 | 8.6 | 0 / 22,591 | 90.63% |
| MiniLM-400 (CPU) | 100 | 90.92 [90.26, 92.04] | 100.29 | 14.7 | 0 / 90,342 | 90.66% |
| MiniLM-1600 (CPU) | 5 | 4.64 [4.59, 4.79] | 4.98 | 7.3 | 0 / 4,518 | 92.99% |
| MiniLM-1600 (CPU) | 25 | 23.44 [22.92, 23.76] | 25.16 | 8.4 | 0 / 22,591 | 93.18% |
| MiniLM-1600 (CPU) | 100 | 93.43 [92.75, 94.56] | 100.29 | 15.2 | 0 / 90,342 | 93.16% |
| StartLux-4B (GPU) | 5 | 4.67 [4.59, 4.82] | 4.98 | 73.9 | 0 / 4,518 | 93.53% |
| StartLux-4B (GPU) | 25 | 23.52 [22.99, 23.81] | 25.16 | 112.1 | 0 / 22,591 | 93.49% |
| StartLux-4B (GPU) | 100 | 0.46 [0.32, 0.63] | 64.71 | 1,041.1 | 31,551 / 90,342 | 93.32% |
| Qwen3.5-4B (GPU) | 5 | 4.41 [4.33, 4.55] | 4.98 | 191.8 | 0 / 4,518 | 88.35% |
| Qwen3.5-4B (GPU) | 25 | 22.01 [21.12, 22.53] | 25.16 | 344.2 | 12 / 22,591 | 88.35% |
| Qwen3.5-4B (GPU) | 100 | 0.09 [0.07, 0.14] | 47.48 | 1,419.3 | 47,670 / 90,342 | 88.11% |

Across all five repeats every admitted request returned successfully, with zero failures.

At 100 requests/s StartLux-4B still completed 64.71 requests per second (64.17–67.38 across repeats)
and Qwen3.5-4B 47.48 (47.19–47.58), but both GPU services were saturated and queueing pushed almost
every completion past 500 ms. Of its 90,342 offers StartLux-4B completed 438 on time and 58,353 late,
and the client rejected 31,551 (34.9%); for Qwen3.5-4B the counts were 102, 42,570 and 47,670 (52.8%).
Both MiniLM conditions completed all 90,342 offers on time, with a p95 of about 15 ms.

The roughly 200-fold goodput ratio between MiniLM-1600 and StartLux-4B at 100 requests/s therefore
describes an overload point. Completion rates are the better basis for comparing capacity, and under
this client and vLLM configuration they were about 65 per second for StartLux-4B and about 47 for
Qwen3.5-4B. The MiniLM services ran one inference thread; at 100 requests/s each consumed about 92
CPU-seconds per 180 s window, about 0.51 core-equivalents on average, while the process CPU affinity
allowed 16 logical CPUs. At that highest tested rate they had no client rejections or late returns,
so their saturation point lies outside the tested range. The Study 1 closed-loop benchmark at
concurrency 8 measured about 59 requests per second for StartLux on CLINC, the same order of magnitude
with a different client and service configuration.

At 5 requests/s every request of all four services finished within 500 ms. At 25 requests/s
MiniLM-400, MiniLM-1600 and StartLux-4B also finished every request on time, and Qwen3.5-4B finished
22,332 of its 22,591 offers on time (98.85%). Its repeat `r0-qwen4b-rate25` had 4,559 offers, 12
client rejections, 245 late returns and a p95 of 674.5 ms, `r2-qwen4b-rate25` had 2 late returns, and
the other three repeats were entirely on time. The five per-repeat p95 values were 674.5, 343.8, 348.7,
344.2 and 342.9 ms, so the correct median of 344.2 ms in the table hides the r0 repeat. At these two
rates the timely correct output mainly follows accuracy, with medians at 25 requests/s of 23.52 for
StartLux-4B, 23.44 for MiniLM-1600, 22.80 for MiniLM-400 and 22.01 for Qwen3.5-4B. The p95 latencies
differ far more, about 8.5 ms for MiniLM, 112 ms for StartLux-4B and 344 ms for Qwen3.5-4B.

Resources were sampled 134 to 170 times per cell (median 164,
[evidence/service/resource-summary.csv](evidence/service/resource-summary.csv)). At 100 requests/s the
MiniLM services had a median peak RSS of about 170 MiB (MiniLM-400) and 198 MiB (MiniLM-1600). Over the
30 MiniLM cells the service startup took a median of 0.76 s, with a range of 0.50–5.54 s (the longest
was a MiniLM-1600 start). At 100 requests/s StartLux-4B showed a median sampled GPU utilization of 96%,
a recorded GPU memory peak of 19,315 MiB (about 18.9 GiB, or 20.3 GB) and a startup of about 118 s;
Qwen3.5-4B showed 94%, 19,179 MiB (about 18.7 GiB, or 20.1 GB) and 116 s. The CPU conditions ran on the
same GPU-allocated node, where the GPU stayed idle and was not released.

During repeated serving two StartLux-4B inputs and eight Qwen3.5-4B inputs received more than one
label, and 52 of StartLux-4B's 85,900 successful responses and 323 of Qwen3.5-4B's 69,769 differed
from the labels recorded in Study 1. The experiment did not control
batching or other factors separately, so batch composition and numerical non-determinism are both
possible causes, and the records do not identify the mechanism. Each MiniLM condition's 117,451
responses matched the predictions saved on 2026-11-04 exactly.

![Timely correct outputs per second at each offered rate, and the outcome of every offer at 100 requests/s](figures/service_correct_goodput.png)

### Size control

StartLux-9B predicted the 3,200 frozen Study 3 ANLI test items directly, with the same task
instructions and inputs as Study 3. The StartLux-4B, Qwen3.5-4B and Qwen3.5-9B predictions come from
the Study 3 archive, verified by hash and paired by item. Before the formal collection two smoke passes
over the 90 development inputs gave identical argmax labels, and the 3,290 inputs were 177–356 tokens
long with no truncation.

| Model | Correct / 3,200 | Accuracy | R1 (n = 1,000) | R2 (n = 1,000) | R3 (n = 1,200) |
|---|---:|---:|---:|---:|---:|
| StartLux-9B | 2,454 | 76.69% | 84.90% | 75.20% | 71.08% |
| StartLux-4B (Study 3) | 2,374 | 74.19% | 82.60% | 72.70% | 68.42% |
| Qwen3.5-9B (Study 3) | 2,119 | 66.22% | 73.10% | 65.10% | 61.42% |
| Qwen3.5-4B (Study 3) | 1,773 | 55.41% | 64.80% | 53.90% | 48.83% |

| Comparison | Both correct | Both wrong | Only StartLux-9B correct | Only reference correct | Difference | 95% interval |
|---|---:|---:|---:|---:|---:|---:|
| StartLux-9B − StartLux-4B | 2,209 | 581 | 245 | 165 | +2.50 pp | [1.34, 3.81] |
| StartLux-9B − Qwen3.5-9B | 1,862 | 489 | 592 | 257 | +10.47 pp | [8.78, 12.29] |

The intervals come from 2,000 paired percentile bootstrap replicates over 2,854 normalized premises
with seed 6998, for the pooled question-weighted accuracy difference. The recount of 2026-11-07, which
uses Python's standard random-number generator, gave [1.28, 3.75] and [8.65, 12.20]; the difference
comes from resampling randomness.

StartLux-9B was above StartLux-4B in all three rounds, by a net 23, 25 and 32 items in R1, R2 and R3.
By gold label, accuracy rose from 70.47% to 76.07% for entailment and from 76.40% to 79.21% for
neutral, and fell slightly from 75.71% to 74.76% for contradiction. These round and label subgroups
are descriptive, with no adjustment for multiple comparisons
([evidence/size/metrics-audit.json](evidence/size/metrics-audit.json)).

Among the frozen Study 3 policies with Qwen3.5-9B as the fallback, the best reached 74.41% on the same
3,200 items (`class_conditional`); StartLux-9B used directly reached 76.69%. The two differ in
test-time compute, and the serving cost of StartLux-9B was not measured, so this comparison is
descriptive only.

The collection ran serially in Slurm job 66376166. The 3,200 formal predictions took 141.8 s with zero
errors and zero retries. The launch command and the engine log show prefix caching disabled, while the
`prefix_cache` field of the health endpoint reads true, as in Study 3; the launch configuration is
taken as authoritative and the original health response is kept unchanged. An `EngineDeadError` in
the shutdown log appeared after the service was deliberately stopped, when all 3,200 predictions had
already completed.

![Direct accuracy of StartLux-9B and the three reference models, and the two paired differences with 95% intervals](figures/size_control_accuracy.png)

## Interpretation and limits

1. The 600 CLINC inputs had been evaluated in Study 1 and in the CPU baselines of 2026-11-04, and the
   3,200 ANLI items in Study 3, so both experiments are retrospective comparisons. No model, threshold
   or routing was selected from these results.
2. The service study covers four direct services only. It contains no cascade, and it did not measure
   StartLux-9B serving or co-residency of StartLux-9B with a 4B model on one GPU.
3. The rates 5, 25 and 100 requests/s are three points fixed in advance, and the saturation point of
   each service was not located. The capacity figures depend on the client and vLLM settings listed
   above (16 workers, 64 requests in flight, memory share 0.4, StartLux front-end limit 16).
4. The CPU conditions ran on a node with an allocated GPU. One inference thread does not reserve a
   CPU core, and the process affinity allowed 16 logical CPUs, so the CPU figures are observed usage;
   they do not show that a container limited to half a core would reach the same tail latency. No
   dollar cost was derived.
5. The first allocation ran 47 cells and the second 13, and the two nodes had different L40S devices
   and CPU affinity sets. Within each repeat and rate the four conditions ran in the same allocation,
   except at 5 requests/s in repeat r3, where MiniLM-400 ran on the second node. Split by allocation,
   the direction at 100 requests/s is the same, and StartLux-4B's timely correct output was 0.41 per
   second on the first node (mean of 4 repeats) and 0.63 per second on the second.
6. The service accuracies serve only to compute goodput, because repeated requests add no independent
   samples. Quality comparisons rest on the Study 1 report and the CPU baseline reports of 2026-11-04.
7. The mechanism behind the GPU label changes is unknown, because batching and other factors were not
   controlled separately.
8. On 2026-11-06 an 80 MB intermediate service bundle was found on the analysis machine. It held 31
   completed cells and a port-check error, and its SHA-256 was
   `165134a176c5df7228d1dc51453220b8073ed1c1f3403161490cc4e6321246e4`. It was not archived by SHA and
   was later overwritten through iCloud by the final bundle of the same name, so only the metadata in
   [records/service-local-transfer-2026-11-06.json](../../records/service-local-transfer-2026-11-06.json)
   remain. The final bundle contains all 60 cells.
9. The size-control intervals are conditional on these fixed checkpoints and prompts and on the
   empirical premise clusters. They support no equivalence claim, architecture-causal effect, routing
   gain or forecast of future performance.
10. The StartLux-9B serving cost was not measured here. Comparing the cost of a larger front model with
    that of a generative fallback required a separate serving protocol on the node, which later ran as
    the 9B serving follow-up ([upgrade-9b-serving-2026-11-09](../upgrade-9b-serving-2026-11-09/README.md)).

## Errata of 2026-11-08

An independent review dated 2026-11-08 (findings R1 and R2) found four statements in the original
report that the cell-level data do not support as written. Each correction was rechecked against
[evidence/service/cells.csv](evidence/service/cells.csv) and
[evidence/service/resource-summary.csv](evidence/service/resource-summary.csv). The data, audit results
and figures did not change, and the original report and [SHA256.json](SHA256.json) keep their bytes
from the acceptance of 2026-11-07. The sections above already use the corrected statements.

1. The original said that all four services met the SLO at 5 and 25 requests/s (E1, SLO at low load).
   At 25 requests/s Qwen3.5-4B finished 22,332 of 22,591 offers on time (98.85%); `r0-qwen4b-rate25`
   had 12 rejections, 245 late returns and a p95 of 674.5 ms, and `r2-qwen4b-rate25` had 2 late returns.
2. The original said MiniLM used about 0.5 CPU core at 100 requests/s (E2, CPU usage). The service ran
   one inference thread and consumed about 92 CPU-seconds per 180 s window, about 0.51 core-equivalents
   on average, with an affinity of 16 logical CPUs; the figure is observed usage and carries no
   prediction for a 0.5-core quota.
3. The original gave MiniLM startup as under 1 s and the GPU memory peaks as 19.3 GB and 19.2 GB (E3,
   startup time and memory units). MiniLM startup had a median of 0.76 s and a range of 0.50–5.54 s, and
   the recorded peaks are 19,315 MiB for StartLux-4B and 19,179 MiB for Qwen3.5-4B, about 18.9 GiB
   (20.3 GB) and 18.7 GiB (20.1 GB).
4. The original attributed the label changes to GPU batching (E4, cause of the label changes). The
   experiment did not control batching or other factors, batch composition and numerical
   non-determinism are both possible causes, and the records cannot confirm the mechanism.
5. `audit/recheck_from_raw.py` writes `"status": "FAIL"` when its recount disagrees but still exits with
   status 0. The script keeps its 2026-11-07 bytes, and since 2026-11-08 `scripts/reproduce_cpu.sh`
   treats any status other than `PASS` as a failure.
6. The project status page had said that the reproduction script compares 13 receipts. It compares 12,
   ten byte for byte and two after removing a declared run-environment field (`archive` or
   `numpy_version`).

## Files

| File | Content |
|---|---|
| [service-evaluation.json](service-evaluation.json) | Copy of the service bundle's `evaluation.json`, byte-identical: all 60 cells, the condition and rate summaries, allocation pairing and interpretation notes |
| [size-evaluation.json](size-evaluation.json) | Copy of the size-control bundle's `evaluation.json`, byte-identical: direct accuracies, per-round results and the two paired comparisons with bootstrap details |
| [render_figures.py](render_figures.py) | Draws the two figures from the two evaluation copies only and writes PNG and SVG files into `figures/` |
| [figures/service_correct_goodput.png](figures/service_correct_goodput.png), [.svg](figures/service_correct_goodput.svg) | Timely correct outputs per second by rate, and the outcome of every offer at 100 requests/s |
| [figures/size_control_accuracy.png](figures/size_control_accuracy.png), [.svg](figures/size_control_accuracy.svg) | Direct ANLI accuracy of the four models and the two paired differences with 95% intervals |
| [SHA256.json](SHA256.json) | SHA-256 of the 28 files in this folder as of 2026-11-07 and of the two source bundles |
| [audit/](audit/README.md) | `README.md` (how to rerun the audits), the four audit scripts of 2026-11-06 (`audit_service.py`, `audit_supplement.py`, `audit_service_runtime.py`, `audit_size_control.py`) and the standard-library recount `recheck_from_raw.py` of 2026-11-07 |
| [evidence/raw-recheck-2026-11-07.json](evidence/raw-recheck-2026-11-07.json) | Output of `recheck_from_raw.py`: per condition and rate counts, service totals, StartLux-9B direct counts, paired counts and standard-library bootstrap intervals |
| [evidence/service/aggregates.csv](evidence/service/aggregates.csv) | One row per condition and rate: totals, and mean, median, minimum and maximum of goodput, latency, queueing, dispatch lag, active workers and startup |
| [evidence/service/cells.csv](evidence/service/cells.csv) | One row per cell: allocation, timestamps, offered, admitted, successful, rejected, timely and correct counts, latency quantiles and startup time |
| [evidence/service/resource-summary.csv](evidence/service/resource-summary.csv) | One row per cell: resource samples, observed service CPU seconds and core-equivalents, peak RSS, GPU utilization and memory, startup time |
| [evidence/service/metrics-audit.json](evidence/service/metrics-audit.json) | Receipt of the main service audit: 34 source files, 15 reproduced schedules, 390,571 re-parsed responses, recomputed metrics, allocation pairing |
| [evidence/service/supplemental-audit.json](evidence/service/supplemental-audit.json) | Source inventory, exact warm-up, client in-flight bound and GPU request-ID checks per cell |
| [evidence/service/service-runtime-audit.json](evidence/service/service-runtime-audit.json) | Source, runtime, lifecycle and resource audit of all 60 cells, with warnings and limits |
| [evidence/service/prediction-consistency.json](evidence/service/prediction-consistency.json) | Per-condition label consistency across repeated responses and agreement with the accepted earlier predictions |
| [evidence/service/allocation-sensitivity.json](evidence/service/allocation-sensitivity.json) | Condition and rate summaries split by Slurm allocation |
| [evidence/service/cli-validation.json](evidence/service/cli-validation.json) | Check that rerunning the service audits reproduces their nine outputs byte for byte and refuses to overwrite existing outputs |
| [evidence/size/identity-audit.json](evidence/size/identity-audit.json) | Size-control identity audit: archive members, source files, reference prediction hashes, smoke, token and time-chain evidence |
| [evidence/size/metrics-audit.json](evidence/size/metrics-audit.json) | Independent re-scoring: direct, per-round and per-label accuracies, confusion matrices, paired comparisons and bootstrap intervals |
| [evidence/size/runtime-audit.json](evidence/size/runtime-audit.json) | Runtime configuration, idle-GPU preflight, prefix-cache conflict and shutdown diagnostics; status `PASS_WITH_DISCLOSED_METADATA_CONFLICT` |
| [evidence/size/audit-receipt.json](evidence/size/audit-receipt.json) | Hashes of the size-control audit script and of its three outputs |

The original Chinese report (`RESULTS_ZH.md`) and errata (`ERRATA_2026-11-08_ZH.md`) are preserved at
tag `course-submission-2026-11-22`
(<https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/reports/followups-2026-11-06/RESULTS_ZH.md>
and <https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/reports/followups-2026-11-06/ERRATA_2026-11-08_ZH.md>).
[SHA256.json](SHA256.json) lists the original report and the original Chinese audit README, which the
English [audit/README.md](audit/README.md) replaced; both originals are preserved at that tag.

## Provenance

The acceptance record [records/followups-acceptance-2026-11-06.json](../../records/followups-acceptance-2026-11-06.json)
lists both archives, the audit receipts, the per-condition summary and the size-control counts. The
software preparation is recorded in
[records/followups-preparation-2026-11-05.json](../../records/followups-preparation-2026-11-05.json). A
first start at commit `81e390c` stopped in a dependency check before any service ran
([records/service-startup-diagnosis-2026-11-05.json](../../records/service-startup-diagnosis-2026-11-05.json)),
and the compatibility repair that produced commit `8b5370d` and the `-r2` output directories is
recorded in [records/followups-runtime-repair-2026-11-05.json](../../records/followups-runtime-repair-2026-11-05.json).
A stop during the measurement at the CPU port check is recorded in
[records/service-port-interruption-2026-11-05.json](../../records/service-port-interruption-2026-11-05.json).
The archives are indexed in [records/BUNDLE_INDEX.json](../../records/BUNDLE_INDEX.json) and in section
6 of [docs/REPRODUCIBILITY.md](../../docs/REPRODUCIBILITY.md). Acceptance had four layers, and
[audit/README.md](audit/README.md) explains how to rerun them.

1. Archiving read every member in full with its CRC checked, compared each extracted file with its
   SHA-256, and confirmed that the original files did not change during archiving.
2. For the service study the identity and metric audits of 2026-11-06 verified 34 source files, the
   inputs, the 15 arrival schedules and the freeze chain, and recomputed every saved metric from the
   390,571 raw successful responses. For the size control they verified 32 source files
   and the hashes of the Study 3 reference predictions, scored the raw responses independently and
   redid the premise-paired bootstrap. All passed; the StartLux-9B runtime audit is recorded as
   `PASS_WITH_DISCLOSED_METADATA_CONFLICT` because of the prefix-cache health field.
3. The four audit scripts, copied into `audit/`, were rerun from the repository on 2026-11-07. Of
   their 14 outputs, 13 were byte-identical to the original receipts, and the service
   `metrics-audit.json` differed only in its `archive` path field, because the rerun pointed to the
   SHA-named archive.
4. Also on 2026-11-07, `audit/recheck_from_raw.py` recounted from the raw evidence using only the
   standard library and no project code. The offered, admitted, correct and timely correct counts of
   all 60 cells matched the bundled evaluation, and so did the StartLux-9B correct count and its four
   paired counts.

The last port-check error kept in the service bundle (2026-11-06 08:32 UTC) predates the final
completion. Each of the 60 cells has exactly one complete attempt, and no interrupted attempt entered
the results.
