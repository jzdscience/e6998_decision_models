# Study 1 (V1): closed-loop serving benchmark on one L40S (accepted 2026-11-02)

Study 1 measured live serving latency and throughput for five deployments on a Slurm GPU node
with one NVIDIA L40S (48 GB): Kev-4B, StartLux-4B (StartLux-Decision-v1.1-4B-Instant) and Qwen3.5-4B
served directly, and the cascades Kev-4B → Qwen3.5-4B and StartLux-4B → Qwen3.5-4B, which called
Qwen3.5-4B only when the front model's refitted confidence fell below the gate frozen in the
[prediction study](../formal-2026-11-02/README.md). Each task, CLINC150 (15 banking intents plus
out-of-scope, OOS) and SQuAD 2.0 answerability, used the same 200 unique main-test inputs in every
cell. Clients ran a closed loop at concurrency 1 and 8, with three timed rounds of at least 30
seconds per configuration. The 60 timed cells executed 60,200 inputs; 3,520 of them went on to the
fallback, so the cells made 63,720 HTTP calls. Every call succeeded on the first attempt, with no
retry, terminal error or reused request ID.

On this warm, single-GPU, fixed classification workload, direct StartLux-4B served 3.42–3.63 times
the throughput of direct Qwen3.5-4B at concurrency 1 and 1.81–1.88 times at concurrency 8 (59.10
against 32.71 inputs/s on CLINC and 57.88 against 30.76 inputs/s on SQuAD). At concurrency 8 the mean
round P95 latency was 137.57 ms for StartLux-4B and 278.92 ms for Qwen3.5-4B on CLINC, and 150.60 ms
and 301.25 ms on SQuAD. Kev-4B → Qwen3.5-4B saved some time over direct Qwen3.5-4B at concurrency 1
on CLINC, and at concurrency 8 it had lower throughput and a higher P95 than direct Qwen3.5-4B on
both tasks. Adding Qwen3.5-4B behind StartLux-4B lowered SQuAD throughput at concurrency 8 from 57.88
to 44.21 inputs/s (−23.6%). All values are arithmetic means of three rounds; bracketed ranges give
the lowest and highest round, and no confidence interval was computed.

## Design

| Item | Setting |
|---|---|
| Workload | 200 unique main-test inputs per task, chosen by `select_benchmark` before any model prediction was read: CLINC 10 per banking intent plus 50 OOS, SQuAD 100 per class. One fixed order (hash role `benchmark-order`) is used for every deployment, concurrency level and round |
| Deployments | `kev_direct`, `startlux_direct`, `qwen_direct`, `kev_to_qwen`, `startlux_to_qwen` |
| Cascade rule | Live front-model call; the refitted temperature from the prediction study is applied, and the input is accepted at or above the frozen refitted gate; otherwise a live Qwen3.5-4B call follows |
| Load | Closed loop. A client thread pool with 1 or 8 workers submits the whole 200-input cycle and repeats it until the round has run for at least 30 s (2–9 cycles and 30.14–56.12 s per round); a cell is rejected if terminal failures exceed 1% |
| Concurrency selection | Before timing, a load check on development inputs tried 8, then 4, then 1 over all 10 task × deployment combinations (64 development inputs each) and required at least 10% free GPU memory; 8 passed and became the common concurrency |
| Rounds | 3 consecutive rounds per task × deployment × concurrency, 60 cells; fixed deployment order |
| Warm-up | All development inputs of the task, before timing; model startup and warm-up are outside the timed interval |
| Latency | Measured from the moment a worker thread starts `cascade_call` until the final result returns, including the front call and any fallback call; excludes the time a submitted input waits for a free worker in the controller's thread pool |
| Throughput | Inputs completed in a round divided by the round's total recorded wall-clock time, including the scheduling of whole cycles. All inputs succeeded, so successful and total throughput are equal |
| GPU time | `allocated_gpu_seconds_per_1000` = wall-clock seconds of the one allocated GPU per 1,000 inputs in the timed interval (1000 × elapsed / inputs) |
| GPU memory | Whole-device memory sampled with `nvidia-smi` about every 0.5 s, 45–81 samples per cell; the bundle keeps per-round summaries |
| Aggregation | P50 and P95 computed within each round's trace; tables report the arithmetic mean over the 3 rounds, with [min, max] where shown |
| Hardware and runtime | One NVIDIA L40S (48 GB; 46,068 MiB reported) and 100 GB host RAM; BF16; StartLux-4B and Qwen3.5-4B in vLLM 0.31.0 with a 0.40 GPU memory share each; Kev-4B on its official PyTorch server; cascades keep both models resident on the GPU ([runtime_defaults.json](../../configs/runtime_defaults.json), [runtime.md](../../docs/runtime.md)) |
| Code | [benchmark.py](../../decision_study/benchmark.py) (`run_benchmarks`, `measure`, `cascade_call`, `GPUMonitor`) and [data.py](../../decision_study/data.py) (`select_benchmark`), frozen V1 source |
| Result archive | `records/bundles/benchmark-complete-20261102-210735-72138989815c.zip` under `<evidence-root>` (outside Git), SHA-256 `72138989815c042223cf990517bb32306aec692fe3278055e40d88571fd1f4e8`, 921 manifest files |

## Results

All numbers below are copied from [summary.csv](summary.csv), rounded as in the original report.

### Concurrency 1 (serial)

| Task | Deployment | P50 mean (ms) | P95 mean [min, max] (ms) | Throughput mean [min, max] (inputs/s) |
|---|---|---:|---:|---:|
| CLINC | Kev-4B | 34.00 | 34.78 [34.67, 34.95] | 29.19 [28.93, 29.34] |
| CLINC | StartLux-4B | 38.31 | 38.90 [38.79, 39.06] | 26.02 [26.01, 26.03] |
| CLINC | Qwen3.5-4B | 132.77 | 145.19 [145.08, 145.25] | 7.60 [7.59, 7.60] |
| CLINC | Kev-4B → Qwen3.5-4B | 44.49 | 171.17 [171.13, 171.25] | 12.62 [12.60, 12.64] |
| CLINC | StartLux-4B → Qwen3.5-4B | 38.93 | 39.70 [39.57, 39.85] | 25.04 [24.60, 25.30] |
| SQuAD | Kev-4B | 35.05 | 38.66 [38.30, 39.37] | 27.74 [26.54, 28.34] |
| SQuAD | StartLux-4B | 38.48 | 39.77 [39.71, 39.81] | 25.84 [25.82, 25.85] |
| SQuAD | Qwen3.5-4B | 140.88 | 146.38 [146.28, 146.47] | 7.13 [7.13, 7.13] |
| SQuAD | Kev-4B → Qwen3.5-4B | 171.89 | 186.56 [186.29, 186.79] | 7.61 [7.58, 7.63] |
| SQuAD | StartLux-4B → Qwen3.5-4B | 38.86 | 55.11 [53.48, 58.29] | 21.80 [21.75, 21.85] |

### Concurrency 8

| Task | Deployment | P50 mean (ms) | P95 mean [min, max] (ms) | Throughput mean [min, max] (inputs/s) |
|---|---|---:|---:|---:|
| CLINC | Kev-4B | 137.89 | 145.47 [143.01, 149.42] | 56.75 [55.81, 57.42] |
| CLINC | StartLux-4B | 134.65 | 137.57 [136.42, 139.67] | 59.10 [58.92, 59.20] |
| CLINC | Qwen3.5-4B | 240.64 | 278.92 [277.55, 280.33] | 32.71 [32.53, 32.88] |
| CLINC | Kev-4B → Qwen3.5-4B | 226.94 | 614.49 [606.57, 624.05] | 25.16 [24.13, 25.67] |
| CLINC | StartLux-4B → Qwen3.5-4B | 134.58 | 145.29 [144.46, 146.26] | 56.69 [56.51, 56.89] |
| SQuAD | Kev-4B | 171.29 | 271.86 [202.33, 410.55] | 43.63 [38.16, 46.45] |
| SQuAD | StartLux-4B | 134.92 | 150.60 [150.33, 150.79] | 57.88 [57.80, 58.03] |
| SQuAD | Qwen3.5-4B | 254.26 | 301.25 [299.37, 303.19] | 30.76 [30.73, 30.80] |
| SQuAD | Kev-4B → Qwen3.5-4B | 518.14 | 744.79 [737.11, 757.66] | 17.27 [16.88, 17.53] |
| SQuAD | StartLux-4B → Qwen3.5-4B | 153.55 | 249.67 [249.24, 250.34] | 44.21 [44.14, 44.28] |

### Direct StartLux-4B against direct Qwen3.5-4B

The ratios divide the round means above.

| Task / concurrency | Throughput, StartLux-4B / Qwen3.5-4B | P50, Qwen3.5-4B / StartLux-4B | P95, Qwen3.5-4B / StartLux-4B |
|---|---:|---:|---:|
| CLINC / 1 | 3.42× | 3.47× | 3.73× |
| SQuAD / 1 | 3.63× | 3.66× | 3.68× |
| CLINC / 8 | 1.81× | 1.79× | 2.03× |
| SQuAD / 8 | 1.88× | 1.88× | 2.00× |

### Serial against concurrent load

From concurrency 1 to 8, StartLux-4B on CLINC went from 26.02 to 59.10 inputs/s while its P95 rose
from 38.90 ms to 137.57 ms. Higher concurrency raised throughput and per-request latency together, so
the original report advises choosing the load against throughput and tail-latency requirements
jointly, since higher concurrency does not make each request faster. Concurrency here is the number of client
worker threads. The [V1 validation record](../../VALIDATION.md) reports client concurrency
separately from server-side batching, and the benchmark recorded no server batch statistics.

Kev-4B on SQuAD at concurrency 8 was clearly slower in its first round, with a P95 of 410.55 ms
against about 202.33 and 202.70 ms in the other two rounds, and a throughput of 38.16 against 46.45
and 46.29 inputs/s. The report keeps all three rounds and their range and excludes none. The traces
cannot identify the system cause of this variation.

### Cascade quality, deferral and cost on the 200-input workload

These are round means on the repeated 200-input serving workload and do not replace the full test
accuracy. Both cascades ran the front model on every input and called Qwen3.5-4B only when the gate
rejected; they used the refitted temperatures and thresholds frozen in the prediction study.

| Deployment | CLINC accuracy, c1 / c8 | CLINC fallback, c1 / c8 | SQuAD accuracy, c1 / c8 | SQuAD fallback, c1 / c8 |
|---|---:|---:|---:|---:|
| Kev-4B | 80.00% / 80.00% | 0.00% / 0.00% | 81.00% / 80.53% | 0.00% / 0.00% |
| StartLux-4B | 94.50% / 94.50% | 0.00% / 0.00% | 93.00% / 93.00% | 0.00% / 0.00% |
| Qwen3.5-4B | 88.50% / 88.50% | 0.00% / 0.00% | 87.50% / 87.50% | 0.00% / 0.00% |
| Kev-4B → Qwen3.5-4B | 87.00% / 87.00% | 33.00% / 33.00% | 87.00% / 87.00% | 65.50% / 65.39% |
| StartLux-4B → Qwen3.5-4B | 94.50% / 94.50% | 0.50% / 0.50% | 93.50% / 93.50% | 5.00% / 5.00% |

1. CLINC, Kev-4B → Qwen3.5-4B deferred 33% of inputs. Serial throughput was 66.1% higher than direct
   Qwen3.5-4B, but accuracy was 87.0% against 88.5% and the P95 was 171.17 ms against 145.19 ms. At
   concurrency 8 throughput fell to 0.77 times Qwen3.5-4B's, and the P95 was about 2.20 times as
   high. The better serial P50 did not carry over to high concurrency or to the tail.
2. SQuAD, Kev-4B → Qwen3.5-4B sent about 65.4–65.5% of inputs to the fallback. Serial throughput was
   only 6.8% above Qwen3.5-4B, with a higher P50 and P95. At concurrency 8 throughput was 0.56 times
   Qwen3.5-4B's and the P95 about 2.47 times as high. Measured accuracy was slightly below direct
   Qwen3.5-4B.
3. CLINC, StartLux-4B → Qwen3.5-4B deferred 1 of 200 inputs, and accuracy equalled direct StartLux-4B.
   Throughput was about 3.8% (c1) and 4.1% (c8) below direct StartLux-4B, and both models had to stay
   resident on the same GPU.
4. SQuAD, StartLux-4B → Qwen3.5-4B deferred 10 of 200 inputs, and accuracy went from 93.0% to 93.5%,
   one more correct prediction on this subset. Throughput was about 15.6% (c1) and 23.6% (c8) below
   direct StartLux-4B. On the full 2,000-input test the net gain was 5 inputs with a paired interval
   spanning zero ([prediction study](../formal-2026-11-02/README.md)), and the repeated 200-input
   subset cannot strengthen a claim about accuracy significance.
5. The SQuAD StartLux-4B cascade deferred exactly 5% of inputs, so its P95 lies near the boundary
   between requests that ended at the front model and requests that went to the fallback. That P95
   does not measure the fallback request itself.

These quality and cost trade-offs were measured on the complete serving combinations. The
measurement does not split the extra cost into model kernels, service queueing, caching or
contention between two models on one GPU, so no single mechanism is reported as the proven cause.

The formal predictions of the three models on this 200-input subset have the same accuracy as the
concurrency 1 measurement: CLINC 80.0% for Kev-4B, 94.5% for StartLux-4B and 88.5% for Qwen3.5-4B;
SQuAD 81.0%, 93.0% and 87.5%. These differ from the accuracies on the full 600- and 2,000-input test
sets mainly because the subset differs, and the serving subset cannot replace the final quality
evaluation.

### GPU time and memory

| Task | Deployment | GPU-seconds per 1,000 inputs, c1 / c8 | Peak sampled GPU memory (MiB), c1 / c8 | Lowest sampled free fraction, c1 / c8 |
|---|---|---:|---:|---:|
| CLINC | Kev-4B | 34.26 / 17.63 | 18,735 / 19,609 | 59.33% / 57.43% |
| CLINC | StartLux-4B | 38.43 / 16.92 | 18,313 / 18,545 | 60.25% / 59.74% |
| CLINC | Qwen3.5-4B | 131.61 / 30.57 | 18,071 / 18,469 | 60.77% / 59.91% |
| CLINC | Kev-4B → Qwen3.5-4B | 79.22 / 39.78 | 36,802 / 37,986 | 20.11% / 17.54% |
| CLINC | StartLux-4B → Qwen3.5-4B | 39.94 / 17.64 | 36,380 / 36,612 | 21.03% / 20.53% |
| SQuAD | Kev-4B | 36.09 / 23.11 | 19,767 / 19,969 | 57.09% / 56.65% |
| SQuAD | StartLux-4B | 38.70 / 17.28 | 18,545 / 18,605 | 59.74% / 59.61% |
| SQuAD | Qwen3.5-4B | 140.31 / 32.51 | 18,471 / 18,471 | 59.90% / 59.90% |
| SQuAD | Kev-4B → Qwen3.5-4B | 131.40 / 57.93 | 38,144 / 38,458 | 17.20% / 16.52% |
| SQuAD | StartLux-4B → Qwen3.5-4B | 45.87 / 22.62 | 36,636 / 36,698 | 20.47% / 20.34% |

GPU-seconds are three-round means; memory columns give the extreme over the three rounds. The memory
records of all 60 cells come from the same GPU UUID. The lowest recorded free fraction was 16.52%,
a peak use of 38,458 of 46,068 MiB, in the SQuAD Kev-4B → Qwen3.5-4B cell at concurrency 8, and every
cell met the 10% free-memory requirement. Co-resident model pairs left much less memory headroom
than direct serving.

`allocated_gpu_seconds_per_1000` counts the wall-clock seconds for which the one allocated GPU was
occupied per 1,000 inputs in the timed interval; at concurrency 8, for example, direct StartLux-4B
needed about 16.92 s on CLINC and 17.28 s on SQuAD, and direct Qwen3.5-4B 30.57 s and 32.51 s. It
does not equal kernel busy time and leaves out model startup, warm-up, idle time and storage, so it
is neither a complete bill nor a dollar cost.

### Label and routing changes under concurrency

No run failed under concurrency, and a few per-input outputs still varied between executions.

1. SQuAD input `squad:5727f6723acd2414000df0e9`, gold `answerable`, was labelled `answerable` in 14 of
   14 concurrency 1 executions of direct Kev-4B. At concurrency 8 it was `answerable` in 1 of 20
   executions and `unanswerable` in 19 of 20. This lowered Kev-4B's workload accuracy from 81.00% to
   80.50–80.58% across the three rounds (mean 80.53%).
2. In Kev-4B → Qwen3.5-4B the front-model label of the same input also changed, but the fallback kept
   the final label constant. The route of another input, `squad:572fe53104bcaa1900d76e69`, changed
   from deferral to acceptance in 2 of 9 executions at concurrency 8, so the three-round fallback rate
   was about 65.39% against 65.50% at concurrency 1.
3. Across all timed traces, the final labels of direct StartLux-4B, direct Qwen3.5-4B, both cascades
   and direct Kev-4B on CLINC stayed consistent within each workload. This consistency covers the
   observed repeats and is no guarantee for future batches.

### Figures

These figures use three-round means and min–max whiskers. The bundle's own figures use the median
across rounds, so the two summaries differ slightly; both the original figures and data are kept.

![Throughput of the five deployments on CLINC and SQuAD at concurrency 1 and 8, three-round means with min–max whiskers](figures/throughput.png)

![Mean of round-specific P95 request latency for the five deployments at concurrency 1 and 8](figures/request_latency_p95.png)

## Interpretation and limits

1. The throughput and latency ratios belong to this hardware, interface, output format and workload.
   They do not compare the models' general generation speed and do not extend to other deployment
   conditions.
2. The request latency starts when a worker begins `cascade_call` and excludes the controller's
   pre-worker queue, so it does not measure the full time from submission under open traffic.
3. Throughput uses each round's recorded wall-clock time as its denominator. The traces carry no
   independent start and end timestamps; the audit verified the formula under that denominator and
   cannot re-measure a wall-clock interval that has already ended.
4. Startup and warm-up were outside the timed interval, so these are warm-service measurements.
5. The three rounds share hardware, inputs and service process, and the deployment order was not
   randomised. The report gives means and ranges, treats none of the 60,200 repeated executions as
   independent accuracy samples and builds no performance confidence intervals from three rounds.
6. The results are limited to the frozen BF16 serving implementation, the warm-up conditions, one GPU
   and a closed-loop load. Queueing under open arrivals, long-run stability and variation across
   machines were not measured.
7. The raw time series of GPU memory samples were not archived, only per-round summaries. The
   independent audit checked sample counts, device IDs and the arithmetic consistency of peak use and
   minimum free fraction; the summaries cannot exclude shorter peaks between samples.
8. The extra cost of the cascades was not decomposed by mechanism, and the slow first Kev-4B SQuAD
   round at concurrency 8 has no identified cause; it was kept.
9. The 200-input workload repeats a subset of the test inputs and cannot replace the full test
   evaluation.

## Files

| File | Content |
|---|---|
| [README.md](README.md) | This summary |
| [summary.csv](summary.csv) | 20 groups (task × deployment × concurrency), 3 rounds each: total timed inputs, unique inputs, P50 and P95 (ms), throughput and successful throughput (inputs/s), accuracy, fallback fraction and allocated GPU-seconds per 1,000 inputs as mean, min and max; lowest sampled free GPU-memory fraction and peak sampled memory (MiB) |
| [plot_summary.py](plot_summary.py) | Regenerates the two figures from the 60 rows of the bundle's `benchmark/summary.json`, read from `results/returned-benchmark-2026-11-02-130735/` relative to the repository root (extracted bundle, outside Git); bars are three-round means, whiskers min–max |
| [figures/throughput.png](figures/throughput.png), [.pdf](figures/throughput.pdf) | Successful requests per second for the five deployments, CLINC and SQuAD, concurrency 1 and 8 |
| [figures/request_latency_p95.png](figures/request_latency_p95.png), [.pdf](figures/request_latency_p95.pdf) | Mean of the three round-specific P95 request latencies, same layout |
| [RESULTS_SECTION_DRAFT.md](RESULTS_SECTION_DRAFT.md) | English draft of a results section that combines Study 1's predictive and serving results; the file calls itself an evidence-backed writing draft |
| [SHA256.json](SHA256.json) | SHA-256 of the report files and of the audit receipts and scripts in `.validation/benchmark-2026-11-02/` under `<evidence-root>`, with the archive SHA-256; paths are relative to the original project root. It also lists the original Chinese report `BENCHMARK_ZH.md`, preserved at tag `course-submission-2026-11-22` |

## Provenance

1. The archive is entry `benchmark-complete-20261102-210735` in
   [BUNDLE_INDEX.json](../../records/BUNDLE_INDEX.json) (921 manifest files verified; the 669 earlier
   prediction, calibration and analysis files were unchanged). Its extracted copy, with the
   per-request traces and the raw 60-cell `benchmark/summary.csv`, is
   `results/returned-benchmark-2026-11-02-130735/` under `<evidence-root>`.
2. On 2026-11-02 an independent audit re-parsed labels and probabilities from the raw response in
   every trace, recomputed routes with the frozen refitted temperature and gate, checked the 200
   inputs of every cycle and recomputed P50, P95, accuracy, fallback rate and the throughput formula.
   All 60 cells passed, and the configuration, calibration and benchmark source fingerprints matched.
   The receipts (`independent_metrics.json` with `independent_metrics.py`, and the archive integrity
   audit `audit_archive.json`) are in `.validation/benchmark-2026-11-02/` under `<evidence-root>`,
   and their SHA-256 values are in [SHA256.json](SHA256.json). The audit is repeated from
   `<evidence-root>` with a controller Python that has NumPy, writing to paths that do not yet exist:

   ```bash
   python .validation/benchmark-2026-11-02/independent_metrics.py \
     --archive records/bundles/benchmark-complete-20261102-210735-72138989815c.zip \
     --result /tmp/benchmark-independent-recheck.json \
     --summary /tmp/benchmark-independent-summary.csv
   ```

3. [repo-adoption-2026-11-03.json](../../records/repo-adoption-2026-11-03.json) records the report
   files copied into this repository with their SHA-256 and the re-hashing of the complete archive.
4. The original report is preserved at tag `course-submission-2026-11-22` as
   [BENCHMARK_ZH.md](https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/reports/benchmark-2026-11-02/BENCHMARK_ZH.md).
