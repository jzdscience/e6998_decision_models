# Study 3 (V3): ANLI routing with Qwen3.5-4B and Qwen3.5-9B fallbacks (accepted 2026-11-03)

Study 3 (V3) tested, on ANLI three-way natural language inference, whether a routing policy that
defers only when the predicted gain is strictly positive beats confidence routing under the same 10%
validation budget cap. StartLux-4B (StartLux-Decision-v1.1-4B-Instant) is the front model, Qwen3.5-9B
was fixed in advance as the primary fallback, and Qwen3.5-4B is a second fallback for comparison. The
three models ran one at a time on a Slurm GPU node with one NVIDIA L40S (48 GB) and produced 17,700
formal predictions (2,700 fitting and 3,200 holdout inputs per model) plus 1,080 development smoke
calls; all 18,780 calls finished without failure or retry. The holdout is the complete official ANLI
test set of 3,200 items (R1/R2/R3 = 1,000/1,000/1,200) in 2,854 normalized premise groups. The bundle
was exported at 15:25:29 PST on 2026-11-03 (23:25:29 UTC) and passed independent verification the same
day.

The pre-specified primary comparison, `positive_gain` minus `confidence` with the Qwen3.5-9B fallback,
was +0.594 pp (exactly +0.59375 pp), with a 95% paired premise-cluster bootstrap interval of
[−0.528, +1.674] pp (exactly [−0.527672, +1.674124] pp) from 2,000 replicates with seed 6998; the
interval includes zero. Both `positive_gain` policies found no request with a positive score on
validation and froze at zero deferral (`mode=none`), which makes the primary policy's holdout accuracy
equal to direct StartLux-4B, 74.188%. The `confidence` threshold that deferred 90 of 900 validation
items (10%) deferred 743 of 3,200 test items (23.219%).

## Design

| Item | Setting |
|---|---|
| Task | ANLI three-way inference (entailment, neutral, contradiction) over rounds R1 to R3. The model sees only the premise, the hypothesis and fixed label descriptions, never the `reason` field, gold labels or adversarial metadata. |
| Source | `anli_v1.0.zip` from the URL in the protocol, SHA-256 `e5c058f2bb4e6190b0651badca2c590e45db95248f8b28cde674615ee40820bf` |
| Splits | Development 90 (10 per round × class), calibration 1,800 (200 per round × class) and validation 900 (100 per round × class), all from the official train split. The holdout keeps all 3,200 official test items (R1/R2/R3 = 1,000/1,000/1,200) in 2,854 normalized premise groups, one of which spans rounds. The official dev split was used only to audit the source. |
| Leakage control | Official train and dev share premises with test, so training candidates exclude test premises and normalized test inputs. Duplicate training inputs with conflicting labels are dropped as a group, and same-label duplicates keep the lexicographically first UID. The remaining premises are assigned 60/30/10 to calibration, validation and development by a seeded hash before the per-round × class quotas are drawn, without topping up any pool, and no premise or full input is shared across the four roles. |
| Models | StartLux-4B, revision `416088f77cfce09633906a3675c7cd2e5dabcf10` (front, GPU memory share 0.40); Qwen3.5-4B, revision `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a` (0.40); Qwen3.5-9B, revision `c202236235762e1c871ad0ccb60c8ee5ba337b9a` (0.80, about 19.3 GB of parameters, downloaded into a separate V3 cache). The models ran sequentially and were never co-resident. |
| Inference | vLLM 0.31.0, BF16, 8,192-token limit, no truncation and no automatic precision or model fallback. Qwen models return constrained label JSON with temperature 0, seed 6998, thinking off and at most 64 output tokens; StartLux-4B uses its native choice interface with `think_mode=never`. Concurrency 1, up to 2 attempts, 120 s timeout. |
| Policies, per fallback | `confidence` scores 1 − the StartLux-4B maximum probability. `class_conditional` fits a logistic head for front-model correctness on the confidence logit and predicted-class one-hot and defers by predicted error. `fixed_gain` scores the difference of the two correctness heads and fills the largest feasible set within the budget. `positive_gain` shares the `fixed_gain` heads but admits only requests with a score strictly above zero, so it may leave budget unused. Gain features are the logit of the released maximum probability, the predicted-class one-hot and `log1p(state characters)`; standardization and both heads use calibration only, with L2 = 0.01, an unpenalized intercept and a Beta(1,1) constant model for a single-class target. |
| Thresholds | Descending complete score-tie groups up to the 10% validation cap, with no holdout top-k or quota recomputation. Local runtime failures force deferral and their budget overrun is reported. |
| Selection | The protocol fixed the primary fallback (Qwen3.5-9B), candidate (`positive_gain`) and reference (`confidence`); validation chose no model, policy, round or hyperparameter. |
| Primary endpoint | Holdout accuracy(`positive_gain`, Qwen3.5-9B) − accuracy(`confidence`, Qwen3.5-9B), with 2,000 paired percentile bootstrap replicates over normalized premise groups (groups spanning rounds are resampled together), seed 6998. The estimand is pooled question-weighted accuracy, so R3's 1,200 items carry more weight than an equal-round average would give them. |
| Secondary results | Direct accuracies, all frozen policies with both fallbacks, per-round results, rescues and harms, failures, actual deferral and oracle complementarity, all descriptive and uncorrected for multiplicity |
| Stopping rules | An exact-token preflight failure, a smoke failure, a model or runtime identity mismatch, or more than 1% terminal runtime errors after 50 new inputs stops the run. Holdout accuracy never triggers a stop, a model change or a threshold change. |
| Performance scope | Serial per-request collection latency and device provenance; no cascade or co-resident throughput was measured |
| Hardware | A Slurm GPU node with one NVIDIA L40S (48 GB); the recorded device details are in the run record below |
| Protocol | [configs/v3_protocol.json](../../configs/v3_protocol.json), status `prespecified_before_anli_model_predictions` |
| Code | [decision_study/v3/](../../decision_study/v3/), entry point [scripts/run_v3.sh](../../scripts/run_v3.sh) |
| Result archive | `records/bundles/v3-return-20261103-232529-a8d0dc672d83.zip` under `<evidence-root>`, SHA-256 `a8d0dc672d83c3edcb85d005e66fa4b3d000132729f98f0beaab6865dfc57a9e` |

## Results

### Direct models

Accuracy is the share of correct three-way ANLI labels.

| Model | Correct / 3,200 | Accuracy | R1 (1,000) | R2 (1,000) | R3 (1,200) |
|---|---:|---:|---:|---:|---:|
| StartLux-4B | 2,374 | 74.188% | 82.60% | 72.70% | 68.42% |
| Qwen3.5-4B | 1,773 | 55.406% | 64.80% | 53.90% | 48.83% |
| Qwen3.5-9B | 2,119 | 66.219% | 73.10% | 65.10% | 61.42% |

Qwen3.5-9B scored 10.813 pp above Qwen3.5-4B and 7.969 pp below StartLux-4B.

![Holdout accuracy of the three direct models and of three policies with the Qwen3.5-9B fallback](accuracy.png)

### All frozen policies

StartLux-4B is the front model in every row, and every policy targets at most 10% deferral on
validation. Holdout deferral follows from the frozen thresholds; no test-time top-k or threshold change
was made to equalize budgets. Rescues and harms are counted against direct StartLux-4B.

| Fallback | Policy | Correct | Accuracy | Deferrals | Deferral rate | Rescued | Harmed | Net correct change |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Qwen3.5-4B | confidence | 2,229 | 69.656% | 743 | 23.219% | 98 | 243 | −145 |
| Qwen3.5-4B | class_conditional | 2,273 | 71.031% | 766 | 23.938% | 94 | 195 | −101 |
| Qwen3.5-4B | fixed_gain | 2,374 | 74.188% | 29 | 0.906% | 0 | 0 | 0 |
| Qwen3.5-4B | positive_gain | 2,374 | 74.188% | 0 | 0% | 0 | 0 | 0 |
| Qwen3.5-9B | confidence | 2,355 | 73.594% | 743 | 23.219% | 147 | 166 | −19 |
| Qwen3.5-9B | class_conditional | 2,381 | 74.406% | 766 | 23.938% | 164 | 157 | +7 |
| Qwen3.5-9B | fixed_gain | 2,374 | 74.188% | 19 | 0.594% | 0 | 0 | 0 |
| Qwen3.5-9B | positive_gain (primary candidate) | 2,374 | 74.188% | 0 | 0% | 0 | 0 | 0 |

The only pre-specified primary comparison is `positive_gain` − `confidence` with the Qwen3.5-9B
fallback. Recomputing the pooled question-weighted difference with 2,000 paired premise-cluster
replicates (seed 6998) reproduced +0.59375 pp and the interval [−0.527672, +1.674124] pp exactly. Both
`positive_gain` policies had no candidate with a positive score on validation and froze `mode=none`,
and every fitted gain score on the calibration, validation and holdout sets was negative. The
`positive_gain` policy's +19 correct answers relative to `confidence` come from avoiding confidence's
net harm, and it added no correct answer relative to direct StartLux-4B.

### Validation budgets on the test set

| Model | Calibration (1,800) | Validation (900) | Holdout (3,200) |
|---|---:|---:|---:|
| StartLux-4B | 91.444% | 90.556% | 74.188% |
| Qwen3.5-4B | 79.611% | 78.333% | 55.406% |
| Qwen3.5-9B | 85.056% | 83.111% | 66.219% |

Calibration and validation come from premise-isolated official train data and the holdout from official
test, so this table compares different item sets. StartLux-4B's median maximum probability fell from
0.9520 on validation to 0.8131 on the holdout and its mean from 0.8824 to 0.7777, while the median input
(state) length moved from 397 to 402 characters. The same `confidence` threshold turned 90/900 = 10%
deferral on validation into 743/3,200 = 23.219% on the holdout, and `class_conditional` reached
23.938%.

![Validation and holdout deferral rates of the four policies with the Qwen3.5-9B fallback, and the primary interval](routing_budget_and_primary.png)

### Complementarity

| Fallback | Both correct | Both wrong | Front correct, fallback wrong | Front wrong, fallback correct | Label-oracle union accuracy |
|---|---:|---:|---:|---:|---:|
| Qwen3.5-4B | 1,567 | 620 | 807 | 206 | 80.625% |
| Qwen3.5-9B | 1,830 | 537 | 544 | 289 | 83.219% |

With Qwen3.5-9B, 289 questions offered a chance to rescue a front-model error and 544 would have turned
a correct front answer wrong. The oracle column picks the correct model after the fact using gold
labels.

### Run record

1. The run log records an L40S with 46,068 MiB, driver 580.126.09, vLLM 0.31.0 and BF16. The bundle
   contains no GPU UUID and no Slurm MaxRSS, so it cannot show the host RAM peak or whether an
   allocation is still active.
2. Qwen3.5-9B at revision `c202236235762e1c871ad0ccb60c8ee5ba337b9a` loaded twice and completed both
   collection phases. The engine reported 16.8 GiB for model loading; that figure covers the loading
   stage, and total runtime memory also includes the KV cache and activations. The model ran alone with
   memory fraction 0.8, and co-residency with the front model was not verified.
3. Initialization to final export took about 71 min 55 s (14:13:34 to 15:25:29 PST), covering
   preflight, model loading, smoke checks, collection and evaluation. The 21 logs show no OOM and no
   ERROR before shutdown, and the `EngineDeadError` entries in four engine logs all occur after the
   deliberate shutdown. All six budget sessions closed normally, and the last service stopped before
   the first label access.
4. StartLux-4B's health metadata reports `prefix_cache` as true, while the launch command and both
   engine start-up logs disable prefix caching. The inconsistency is kept as recorded and was checked
   against the actual launch configuration, so the report cannot claim that every reported field
   agrees; the original health response was not rewritten.
5. Mean serial latency per request was about 38.64 ms for StartLux-4B, 129.71 ms for Qwen3.5-4B and
   267.99 ms for Qwen3.5-9B, with one request in flight at a time. These values describe serial
   collection and say nothing about concurrent throughput, SLO goodput or co-resident cascade
   performance.
6. Refitting the freeze locally with NumPy 2.5.4 gave 65 floating-point differences, the largest
   8.88e−16, while every validation metric and every fit and holdout routing decision matched. The
   original freeze and its hash are kept, and the statistics use the original frozen parameters.
7. The independent statistics script imports none of the project's scoring, routing or storage
   functions. It recomputed the three models, eight policies, all rounds, the complementarity table and
   the primary bootstrap and matched the original evaluation exactly.

## Interpretation and limits

1. The primary interval includes zero, so the result shows neither an improvement of `positive_gain`
   over `confidence` nor equivalence of the two. The comparison concerns two pre-frozen policies that
   could run online, evaluated offline. The report does not present it as a fair cost comparison at
   equal test-time compute, and the system overhead of running the cascade was not measured.
2. Zero deferral describes the frozen policy's decisions in offline replay. It does not show that the
   policy identified the cases a fallback could rescue, and the fallbacks did use GPU time, because
   both Qwen models' outputs were collected in full for the comparison.
3. The +7 net correct change of `class_conditional` with Qwen3.5-9B is secondary and descriptive, and
   it does not replace the primary conclusion.
4. The direct-model differences hold for this frozen task, prompt and no-thinking configuration and
   give no general ranking of model capability.
5. Confidence routing deferred 23.219% of the test items after 10% on validation, so the nominal
   validation budget gave no guarantee of the actual test deferral. Because the calibration and
   validation items and the holdout items are different sets, the accuracy gaps measure no degradation
   on the same questions and point to no identified cause. Similar median lengths do not exclude
   semantic, class, sampling or training-exposure differences.
6. Complementarity exists, with 289 questions a Qwen3.5-9B deferral could rescue and 544 it would harm.
   The label oracle picks the correct model after the fact using gold labels. It gives an upper bound
   that cannot be deployed, and it does not show that the current features can identify these
   questions. The supported conclusion covers the low-capacity gain fit with fixed features, which
   produced no positive-gain deferral; the report does not extend it to routing in general.
7. ANLI had not been used in the project before, and the study makes no claim that the models never
   saw it in pretraining.
8. No co-resident Qwen3.5-9B cascade was served, so the study reports no steady-state goodput for one.
   The serial latencies of the two models cannot be added into a same-GPU cascade speed, and the
   measured speed of the Study 2 (V2) gain cascade does not transfer to these policies.
9. The files and programs recorded the order of events (freeze before holdout collection, label access
   before evaluation), which does not amount to technical proof of isolation from outside human access.
10. The ANLI test has now been viewed, and selecting features or thresholds on it cannot support new
    confirmatory gains. The report names budget drift and the identification of complementary cases as
    candidate questions with evidence behind them, each needing its own protocol and evaluation data
    not used to choose methods.
11. The report draws three threads from Studies 1 to 3 (V1 to V3) for the course report. A larger
    fallback was not necessarily stronger on the target task, allowing no deferral avoided forced use of
    a weak fallback, and a validation threshold's actual budget moved with the data. The report asks
    that the last two be stated with their own observations and uncertainty and that zero deferral not
    be presented as a generally optimal strategy.

## Files

| File | Content |
|---|---|
| `README.md` | This summary |
| [chart_data.json](chart_data.json) | Bar values of the accuracy figure in percent (three direct models and the `confidence`, `class_conditional` and `positive_gain` policies with Qwen3.5-9B), validation and holdout deferral percentages of the four policies with Qwen3.5-9B, and the primary difference as a proportion with its interval, 2,854 clusters (one spanning rounds, sizes 1 to 3), 3,200 questions, 2,000 replicates and seed 6998 |
| [accuracy.png](accuracy.png), [accuracy.pdf](accuracy.pdf) | Holdout accuracy of the direct models and of the policies with the Qwen3.5-9B fallback |
| [routing_budget_and_primary.png](routing_budget_and_primary.png), [routing_budget_and_primary.pdf](routing_budget_and_primary.pdf) | Validation and holdout deferral rate per policy with Qwen3.5-9B, and the primary interval |
| [SHA256.json](SHA256.json) | SHA-256 of the source bundle, of the report files and of the audit scripts, receipts, CSV files and bootstrap draws under `.validation/v3-complete-2026-11-03-152529/`, which are kept outside Git, with status `complete_independently_verified`. It also lists `RESULTS_ZH.md`, the original report text preserved at tag `course-submission-2026-11-22`. |

## Provenance

1. The accepted archive is indexed in [records/BUNDLE_INDEX.json](../../records/BUNDLE_INDEX.json) as
   `v3-complete-20261103-232529` (818 verified files, verified state `complete_independently_verified`,
   17,700 formal predictions, 1,080 smoke calls, primary difference 0.59375 pp).
   [docs/REPRODUCIBILITY.md](../../docs/REPRODUCIBILITY.md), section 6, lists it as the Study 3 bundle.
2. The ZIP has 14,454,072 bytes and 819 safe, unique members, and the sizes and SHA-256 values of all
   818 manifest files matched. The 17,700 formal predictions sit in 708 shards, and request IDs are
   unique across all 18,780 calls.
3. For all six jobs the audit re-parsed the raw responses and checked each row's task, input, revision
   and configuration, token coverage without truncation, shard hashes, smoke records and completion
   receipts. The smoke checks repeat collection with the same model; for the Qwen models they compare
   predicted labels only, because those models return no probability vector. The smoke checks are no
   independent reference for model correctness.
4. The four prepared data files are byte-identical to the release, and the 25 new release files and 22
   dependencies passed their identity checks. 91 index-protected reports, audits and V3 preparation
   files and the historical archives were unchanged.
5. The recorded sequence is last fit completion at 22:47:45 UTC, policy freeze at 22:47:59, last
   holdout completion at 23:24:57, first label access at 23:25:24, and evaluation and export at
   23:25:29.
6. [records/releases/v3-anli-2026-11-03.json](../../records/releases/v3-anli-2026-11-03.json) records
   the release `decision-study-v3-anli-2026-11-03` (25 new files, 22 required existing files, data
   manifest hash and protocol file SHA-256) as it stood before any GPU execution, and
   [records/repo-adoption-2026-11-03.json](../../records/repo-adoption-2026-11-03.json) records its
   verification.
7. The audits are outside Git in `.validation/v3-complete-2026-11-03-152529/`: the archive and release
   audit, the identity and freeze-refit audit, the independent statistics audit, the runtime log audit,
   the direct, policy and per-split CSV files, the primary bootstrap draws, a snapshot of the protected
   files, the audit scripts and the figure script, all pinned in [SHA256.json](SHA256.json). The saved
   `evaluation.json` and `policy_freeze.json` are in the archive, extracted under
   `results/returned-v3-2026-11-03-152529/` of `<evidence-root>`.
8. The Decision Lab evidence [study.json](../decision-lab-2026-11-04/study.json) was built from the same
   bundle and reproduces the policy table, the per-round accuracies and the primary interval; its
   acceptance is [records/lab-2026-11-04.json](../../records/lab-2026-11-04.json).
9. [docs/RESULTS_MAP.md](../../docs/RESULTS_MAP.md) maps this report to the paper's Table 7 test columns
   and, together with the Lab evidence, to Table 5 and Figures 2 and 4.
10. The original report, preserved at tag `course-submission-2026-11-22`:
    https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/reports/v3-complete-2026-11-03/RESULTS_ZH.md
