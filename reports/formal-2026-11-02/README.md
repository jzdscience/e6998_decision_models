# Study 1 (V1): direct predictions, frozen risk gates and cascades (accepted 2026-11-02)

Study 1 compared three frozen 4B models on two classification tasks: CLINC150 banking intent
classification (15 banking intents plus out-of-scope, OOS; 16 classes) and SQuAD 2.0 answerability
on the Study 1 test split (S1), where the model decides whether the given passage answers the
question. SQuAD accuracy in this report measures that binary decision, and no extractive-QA EM/F1 is
reported. Kev-4B and StartLux-4B (StartLux-Decision-v1.1-4B-Instant) return a full label
distribution, and Qwen3.5-4B returns one label through a JSON schema. The decision models'
probabilities were used as released and with an extra scalar temperature fitted on calibration data,
and a confidence threshold (gate) was chosen on validation data for each of the two conditions;
temperatures and gates were frozen before any test prediction. A cascade accepts the decision
model's label at or above the gate and otherwise uses the Qwen3.5-4B prediction collected for the
same input, so the cascades here are offline combinations of real predictions. The run produced 15,950 formal
predictions (Kev-4B 6,250, StartLux-4B 6,250, Qwen3.5-4B 3,450) on 6,378 prepared inputs. Every
prediction succeeded on the first request, with no terminal error and no retry.

StartLux-4B had the highest direct accuracy on both main test sets, 93.50% on CLINC (561/600, 95% CI
91.50–95.17%) and 91.25% on SQuAD (1,825/2,000, 88.64–93.35%). Its paired advantage over Qwen3.5-4B
was +5.50 percentage points (pp) on CLINC (95% CI +3.67 to +7.33) and +5.25 pp on SQuAD (+3.59 to
+6.82). At its frozen gate StartLux-4B accepted 99.83% of CLINC test inputs (95% CI 99.50–100.00%)
and 93.75% of SQuAD test inputs (92.35–94.93%); the error rate among accepted inputs was 6.34% and
6.29%, above the 5% target met on validation. Sending StartLux-4B's remaining 125 SQuAD inputs to
Qwen3.5-4B added 5 correct answers out of 2,000 (+0.25 pp, paired 95% CI −0.293 to +0.825). This
bundle contains no serving measurement; latency and throughput come from the separate
[closed-loop serving benchmark](../benchmark-2026-11-02/README.md).

## Design

| Item | Setting |
|---|---|
| Tasks | CLINC150 banking + OOS (16 classes); SQuAD 2.0 answerability (`answerable` / `unanswerable`) |
| Data roles (CLINC / SQuAD) | Calibration 400 / 1,000, used only to fit the temperature; validation 400 / 1,000, used only to select the gate; main test 600 / 2,000; extra stress OOS inputs 850 / 0; development 64 / 64, excluded from formal results |
| CLINC splits | Calibration 20 per intent (300) + 100 official `oos_train`; validation 300 + 100 `oos_val`; main test 30 per intent (450) + 150 `oos_test`; the stress workload is the 450 main-test banking inputs plus the remaining 850 `oos_test` inputs (1,300 inputs, 65.38% OOS) |
| SQuAD splits | Calibration and validation take 500 questions per class from article-disjoint pools of training titles (176 and 178 titles); test takes 1,000 per class from official dev-v2.0 and covers 35 articles. Inputs were deduplicated and label-conflicting groups removed (130,183 train and 11,852 dev questions retained) |
| Models | Kev-4B (`jaredpalmer/kev-4b`), StartLux-4B (`startlux-models/StartLux-Decision-v1.1-4B-Instant`), Qwen3.5-4B (`Qwen/Qwen3.5-4B`); revisions pinned in [runtime_defaults.json](../../configs/runtime_defaults.json) and listed in [REPRODUCIBILITY.md](../../docs/REPRODUCIBILITY.md) section 4 |
| Predictions | Kev-4B and StartLux-4B: 6,250 each (1,400 calibration, 1,400 validation, 2,600 test, 850 stress); Qwen3.5-4B: 3,450 (test and stress only) |
| Probability conditions | `released`: published probabilities, which already include each model's own temperature (Kev-4B 2.406050072164233, StartLux-4B 1.1103); `refitted`: one additional scalar temperature T in [0.05, 20], fitted by minimising calibration NLL with T = 1 as a candidate |
| Gate | Selected separately per model, task and condition on validation: sort valid confidences, move across whole tied-score groups and take the largest accepted set with empirical error ≤ 5% and at least 50 accepted inputs; freeze `accept_none` if no set qualifies (this did not occur). The threshold stays fixed at test even when the target is missed |
| Cascade | Accept the local label if the output is valid and confidence ≥ threshold; otherwise use the saved Qwen3.5-4B prediction. Invalid local outputs would be mandatory deferrals; none occurred |
| Matched controls | At the gate's exact deferral count: random routing (100 draws, seed 6998, plus the exact expectation) and a hindsight oracle that fills the quota in order of gain = 1[Qwen correct] − 1[local correct] |
| Metrics | Accuracy (failures count as wrong) and macro-F1; coverage; selective risk (errors among accepted inputs); cascade accuracy; for Kev-4B and StartLux-4B also NLL, Brier (squared error summed over classes, averaged over inputs) and ECE (15 equal-width top-label bins) |
| Primary endpoint | Test local coverage at the frozen gate. [docs/RESULTS_MAP.md](../../docs/RESULTS_MAP.md) lists [analysis/metrics.json](analysis/metrics.json) as the source of the paper's Table 3 (primary endpoint) |
| Uncertainty | 95% paired percentile bootstrap, 2,000 replicates, seed 6998; CLINC resampled within each gold class, SQuAD by its 35 article clusters. Intervals condition on the frozen models, temperatures and gates and are not corrected for multiple comparisons |
| Hardware and runtime | A Slurm GPU node with one NVIDIA L40S (48 GB); host RAM was raised to 100 GB on 2026-11-01, before the StartLux-4B and Qwen3.5-4B runs; BF16; StartLux-4B and Qwen3.5-4B in vLLM 0.31.0 with a 0.40 GPU memory share; Kev-4B on its official PyTorch server; one model resident at a time; 8,192-token limit without truncation; prediction concurrency 1, 120 s timeout, at most 2 attempts ([runtime.md](../../docs/runtime.md)) |
| Protocol | [data_protocol.md](../../docs/data_protocol.md) (seed `6998-solo-v1`), [metrics.md](../../docs/metrics.md), [runtime.md](../../docs/runtime.md) |
| Code | V1 pipeline in [decision_study/](../../decision_study/); the `analysis_source_hash` in metrics.json equals the SHA-256 of [analysis.py](../../decision_study/analysis.py) (`4f011a1e…`) |
| Result archive | `records/bundles/formal-experiment-20261102-181054-be748917f2f2.zip` under `<evidence-root>` (outside Git), SHA-256 `be748917f2f2184e3a7d3468b4fa222e7d1b77c0abbba863fce64f395c1840e7`, 768 manifest files |

## Results

### Direct predictions on the main test sets

| Test set | Model | Correct / total | Accuracy | 95% CI | Macro-F1 |
|---|---|---:|---:|---:|---:|
| CLINC | Kev-4B | 465 / 600 | 77.50% | 75.00–80.17% | 0.7651 |
| CLINC | StartLux-4B | 561 / 600 | 93.50% | 91.50–95.17% | 0.9327 |
| CLINC | Qwen3.5-4B | 528 / 600 | 88.00% | 85.67–90.17% | 0.8714 |
| SQuAD | Kev-4B | 1,627 / 2,000 | 81.35% | 78.38–84.18% | 0.8115 |
| SQuAD | StartLux-4B | 1,825 / 2,000 | 91.25% | 88.64–93.35% | 0.9122 |
| SQuAD | Qwen3.5-4B | 1,720 / 2,000 | 86.00% | 83.32–88.40% | 0.8600 |

The original report compares models through paired difference intervals and draws no conclusion
from overlap of the marginal intervals above.

| Paired difference | CLINC | SQuAD |
|---|---:|---:|
| StartLux-4B − Qwen3.5-4B | +5.50 pp (+3.67 to +7.33) | +5.25 pp (+3.59 to +6.82) |
| Kev-4B − Qwen3.5-4B | −10.50 pp (−13.33 to −7.50) | −4.65 pp (−6.75 to −2.63) |

All three models recalled 148 of the 150 OOS test queries (98.67%). Kev-4B, StartLux-4B and
Qwen3.5-4B labelled 117, 20 and 36 banking requests as OOS, and their accuracy on the same 450
banking requests was 70.44%, 91.78% and 84.44%, so most of the CLINC gap comes from banking intents.

| Test set | Front model | Both correct | Front model only | Qwen3.5-4B only | Both wrong |
|---|---|---:|---:|---:|---:|
| CLINC | Kev-4B | 447 | 18 | 81 | 54 |
| CLINC | StartLux-4B | 524 | 37 | 4 | 35 |
| SQuAD | Kev-4B | 1,530 | 97 | 190 | 183 |
| SQuAD | StartLux-4B | 1,654 | 171 | 66 | 109 |

![CLINC direct accuracy with 95% bootstrap intervals and complementarity with Qwen3.5-4B](figures/clinc_accuracy_complementarity.png)

![SQuAD direct accuracy with 95% article-cluster bootstrap intervals and complementarity with Qwen3.5-4B](figures/squad_accuracy_complementarity.png)

### Frozen gates, coverage and selective risk (primary endpoint)

Coverage is the share of test inputs that the front model accepted. Selective risk is the error rate
among accepted inputs only; the cascade's accuracy on all inputs is a separate column. Both probability
conditions selected their thresholds on validation data, and the thresholds were frozen.

| Task / front model | Condition | Threshold | Validation accepted | Validation errors (risk) |
|---|---|---:|---:|---:|
| CLINC / Kev-4B | released | 0.7370 | 262 / 400 | 13 (4.96%) |
| CLINC / Kev-4B | refitted | 0.8108 | 262 / 400 | 13 (4.96%) |
| CLINC / StartLux-4B | released | 0.3509 | 400 / 400 | 5 (1.25%) |
| CLINC / StartLux-4B | refitted | 0.3699 | 400 / 400 | 5 (1.25%) |
| SQuAD / Kev-4B | released | 0.9472 | 367 / 1,000 | 18 (4.90%) |
| SQuAD / Kev-4B | refitted | 0.9029 | 367 / 1,000 | 18 (4.90%) |
| SQuAD / StartLux-4B | released | 0.6500 | 947 / 1,000 | 45 (4.75%) |
| SQuAD / StartLux-4B | refitted | 0.6561 | 947 / 1,000 | 45 (4.75%) |

On the main test sets the two conditions gave identical results except for Kev-4B on CLINC.

| Test set / front model | Condition | Accepted (coverage, 95% CI) | Accepted errors (risk, 95% CI) | Deferred to Qwen3.5-4B | Cascade accuracy | Net change vs front model |
|---|---|---:|---:|---:|---:|---:|
| CLINC / Kev-4B | released | 390/600 (65.00%, 62.17–67.83%) | 26/390 (6.67%, 4.58–8.79%) | 210 | 86.17% | +52 (rescued 67, harmed 15) |
| CLINC / Kev-4B | refitted | 385/600 (64.17%, 61.17–67.00%) | 29/385 (7.53%, 5.29–9.70%) | 215 | 85.67% | +49 (65, 16) |
| CLINC / StartLux-4B | both | 599/600 (99.83%, 99.50–100.00%) | 38/599 (6.34%, 4.67–8.18%) | 1 | 93.50% | 0 (0, 0) |
| SQuAD / Kev-4B | both | 708/2,000 (35.40%, 31.72–39.08%) | 31/708 (4.38%, 2.57–6.67%) | 1,292 | 85.85% | +90 (184, 94) |
| SQuAD / StartLux-4B | both | 1,875/2,000 (93.75%, 92.35–94.93%) | 118/1,875 (6.29%, 4.54–8.51%) | 125 | 91.50% | +5 (29, 24) |

A rescue is an input that the front model got wrong, that was deferred, and that Qwen3.5-4B got
right. A harm is an input that the front model got right and that received a wrong Qwen3.5-4B label
after deferral.

1. On CLINC the released Kev-4B cascade was 8.67 pp above Kev-4B and 1.83 pp below Qwen3.5-4B
   (paired 95% CI −3.17 to −0.67). On SQuAD it was 4.50 pp above Kev-4B and differed from Qwen3.5-4B
   by −0.15 pp (95% CI −0.512 to +0.151). The Kev-4B cascades improved on Kev-4B without exceeding
   direct Qwen3.5-4B.
2. The StartLux-4B cascade on CLINC deferred one input, which both models got wrong, so accuracy did
   not change. On SQuAD it added 5 correct answers (+0.25 pp, paired 95% CI −0.293 to +0.825 pp),
   which does not establish an improvement over direct StartLux-4B. The StartLux-4B cascades gained
   little.
3. On the main test sets the accepted risk exceeded 5% for both CLINC front models and for
   StartLux-4B on SQuAD. Kev-4B on SQuAD had a point estimate of 4.38% with a risk interval of
   2.57–6.67%, which still does not support a claim that future risk stays below 5%. StartLux-4B on
   CLINC accepted all 400 validation inputs with 5 errors and then reached 6.34% accepted risk on
   test. The 5% limit held as an empirical constraint on validation data only.

![CLINC reliability diagrams and risk–coverage curves with the frozen gates and the 5% line](figures/clinc_calibration_risk.png)

![SQuAD reliability diagrams and risk–coverage curves with the frozen gates and the 5% line](figures/squad_calibration_risk.png)

### Matched-quota routing controls

Random routing and the oracle defer exactly as many inputs as the frozen gate; no run failure forced
a deferral. The oracle orders deferrals by the gold-dependent gain and is a hindsight upper bound
that cannot be deployed. The random column below is the exact expectation; the bundle's
`summary.csv` reports the mean of 100 random draws, which differs slightly by Monte Carlo variation.

| Test set / condition | Deferred | Random routing, expected accuracy | Frozen confidence routing | Oracle at the same quota |
|---|---:|---:|---:|---:|
| CLINC / Kev-4B released | 210 | 81.18% | 86.17% | 91.00% |
| CLINC / Kev-4B refitted | 215 | 81.26% | 85.67% | 91.00% |
| CLINC / StartLux-4B | 1 | 93.49% | 93.50% | 93.67% |
| SQuAD / Kev-4B | 1,292 | 84.35% | 85.85% | 90.85% |
| SQuAD / StartLux-4B | 125 | 90.92% | 91.50% | 94.55% |

At these fixed quotas confidence routing exceeded the expected accuracy of random routing and
remained some distance below the oracle. This comparison does not show a gain over the best direct
model or a lower execution cost, because every cascade input runs the front model first and each
deferred input also runs Qwen3.5-4B.

![CLINC cascade accuracy against the fraction deferred, with random and oracle references](figures/clinc_routing.png)

![SQuAD cascade accuracy against the fraction deferred, with random and oracle references](figures/squad_routing.png)

### Probability quality and temperature refitting

Only Kev-4B and StartLux-4B return complete probability vectors. Qwen3.5-4B returns a label only, so
its NLL, Brier score and ECE cannot be computed from these results. All values are on the main test
sets, all 600 or 2,000 distributions were valid, and lower is better.

| Task / model | Fitted temperature | NLL released → refitted | Brier released → refitted | ECE released → refitted |
|---|---:|---:|---:|---:|
| CLINC / Kev-4B | 0.8306 | 0.6188 → 0.6271 | 0.3050 → 0.3125 | 0.0577 → 0.0556 |
| CLINC / StartLux-4B | 0.8309 | 0.2455 → 0.2597 | 0.1041 → 0.1048 | 0.0265 → 0.0248 |
| SQuAD / Kev-4B | 1.2949 | 0.4315 → 0.4223 | 0.2741 → 0.2707 | 0.0417 → 0.0214 |
| SQuAD / StartLux-4B | 0.9584 | 0.2161 → 0.2166 | 0.1276 → 0.1278 | 0.0133 → 0.0157 |

1. StartLux-4B's released NLL, Brier score and ECE were all lower than Kev-4B's on both tasks, by a
   clear margin.
2. Refitting improved all three metrics for Kev-4B on SQuAD. On CLINC it lowered ECE slightly for
   both models while NLL and Brier rose, and for StartLux-4B on SQuAD all three became slightly
   worse. A lower ECE alone therefore does not show that probability quality improved. The analysis
   gives no intervals for these metrics and computes no ICI, so small differences are descriptive.
3. SQuAD is binary and a scalar temperature preserves the confidence ranking, so both front models
   accepted exactly the same SQuAD inputs under both conditions. StartLux-4B's CLINC accepted set was
   also unchanged. For Kev-4B on CLINC, 11 inputs changed acceptance state, 5 fewer inputs were
   accepted and the cascade had 3 fewer correct answers. Refitting therefore did not automatically
   improve routing, and temperatures and thresholds may not be reselected after seeing these test
   results to repair it.

![CLINC NLL, Brier and ECE for released and refitted probabilities](figures/clinc_probability_quality.png)

![SQuAD NLL, Brier and ECE for released and refitted probabilities](figures/squad_probability_quality.png)

### CLINC stress workload and OOS prevalence

The main CLINC workload has 450 banking requests and 150 OOS queries (25% OOS). The stress workload
reuses the same 450 banking requests and adds 850 stress OOS queries (1,300 inputs, 65.38% OOS). The
two workloads overlap, so their evidence does not add up as two independent test sets, and they
differ in both OOS share and OOS composition.

| CLINC metric | Main test | Stress | Stress − main (paired 95% CI) |
|---|---:|---:|---:|
| Kev-4B direct accuracy | 77.50% | 89.62% | +12.12 pp (10.69 to 13.56) |
| StartLux-4B direct accuracy | 93.50% | 96.62% | +3.12 pp (2.01 to 4.21) |
| Qwen3.5-4B direct accuracy | 88.00% | 94.08% | +6.08 pp (4.79 to 7.45) |
| Kev-4B released coverage / risk | 65.00% / 6.67% | 82.62% / 2.51% | |
| StartLux-4B released coverage / risk | 99.83% / 6.34% | 99.92% / 3.31% | |

The banking subset and its predictions are identical in the two workloads. The higher stress
figures come from the additional OOS queries, which are easy to recognise and shift aggregate
accuracy, coverage and accepted risk; they do not show stronger models. Kev-4B's macro-F1 moved
only from 0.7651 to 0.7790 while its direct accuracy rose by 12.12 pp, so aggregate accuracy alone
hides its weakness on banking intents. The stress-change intervals share the banking draws between
the two workloads in every bootstrap replicate, which preserves the overlap. The prevalence figure
reweights one fixed pool (450 banking and all 1,000 OOS test inputs) to show sensitivity to OOS share
at fixed per-condition performance; it does not prove a purely causal prevalence effect in real
deployment.

![CLINC accuracy and local coverage as OOS prevalence is reweighted over a fixed pool](figures/clinc_prevalence.png)

### Error examples

The bundle's `error_cases.jsonl` holds at most 30 cases per task, drawn deterministically by model,
complementarity category and OOS bucket. It illustrates error mechanisms, and the number of cases in
a bucket does not estimate how often an error occurs.

1. CLINC `make 1234 the pin on my savings account` has the label `pin_change`. Kev-4B predicted `oos`
   with a refitted confidence of about 0.885, the gate accepted it, and Qwen3.5-4B's correct answer
   never reached the final decision. A fallback that could correct an error helps only if routing
   sends that input to it.
2. `look up the current auto loan rate at chase bank` carries the frozen label `oos`, while
   StartLux-4B and Qwen3.5-4B both predicted `interest_rate`, StartLux-4B with a refitted confidence
   of about 0.996. The case points to tension between the source data's intent boundaries and natural
   language similarity. The analysis keeps the original label and does not declare a label error.
3. Some SQuAD failures involve combined roles, negation or a changed question premise. In one case
   the passage names an Attorney General and an Obama campaign advisor separately, the question merges
   the two identities, and both Kev-4B and Qwen3.5-4B predicted `answerable`. When both models follow
   the same semantic cue, the fallback does not necessarily correct the front model.

### Recorded replay of four test cases

On 2026-11-02 the existing `decision_study demo` command replayed four main-test cases from the saved
StartLux-4B and Qwen3.5-4B predictions and rebuilt each route with the frozen refitted temperature
and gate. The replay runs no model and measures no inference time. The four cases were picked by
known outcome category to illustrate behaviour and failure modes, so they cannot estimate accuracy,
rescue gains or error frequencies. Gold is the dataset label, without new manual adjudication.

| Case | Sample ID and input | Gold | StartLux-4B | Qwen3.5-4B (recorded) | Refitted confidence / gate | Route | Final label |
|---|---|---|---|---|---:|---|---|
| Local answer kept | `clinc:test:2921:2740289483263792`, "how can i unfreeze my bank account" | `account_blocked` | `account_blocked` | `freeze_account` | 0.980706 / 0.369877 | Accept local | `account_blocked` (correct) |
| Qwen3.5-4B rescues a local error | `squad:5a836496e60761001a2eb65a`, "What direction do cilia usually swim?" | `unanswerable` | `answerable` | `unanswerable` | 0.529333 / 0.656121 | Defer | `unanswerable` (correct) |
| Deferral causes an error | `squad:5acff4b177cf76001a686616`, "Nobody has generalized the meaning of the word imperialism down to general-purpose what?" | `unanswerable` | `unanswerable` | `answerable` | 0.642751 / 0.656121 | Defer | `answerable` (wrong) |
| Confident error accepted | `squad:56de11154396321400ee25aa`, "What were the origins of the Raouliii family?" | `answerable` | `unanswerable` | `answerable` | 0.949628 / 0.656121 | Accept local | `unanswerable` (wrong) |

The Qwen3.5-4B column comes from the formal baseline record. The two locally accepted cases return
`fallback: null` and made no extra Qwen3.5-4B call. Confidence is the temperature-adjusted maximum
class probability and does not guarantee that a case is correct. All four commands exited normally
in the mode `RECORDED REPLAY — no model inference executed`, and their acceptance or deferral,
per-stage labels and final labels matched the saved formal records. The replay removes the final
`latency_ms`; timing fields inside nested predictions come from collection and are neither replay
latency nor cascade latency. Cases were taken only from the main test sets. Within each behaviour
category the candidates were sorted by `SHA256("6998-formal-demo-v1:" + sample_id)` and the first was
taken, with the first category restricted to CLINC and the fourth requiring confidence ≥ 0.9. The
frozen source, temperatures, thresholds and formal predictions were not modified, and the 769 files
of the returned result directory had identical hashes before and after the four runs.

Each case is replayed with Python 3.11–3.13 and NumPy, for example:

```bash
python3 -m decision_study demo \
  --output-dir reports/formal-2026-11-02/demo-input \
  --models startlux \
  --sample-id "squad:5a836496e60761001a2eb65a"
```

The CLI takes a lock in its output directory, so `demo-input/` is a disposable copy that holds only
the data, the StartLux-4B and Qwen3.5-4B predictions and the StartLux-4B calibration from the formal
bundle. `demo-input/` and the four verified responses in `demo-replays/` (with
`selection-and-verification.json`) are excluded from Git by `.gitignore`; [SHA256.json](SHA256.json)
records the hashes of the responses.

## Interpretation and limits

1. Under the frozen data, prompts and runtime configuration, StartLux-4B had the highest direct
   accuracy. Qwen3.5-4B was clearly better than Kev-4B, but as StartLux-4B's fallback it added only
   a small point gain, and there is no reliable evidence of an accuracy improvement.
2. Front-model confidence chose better deferrals than random routing at the same deferral count. The
   threshold selected for 5% risk on validation did not transfer to the test sets in general, and the
   effect of temperature refitting on probability metrics differed by task and model.
3. Kev-4B labelled 117 banking requests as OOS, against 20 for StartLux-4B and 36 for Qwen3.5-4B,
   so its high OOS recall does not indicate classification ability close to the other two models.
4. The 5% target is an empirical validation constraint and gives no guarantee about test or future
   risk.
5. This bundle has no end-to-end benchmark, so it cannot support claims that a cascade is faster,
   uses less GPU memory or costs less. The [serving benchmark](../benchmark-2026-11-02/README.md)
   measured that separately.
6. The stress workload shares its 450 banking requests with the main test and changes both OOS share
   and OOS composition, so it is neither an independent replication nor a pure prevalence
   intervention.
7. The error-case file and the four replays were selected by category with knowledge of the
   outcomes. They explain mechanisms and do not estimate frequencies.
8. The conclusions apply to the frozen tasks, prompts, model versions and sampled data. How much the
   models saw of the public CLINC and SQuAD training and development data upstream is not fully
   known; CLINC was part of some models' development evaluation, and undisclosed SQuAD or Qwen3.5-4B
   exposure cannot be assumed absent. The project verified its own splits, the SQuAD article
   isolation and the fitting sources of temperatures and thresholds, which cannot prove that
   pretraining never saw the data.
9. The bootstrap conditions on the selected models, temperatures and thresholds. It excludes
   variation from retraining or reselecting thresholds and is not corrected for multiple comparisons.
10. Kev-4B's server serialises each probability to four decimals. The adapter checks that precision
    and restores unit mass, and probability metrics, confidence, temperature fitting and the replay
    all use the reconstructed distribution; precision lost on the wire cannot be recovered.
11. The independent re-check used the archived temperatures and thresholds; it neither refitted them
    nor adjusted any threshold on test data.

## Files

| File | Content |
|---|---|
| [README.md](README.md) | This summary |
| [analysis/metrics.json](analysis/metrics.json) | Complete machine-readable analysis, a byte-identical copy of `analysis/metrics.json` in the formal bundle (SHA-256 `a6922bee…`). For each workload (CLINC main, CLINC stress, SQuAD main) it holds direct metrics with confusion matrices, per-class scores and attempt counts; probability metrics with 15-bin reliability data; routes with the frozen gates, matched random and oracle controls; complementarity counts; and bootstrap intervals with paired differences. It also holds the CLINC stress-minus-main intervals and the protocol settings. Source of the paper's Table 3 |
| [SHA256.json](SHA256.json) | SHA-256 snapshot of the report and verification artifacts, with the archive SHA-256; paths are relative to the original project root. It also lists the original Chinese reports (`RESULTS_ZH.md`, `DEMO_REPLAY_ZH.md`), preserved at tag `course-submission-2026-11-22`, the replay responses in `demo-replays/` and the acceptance receipts and scripts in `.validation/formal-experiment-2026-11-02/` under `<evidence-root>` |
| [figures/clinc_accuracy_complementarity.png](figures/clinc_accuracy_complementarity.png), [.pdf](figures/clinc_accuracy_complementarity.pdf) | CLINC direct accuracy with 95% class-stratified intervals; front-model/Qwen3.5-4B complementarity |
| [figures/squad_accuracy_complementarity.png](figures/squad_accuracy_complementarity.png), [.pdf](figures/squad_accuracy_complementarity.pdf) | SQuAD direct accuracy with 95% article-cluster intervals; complementarity |
| [figures/clinc_calibration_risk.png](figures/clinc_calibration_risk.png), [.pdf](figures/clinc_calibration_risk.pdf) | CLINC reliability diagrams and risk–coverage curves with the frozen gates |
| [figures/squad_calibration_risk.png](figures/squad_calibration_risk.png), [.pdf](figures/squad_calibration_risk.pdf) | SQuAD reliability diagrams and risk–coverage curves with the frozen gates |
| [figures/clinc_routing.png](figures/clinc_routing.png), [.pdf](figures/clinc_routing.pdf) | CLINC accuracy–deferral curves with random and oracle references |
| [figures/squad_routing.png](figures/squad_routing.png), [.pdf](figures/squad_routing.pdf) | SQuAD accuracy–deferral curves with random and oracle references |
| [figures/clinc_probability_quality.png](figures/clinc_probability_quality.png), [.pdf](figures/clinc_probability_quality.pdf) | CLINC NLL, Brier and ECE, released and refitted |
| [figures/squad_probability_quality.png](figures/squad_probability_quality.png), [.pdf](figures/squad_probability_quality.pdf) | SQuAD NLL, Brier and ECE, released and refitted |
| [figures/clinc_prevalence.png](figures/clinc_prevalence.png), [.pdf](figures/clinc_prevalence.pdf) | CLINC accuracy and coverage under reweighted OOS prevalence over a fixed pool |

The figures are copies of `analysis/figures/` in the formal bundle, as recorded with their SHA-256 in
[repo-adoption-2026-11-03.json](../../records/repo-adoption-2026-11-03.json). The bundle's
`analysis/` directory also contains `summary.csv`, `probability_metrics.csv`, `curves.json` and
`error_cases.jsonl`, which stay outside Git with the raw predictions.

## Provenance

1. The archive is entry `formal-experiment-20261102-181054` in
   [BUNDLE_INDEX.json](../../records/BUNDLE_INDEX.json) (768 manifest files verified, 253 previously
   protected Kev-4B files unchanged). Its extracted copy is
   `results/returned-experiment-2026-11-02-101054/` under `<evidence-root>`.
2. On 2026-11-02 an independent check covered the 768 manifest files, 638 prediction shards and the
   protected Kev-4B files. A separate metric re-check recomputed classification, probability,
   cascade and curve results, the 2,000-replicate paired bootstrap, the matched-quota controls and 60
   error cases from the raw predictions of all three workloads and passed 51 of 51 checks with no
   difference. The receipts (`audit.json`, `verify.py`, `independent-metrics.json`,
   `check_independent_metrics.py`, `independent-metrics-recheck.json`, `documentation-checks.json`)
   are in `.validation/formal-experiment-2026-11-02/` under `<evidence-root>`, and their SHA-256
   values are in [SHA256.json](SHA256.json). The metric re-check is repeated from `<evidence-root>`
   with a controller Python that has NumPy, writing to a new result path:

   ```bash
   python .validation/formal-experiment-2026-11-02/check_independent_metrics.py \
     --archive records/bundles/formal-experiment-20261102-181054-be748917f2f2.zip \
     --result /tmp/formal-metrics-recheck.json
   ```

3. [repo-adoption-2026-11-03.json](../../records/repo-adoption-2026-11-03.json) records the report
   files and figures copied into this repository with their SHA-256 and the re-hashing of the
   complete archive.
4. [VALIDATION.md](../../VALIDATION.md) is the pre-release software validation record of the V1
   pipeline.
5. [RESULTS_SECTION_DRAFT.md](../benchmark-2026-11-02/RESULTS_SECTION_DRAFT.md) is an English
   results-section draft covering this bundle and the serving benchmark.
6. The original reports are preserved at tag `course-submission-2026-11-22` as
   [RESULTS_ZH.md](https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/reports/formal-2026-11-02/RESULTS_ZH.md)
   and
   [DEMO_REPLAY_ZH.md](https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/reports/formal-2026-11-02/DEMO_REPLAY_ZH.md).
