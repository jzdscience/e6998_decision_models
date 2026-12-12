# Budget-serving follow-up: online 10% cap on the StartLux-4B → StartLux-9B cascade (accepted 2026-11-18)

This follow-up served the frozen StartLux-4B → StartLux-9B cascade from Study 4 under live Poisson
load on one NVIDIA L40S and compared five deployments: direct StartLux-4B, direct StartLux-9B, the
cascade with its frozen threshold, the same threshold under a causal cap of one StartLux-9B call per
ten arrived offers, and random deferral under that cap. Each deployment ran at 10, 20, 40 and 80
requests/s in 120-second windows over three repeats, 60 cells and 269,195 offers in all, on the 1,737
eligible dev inputs that Study 4 had already evaluated.

In the 12 capped cells the ledger held StartLux-9B attempts at 0.09928 to 0.09996 per offer, and no
cell recorded an error, a deadline miss or an unused permit. The uncapped threshold sent 24.6% to
26.3% of admitted requests to StartLux-9B. At 20 and 40 requests/s the capped cascade returned 0.11 to
0.29 more timely-correct answers per second within 500 ms than direct StartLux-4B and 0.20 to 0.58
fewer than direct StartLux-9B, in every repeat. At 80 requests/s direct StartLux-4B kept 55.86 [55.65,
58.21] timely-correct answers per second, while every deployment that calls StartLux-9B fell to 0.19
to 0.49 per second and rejected 19.7% to 39.8% of offers at the client's limit of 64 requests in
flight. Values are medians [min, max] over three repeats.

## Design

| Condition | Call behaviour | GPU memory share |
|---|---|---|
| `direct4b` | Every admitted request calls StartLux-4B | StartLux-4B 0.90 |
| `direct9b` | Every admitted request calls StartLux-9B | StartLux-9B 0.90 |
| `threshold` | StartLux-4B first; StartLux-9B when the frozen gain reaches the threshold | 0.40 + 0.50 |
| `budget` | Threshold candidates, subject to the causal 10% cap | 0.40 + 0.50 |
| `random` | StartLux-4B first; Bernoulli(0.10) candidates, subject to the same cap | 0.40 + 0.50 |

| Item | Setting |
|---|---|
| Status | The protocol `anli-budget-serving-v1` revision 1 was fixed on 2026-11-16 before any node run ([configs/budget_serving_protocol.json](../../configs/budget_serving_protocol.json)). The study is a retrospective systems study, because the cascade was chosen after a secondary Study 4 result had been viewed and all inputs had been evaluated |
| Workload | The 1,737 eligible dev inputs (1,540 premise groups) of [Study 4](../learnability-2026-11-15/README.md), gold labels 586 entailment, 575 neutral and 576 contradiction. Inputs are offered in seeded, shuffled complete cycles, and within a repeat and rate all five conditions receive the same Poisson arrival trace and input order |
| Models | StartLux-4B (StartLux-Decision-v1.1-4B-Instant, revision `416088f77cfce09633906a3675c7cd2e5dabcf10`, native temperature 1.1103) and StartLux-9B (revision `18a17f734966b213b2f00fa9c915e8b9af2a9b20`, native temperature 1.1014); vLLM in BF16, 8,192-token limit, `max_num_seqs` 64, no truncation, prefix cache off |
| Frozen policy | Study 4 cell `startlux9b/n18000/front`: selected candidate 2, L2 0.01, threshold 0.027109315183045934, deferral when gain ≥ threshold. The gain is computed live from the StartLux-4B answer (three class probabilities, three predicted-class indicators, log1p of the input character count) with the frozen `front_features` and two `score_head` calls. In Study 4 the threshold deferred 87 of 900 selection inputs and 438 of 1,737 eligible-dev inputs, and the exact 10% quota gave 173 deferrals with 1,290 correct |
| Budget rule | R(t) ≤ floor(O(t)/10), where O(t) counts offers that have arrived in the cell, client-rejected ones included, and R(t) counts StartLux-9B permits issued. A permit is granted under a lock only if reserved < offered // 10; there is no credit from future arrivals, no refund and no retry, and counters restart at zero in every stage and cell |
| Failure accounting | A denied valid candidate returns the StartLux-4B answer. A failed StartLux-4B call is a forced candidate; in the capped conditions it still needs a permit and stays failed when denied. A permit stays charged when the shared deadline expires before the StartLux-9B call and is recorded as unused. A StartLux-4B answer that `front_features` rejects is a `router_input` failure with no permit. An unusable HTTP 200 body is an `invalid_response` failure with its decode phase (`answer`, `json`, `utf8` or `size`). Every failure stays in all denominators |
| Load | Poisson arrivals at 10, 20, 40 and 80 requests/s, 120-second windows, 3 repeats, 60 cells; rates shuffled per repeat and conditions shuffled per repeat and rate with fixed seeds |
| Client and deadlines | 16 workers, at most 64 requests in flight, one HTTP attempt per model call. Client queueing counts toward the SLO. Once a worker starts, both stages share min(30 s, remaining drain); a late answer counts as a deadline failure and never triggers the fallback. Drain at most 60 s |
| Cell lifecycle | Fresh services per cell (StartLux-4B started first in pair conditions), serial warm-up on the first 30 of the 90 Study 3 (V3) train-source development inputs, a fresh ledger, the measurement window, then a verified stop and GPU cleanup |
| Primary metric | Timely-correct answers per second at the 500 ms SLO: correct labels actually returned within the SLO in the 120-second offer window, divided by 120 |
| Secondary metrics | 1,000 ms goodput; offered, admitted, rejected, failed and late counts; accuracy among successful responses; correct answers per offer; StartLux-9B attempts per offer; candidates, grants and denials; live rescues and harms where both stages answered; p50, p95 and p99 latency; queueing; GPU memory and KV cache |
| Summary | Median, minimum and maximum over three repeats and per-repeat paired differences; every prespecified cell is kept |
| Seeds | Protocol seed 20261116. Formal arrival traces use 20261116 + 1000 × repeat + rate (input shuffle +1,000,000). Random flags come from the string seed `"20261116:random-candidates:r<repeat>-rate<rate>"`, one `rng.random() < 0.1` draw per offer, written before measurement |
| Freeze | All raw traces, ledgers and verified stops of the 60 cells were frozen in `freeze.json` before any gold label was parsed |
| Hardware | A Slurm GPU node with one NVIDIA L40S (48 GB; 46,068 MiB total). All 60 cells ran in one Slurm job on the same card and driver (580.126.09) |
| Source | Commit `cb817901f35401855cea7bd92cccc8551f46044d`; 81 source files verified against the recorded source closure. The release is recorded in [records/budget-serving-2026-11-16/](../../records/budget-serving-2026-11-16/README.md) |
| Result archive | `records/bundles/budget-serving-complete-20261118-a7ea868624ab.zip`, SHA-256 `a7ea868624abb356b9dc627bd180610f7098a890199ac5f2d001edb58225f939`, 96,952,826 bytes, 1,664 ZIP members (1,663 manifest files; the freeze lists 1,647) |

The execution conventions below were fixed when the software was finalized on 2026-11-16 and were not
changed during the run:

1. The pair preflight starts its services through the `threshold` condition, and the three pair
   conditions share the same pair controls.
2. Each of the four run controls (direct4b, direct9b, pair4b, pair9b) gets its own tokenizer report,
   each with a 1,200-second watchdog limit.
3. The random flags and the integer trace seeds come from separate seed streams; the preflight smoke
   uses the string seed `"20261116:random-candidates:preflight-smoke"`.
4. The GPU driver is part of the run identity. A node with a different driver cannot join the started
   study, and the program does not relax this check.
5. An attempt starts only when the remaining allocation time covers its full watchdog ceiling (about
   64 minutes for a pair cell and 96 minutes for the pair preflight).
6. The offline audit uses the same released source as the node run, the source closure recorded in
   `study.json`.
7. The freeze must match the full evidence inventory, the token, preflight and cell receipts and the
   source fingerprint, and failed or interrupted attempts cannot be deleted.

## Results

### Main table (median [min, max] over three repeats)

The StartLux-9B attempt share and the rejection share use all offers as denominator, client-rejected
offers included.

| Condition | Rate (requests/s) | Timely-correct/s, 500 ms | Timely-correct/s, 1,000 ms | Accuracy among successful (%) | StartLux-9B attempts per offer | Rejected (% of offers) | p95 latency (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|
| direct4b | 10 | 6.90 [6.88, 7.21] | 6.90 [6.88, 7.21] | 72.26 [72.19, 73.20] | 0.000 [0.000, 0.000] | 0.0 [0.0, 0.0] | 103 [103, 109] |
| direct4b | 20 | 14.41 [14.24, 14.80] | 14.41 [14.24, 14.80] | 72.51 [71.90, 72.74] | 0.000 [0.000, 0.000] | 0.0 [0.0, 0.0] | 120 [120, 122] |
| direct4b | 40 | 28.91 [28.73, 29.49] | 28.91 [28.73, 29.49] | 72.64 [72.45, 72.77] | 0.000 [0.000, 0.000] | 0.0 [0.0, 0.0] | 124 [124, 125] |
| direct4b | 80 | 55.86 [55.65, 58.21] | 58.32 [57.39, 58.52] | 72.68 [72.61, 72.74] | 0.000 [0.000, 0.000] | 0.0 [0.0, 0.0] | 462 [405, 498] |
| direct9b | 10 | 7.18 [6.99, 7.42] | 7.18 [6.99, 7.42] | 74.45 [74.35, 75.15] | 1.000 [1.000, 1.000] | 0.0 [0.0, 0.0] | 105 [102, 109] |
| direct9b | 20 | 14.88 [14.65, 15.31] | 14.88 [14.65, 15.31] | 74.59 [74.37, 75.09] | 1.000 [1.000, 1.000] | 0.0 [0.0, 0.0] | 122 [121, 123] |
| direct9b | 40 | 29.63 [29.57, 30.33] | 29.64 [29.57, 30.33] | 74.77 [74.29, 74.85] | 1.000 [1.000, 1.000] | 0.0 [0.0, 0.0] | 313 [282, 324] |
| direct9b | 80 | 0.27 [0.25, 0.29] | 0.61 [0.58, 0.65] | 74.67 [74.38, 74.84] | 0.618 [0.607, 0.631] | 38.2 [36.9, 39.3] | 1314 [1308, 1322] |
| threshold | 10 | 7.10 [6.99, 7.37] | 7.10 [6.99, 7.37] | 74.28 [73.85, 74.45] | 0.259 [0.251, 0.263] | 0.0 [0.0, 0.0] | 165 [160, 168] |
| threshold | 20 | 14.79 [14.61, 15.20] | 14.79 [14.61, 15.20] | 74.37 [73.85, 74.67] | 0.253 [0.251, 0.258] | 0.0 [0.0, 0.0] | 209 [209, 215] |
| threshold | 40 | 28.82 [28.57, 29.57] | 29.54 [29.41, 30.21] | 74.37 [74.04, 74.54] | 0.250 [0.249, 0.250] | 0.0 [0.0, 0.0] | 444 [442, 473] |
| threshold | 80 | 0.31 [0.19, 0.41] | 0.72 [0.71, 0.93] | 74.45 [74.16, 74.81] | 0.149 [0.148, 0.154] | 39.6 [39.1, 39.8] | 1508 [1503, 1517] |
| budget | 10 | 6.97 [6.92, 7.21] | 6.97 [6.92, 7.21] | 72.89 [72.26, 73.65] | 0.099 [0.099, 0.099] | 0.0 [0.0, 0.0] | 125 [125, 133] |
| budget | 20 | 14.52 [14.45, 14.98] | 14.52 [14.45, 14.98] | 73.29 [72.79, 73.57] | 0.100 [0.099, 0.100] | 0.0 [0.0, 0.0] | 164 [158, 165] |
| budget | 40 | 29.11 [29.02, 29.75] | 29.11 [29.02, 29.75] | 73.38 [72.95, 73.41] | 0.100 [0.100, 0.100] | 0.0 [0.0, 0.0] | 204 [201, 206] |
| budget | 80 | 0.31 [0.30, 0.44] | 8.86 [7.89, 9.14] | 73.04 [72.79, 73.59] | 0.100 [0.100, 0.100] | 29.3 [27.6, 29.3] | 1246 [1232, 1251] |
| random | 10 | 6.89 [6.88, 7.22] | 6.89 [6.88, 7.22] | 72.35 [72.10, 73.20] | 0.092 [0.090, 0.093] | 0.0 [0.0, 0.0] | 124 [122, 128] |
| random | 20 | 14.42 [14.32, 14.82] | 14.42 [14.32, 14.82] | 72.78 [72.02, 72.93] | 0.094 [0.092, 0.097] | 0.0 [0.0, 0.0] | 151 [142, 155] |
| random | 40 | 29.00 [28.82, 29.49] | 29.00 [28.82, 29.50] | 72.79 [72.68, 72.88] | 0.094 [0.094, 0.097] | 0.0 [0.0, 0.0] | 209 [206, 223] |
| random | 80 | 0.46 [0.38, 0.49] | 31.68 [29.48, 32.74] | 72.79 [72.49, 73.28] | 0.079 [0.077, 0.080] | 20.5 [19.7, 21.8] | 1143 [1111, 1148] |

![Timely-correct answers per second within 500 ms (left) and 1,000 ms (right) for the five conditions at 10, 20, 40 and 80 requests/s, medians with min-max bars over three repeats](fig_goodput.png)

![Mean worker time per admitted offer against the 16-workers-per-rate budget (left, log scale) and the share of offers rejected at 64 requests in flight (right), by condition and offered rate](fig_capacity.png)

### 10 to 40 requests/s

No offer was rejected, failed or missed its deadline at these rates. By median, direct9b returned the
most timely-correct answers per second at 10, 20 and 40 requests/s, 29.63 [29.57, 30.33] at 40
requests/s. The paired differences below subtract two conditions within the same repeat, rate and
input trace, in timely-correct answers per second at 500 ms, listed for repeats 0, 1 and 2.

| Contrast | 20 requests/s | 40 requests/s |
|---|---|---|
| budget − direct4b | +0.11, +0.21, +0.18 | +0.29, +0.20, +0.26 |
| budget − direct9b | −0.36, −0.20, −0.33 | −0.55, −0.53, −0.58 |
| budget − random | +0.10, +0.13, +0.16 | +0.20, +0.11, +0.26 |
| budget − threshold | −0.28, −0.16, −0.22 | +0.19, +0.53, +0.18 |
| direct9b − direct4b | +0.47, +0.41, +0.51 | +0.84, +0.73, +0.84 |

These values are rounded half away from zero from [paired.csv](paired.csv), which also holds the 10
and 80 requests/s rows and five more metrics for eight contrasts.

At 20 and 40 requests/s, accuracy among successful responses was 0.5 to 1.1 pp higher for budget than
for direct4b and 1.0 to 1.8 pp lower than for direct9b, with the same direction in all three repeats.
At 10 requests/s budget and direct4b differed by 0 to +0.07 timely-correct answers per second. The
threshold condition, which sent about 25% of offers to StartLux-9B, was 0.8 to 1.6 pp more accurate
than budget. At 40 requests/s its p95 latency was 442 to 473 ms and some correct answers arrived after
500 ms, so it returned 0.18 to 0.53 fewer timely-correct answers per second than budget at 500 ms and
0.39 to 0.46 more at 1,000 ms.

### 80 requests/s

Direct4b returned 55.86 [55.65, 58.21] timely-correct answers per second within 500 ms, with p95
latency of 405 to 498 ms and 12.2 to 13.4 workers busy on average. Direct9b and the three pair
conditions fell to 0.19 to 0.49 per second. These four conditions occupied a worker for 252 to 335 ms
per admitted request on average, while 16 workers at 80 requests/s leave 200 ms per request. The client
pool therefore stayed full at 15.93 to 15.97 busy workers on average, the median queueing time was
0.69 to 0.97 s, and 19.7% to 39.8% of offers were rejected because all 64 in-flight slots were taken.
At 1,000 ms the order follows the mean worker time: random 31.68, budget 8.86, threshold 0.72 and
direct9b 0.61. At 40 requests/s the same four conditions occupied a worker for 116 to 211 ms on average,
so model service also slowed under high concurrency. The evidence combines the 16 client workers, the
64-request in-flight limit, model service time and the 0.40/0.50 memory split, and it cannot separate
their contributions.

### Budget control and live rescues

In the 12 budget cells StartLux-9B attempts per offer ranged from 0.09928 to 0.09996, and attempts
equalled grants. Ten cells ended with exactly floor(offered/10) permits; the two 20 requests/s cells of
repeats 0 and 2 ended one short, because permits are used only when a candidate arrives. Across the
threshold and budget cells the frozen threshold made 24.6% to 26.3% of admitted requests candidates,
close to the 438 of 1,737 (25.2%) it deferred on eligible dev in Study 4. Budget denied 60% to 62% of candidates at 10 to 40 requests/s and
43.5% to 46.5% at 80 requests/s. The random condition shared the cap and used 0.077 to 0.097 StartLux-9B
attempts per offer, below the cap and furthest below it at 80 requests/s, because rejected offers count
in O(t) without producing candidates. The independent audit replayed 16,234 permit decisions (16,214
in the 24 capped formal cells and 20 in the preflight smokes); every grant satisfied reserved <
floor(offered/10), and every denial occurred with the cap exhausted.

Rescues and harms were counted only on offers where both stages returned a label (live pairs). At 40
requests/s, by repeat:

| Condition | Live pairs | Rescues | Harms |
|---|---|---|---|
| threshold | 1,185, 1,193, 1,216 | 160, 164, 168 | 82, 84, 86 |
| budget | 474, 478, 486 | 63, 64, 64 | 27, 41, 33 |
| random | 447, 452, 472 | 39, 36, 34 | 28, 24, 33 |

Requests chosen by the learned threshold had a higher ratio of rescues to harms than randomly chosen
ones. The same input recurs across offers, so these counts describe this workload only.

### Lifecycle and data integrity

All 60 cells started fresh services, and 252 process-ID checks found no reuse across cells. Memory
shares matched the protocol, and health checks, the 30-input warm-ups and the supervision receipts
(`COMPLETE`, exit code 0, before the watchdog) all passed. Stop receipts show no remaining GPU compute
process, no remaining owned process and no signal sent, with stops taking 0.24 to 0.36 s. Engine logs
show no preemption or failure, and single-role startup took 78 to 157 s. The three preflights
(direct4b, direct9b, pair) passed with all 90 serial inputs and all 295 concurrent offers successful in
each, and the ledgers of the pair smoke runs replayed correctly (the budget smoke granted 9 permits
under a cap of 11). The token reports cover 1,827 inputs and the native process-ownership self-test passed.

On 2026-11-17 the preflight plan began at 05:43 UTC, the formal cells ran from 05:56:49 to 10:28:27
UTC (210 to 424 s per cell, about 4.5 h), the freeze was written at 10:29:00, the gold access receipt
at 10:29:22 and the completion at 10:30:07. The session deadline was 2026-11-18 05:36:30 UTC, about 19
hours after completion. Peak whole-card memory use during sampling was 40,632 to 41,999 MiB (39.7 to
41.0 GiB) of 46,068 MiB. The vLLM startup logs report KV cache of 30.98 GiB for direct4b, 21.98 GiB
for direct9b and 8.78 GiB (StartLux-4B) plus 4.22 GiB (StartLux-9B) for the pair conditions, enough
for about 101, 71.7, 28.6 and 13.7 concurrent requests at the full 8,192-token length. The configured
`max_num_seqs` was 64 and ANLI requests are far shorter than 8,192 tokens, so these estimates only
indicate the relative cache headroom of each deployment.

Across the 269,195 offers there were 0 errors, 0 deadline misses and 0 unused permits. All 36,559
client rejections occurred in the 12 cells at 80 requests/s for direct9b and the three pair conditions,
each with exactly 64 requests in flight. Reconstructed from timestamps alone, saturated cells show up to
18 instants per cell with 65 overlapping requests, because `measurement.py` records the dispatch time
before taking one of the 64 in-flight slots and records completion before releasing it. At each such
instant an earlier request completed between the offer's dispatch time and its worker start, so the
semaphore limit of 64 always held.

## Interpretation and limits

1. The online ledger kept StartLux-9B calls within 10% of arrived offers with zero errors and zero
   unused permits, and the frozen router computed gains from live StartLux-4B answers with a candidate
   share close to the offline history. The original report treats these two points as system-level
   conclusions.
2. The capped cascade at 20 to 40 requests/s returned 0.1 to 0.3 more timely-correct answers per
   second than direct4b in this single-L40S set of deployments, with 0.5 to 1.1 pp higher accuracy, at
   the cost of StartLux-9B calls on about 10% of requests and a two-model memory split. At 10, 20 and 40
   requests/s its timely-correct count was below direct9b in all three repeats. The original report
   concluded that the cascade can be described as a small improvement under a call cap at moderate
   load, on the basis of paired differences with a consistent direction, provided the same text states
   that direct9b was higher in this deployment and that the 80 requests/s capacity limit belongs to this
   client and memory configuration.
3. At 80 requests/s direct4b kept a median 55.86 correct answers per second within 500 ms (p95 405 to
   498 ms, so some answers exceeded 500 ms), and every deployment calling StartLux-9B was bound by the
   same client and service capacity.
4. The study is a retrospective systems evaluation on 1,737 eligible dev inputs that Study 4 had
   already evaluated, with a cascade chosen after a secondary result was seen. It makes no new
   confirmatory quality claim or equivalence claim.
5. Repeated offers are workload instances of the same 1,737 inputs. Three repeats are summarized by
   median, minimum, maximum and per-repeat paired differences, and no interval is built from them.
6. Direct conditions used a 0.90 memory share and pair conditions 0.40 + 0.50, so model size,
   co-residency and routing changed together and no difference can be assigned to a single mechanism.
   No dollar cost was measured. Every condition holds a whole L40S, so fewer StartLux-9B calls do not
   lower the bill in proportion.
7. The denominator of the StartLux-9B attempt share includes client-rejected offers. The 64 in-flight
   slots and 16 workers are experimental settings, and the queueing and rejections they produce are
   part of the result.
8. Random deferral shared the hard cap but used fewer StartLux-9B calls, so the comparison with the
   learned threshold does not isolate scoring quality at identical realized cost. A line interpolated
   between the two single-model points would not be a measured co-resident random baseline.
9. The earlier 9B serving follow-up used the ANLI official test and is not a matched control for this
   eligible-dev workload.
10. The independent audit checked returned evidence only and did not re-observe node processes or model
    bytes. It checked the schedules for coverage, order and consistency across conditions without
    regenerating arrival times from the seeds; the acceptance review regenerated all 12 formal schedules
    exactly.
11. Accepting and reporting this study needed no further GPU run. How the 80 requests/s limit changes
    with the worker count, the in-flight limit or a separate GPU per role is a new question that would
    need a new protocol and run.

## Reproduce the audit

The independent audit `scripts/audit_budget_serving_return.py` uses only the standard library and
NumPy, imports no project code and calls no official evaluation. From the repository root:

```bash
.venv-cheap-baselines/bin/python -I -B scripts/audit_budget_serving_return.py \
  --extracted <extracted-serving-bundle> \
  --zip <evidence-root>/records/bundles/budget-serving-complete-20261118-a7ea868624ab.zip \
  --study4-root <study4-overlay> \
  --output <new-output-directory>
.venv-lab/bin/python reports/budget-serving-2026-11-18/make_figures.py \
  --input reports/budget-serving-2026-11-18 --output reports/budget-serving-2026-11-18
```

`<extracted-serving-bundle>` is a read-only, safely unpacked copy of the archive and must contain
`BUNDLE_MANIFEST.json`. `--zip` gives the joined archive for its SHA-256 check; the accepted run read
a byte-identical joined copy named `budget_serving_result-a7ea868624ab.zip`. `<study4-overlay>` is the
Study 4 overlay or extraction used to cross-check the workload IDs and order, the gold bytes, the
frozen head and the threshold; the accepted run used the overlay directory (compact Study 4 bundle plus
the 176 embedding arrays) written by
[scripts/reproduce_learnability_refit.py](../../scripts/reproduce_learnability_refit.py), see
[reports/learnability-refit-2026-11-18/README.md](../learnability-refit-2026-11-18/README.md). Exit
code 0 means every gate passed, 1 an evidence or audit failure, and 2 a missing prerequisite or an
existing output directory.

The audit writes `receipt.json`, `cells.csv`, `summary.csv` and `paired.csv` to the new directory; the
files of those names in this folder come from the accepted run, with the receipt stored as
`audit-receipt.json`. All 33 of its gates passed, with 1,856,775 checks covering the following:

1. The 1,663 manifest files match by SHA-256, with only Finder `.DS_Store` files extra in the
   extraction, and all 1,647 files listed in `freeze.json` (SHA-256 `5842561d…0b7f`, status `FROZEN`,
   `gold_labels_parsed=false`) match. The freeze time of 10:29:00 precedes the gold access receipt at
   10:29:22, and the evaluation receipt binds freeze, access, gold, results and the saved Study 4 gold in
   turn.
2. The saved Study 4 gold (3,537 labels, SHA-256 `d5ca013d…dea6`) restricted to the 1,737 eligible dev
   IDs equals `evaluation/gold.json`, and the workload IDs and order, gold bytes, frozen head and
   threshold match the Study 4 overlay.
3. Trace and schedule agree for every offer on offer number, input and arrival time, the five
   conditions share one Poisson trace, and no ID repeats within a complete input cycle. Arrival,
   dispatch, worker start and completion times are monotone, and the recorded latency, queueing and
   worker times match the timestamp differences within 1e-6 ms.
4. The gain recomputed from the raw probabilities, predicted class and `log1p(len(state))` lies within
   1e-9 of the recorded gain for all 136,263 successful StartLux-4B answers (135,930 in formal cells,
   333 in preflight smokes), and candidacy matches the threshold or the random flag. Random flags
   regenerated from the released seed definition equal the `flags/` files and every route.
5. An event-by-event replay of offers, grants and denials in all 60 cells finds every grant below the
   cap and every denial at the cap. Ledger events match routes, and the fallback journal matches the
   actual StartLux-9B HTTP starts.
6. Per-cell counts, timely-correct counts at both SLOs, accuracy, StartLux-9B attempts, p50, p95 and
   p99 latency, queueing and live rescues and harms match the 1,656 fields of the official
   `results.json`, and the medians, minima and maxima of the 20 summary rows and the 192 paired
   differences match as well. Quantiles use a separately written linear interpolation.
7. Allocation and card identity, fresh services, memory shares, health checks, warm-ups, supervision
   and stop receipts, engine logs and the three preflights all check out, and the node's 20-row summary
   table is reproduced exactly from the independent values.

## Files

| File | Content |
|---|---|
| `README.md` | This summary |
| [NODE_REPORT.md](NODE_REPORT.md) | English summary written by the node pipeline, copied byte for byte from `REPORT.md` in the archive (SHA-256 `3792bd8f…b314`): the 20-row table with correct-per-offer, error, deadline and p95 columns and the node's caveats |
| [summary.csv](summary.csv) | 20 rows (condition × rate) with median, minimum and maximum of timely-correct answers per second at 500 and 1,000 ms, accuracy among successful responses, correct per offer, rejections, errors, deadlines, StartLux-9B attempts per offer and p95 latency |
| [cells.csv](cells.csv) | 60 rows, one per cell: offered, admitted, rejected, successful, errors, deadlines, correct and timely-correct counts, StartLux-9B attempts, candidates, grants, denials and ledger caps, live pairs, rescues, harms, latency and queue quantiles, worker time and active workers, in-flight peaks, GPU memory, KV cache and estimated concurrency, deployment start and stop times, stop duration |
| [paired.csv](paired.csv) | 192 rows: eight contrasts × four rates × six metrics, with repeat-wise values, median, minimum, maximum and a same-sign flag |
| [audit-receipt.json](audit-receipt.json) | Receipt of the independent audit: allocation, the 33 gates with check counts, input and integrity identities, preflights and totals |
| [fig_goodput.png](fig_goodput.png), [fig_goodput.pdf](fig_goodput.pdf) | Timely-correct answers per second at both SLOs |
| [fig_capacity.png](fig_capacity.png), [fig_capacity.pdf](fig_capacity.pdf) | Worker time against the client budget and the rejection share |
| [make_figures.py](make_figures.py) | Draws both figures from `cells.csv`; it recomputes and fits nothing |

The acceptance record pins the SHA-256 of every file above except this README, including the original
Chinese report `RESULTS_ZH.md`, which is preserved at tag `course-submission-2026-11-22`. The scripts
`scripts/audit_budget_serving_return.py` and `tests/test_audit_budget_serving_return.py` (9 tests)
are pinned there as well.

## Provenance

- The return acceptance record [records/budget-serving-return-2026-11-18-acceptance.json](../../records/budget-serving-return-2026-11-18-acceptance.json)
  has status `PASS_COMPLETE_RETURN`. It records the official audit (`PASS`, run in a checkout that
  matches the recorded source), the independent audit (`PASS_INDEPENDENT_SERVING_AUDIT`), 9 verified
  transfer files, 81 verified source files and 12 formal schedules regenerated exactly.
- Software acceptance and the node release are described in
  [records/budget-serving-2026-11-16/](../../records/budget-serving-2026-11-16/README.md).
- The frozen policy comes from [Study 4](../learnability-2026-11-15/README.md), and the run also
  archived the 176 Study 4 embedding arrays used by the [text-head refit](../learnability-refit-2026-11-18/README.md).
- The original report, preserved at tag `course-submission-2026-11-22`, is at
  <https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/reports/budget-serving-2026-11-18/RESULTS_ZH.md>.
