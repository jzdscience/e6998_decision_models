# Accepted reports

Each folder holds one accepted study with its English report (`README.md`), the summary tables and
figures, and copies of the audit receipts. The raw predictions, audit inputs and large archives are
outside Git ([docs/ARTIFACTS.md](../docs/ARTIFACTS.md)).

Studies 1–3 (V1–V3) produced 44,450 formal model predictions, the StartLux-9B size control of
2026-11-06 added 3,200, the direct-accuracy matrix completion of 2026-11-11 added 20,400 and Study 4
of 2026-11-15 added 67,311, for 135,361 formal model prediction records. These records span models
and data roles and are not independent evaluation samples; preflight predictions are counted
separately. The CLINC CPU classifiers made 7,400 predictions and the SQuAD/ANLI CPU completion
36,800 more, 44,200 in all. The service study's 469,804 requests, the 9B serving study's 162,801
offered requests and the budget-serving study's 269,195 offered requests are also counted
separately; serving requests repeat inputs that were already scored and add no independent quality
samples.

## Studies

| Report | Scope | Main result |
|---|---|---|
| [Study 1 quality](formal-2026-11-02/README.md) | 15,950 predictions; CLINC and SQuAD answerability | StartLux-4B scored 93.50% and 91.25% on the two main test sets; cascades added little |
| [Study 1 serving benchmark](benchmark-2026-11-02/README.md) | 60 measured cells, 60,200 requests | Closed-loop measurements with two models resident and concurrency 1 and 8 |
| [Study 2](v2-complete-2026-11-03/README.md) | 10,800 predictions; 4,000-question holdout; 36 serving cells | Gain minus confidence routing −0.225 pp, 95% CI [−0.908, +0.478] pp |
| [Study 3](v3-complete-2026-11-03/README.md) | 17,700 predictions; 3,200-question ANLI holdout | Positive-gain minus confidence routing with Qwen3.5-9B +0.594 pp, 95% CI [−0.528, +1.674] pp |
| [CLINC TF-IDF-400 baseline](light-baseline-2026-11-04/README.md) | 400 training labels; 1,850 CPU predictions | TF-IDF with logistic regression: 73.83% on the main test, 66.00% on banking; retrospective, independent replay passed |
| [CLINC TF-IDF-1600 and MiniLM baselines](cheap-baselines-2026-11-04/README.md) | TF-IDF-1600, MiniLM-400, MiniLM-1600; 5,550 CPU predictions | MiniLM-1600: 93.17% main test, 95.11% banking, 87.33% OOS recall; close to StartLux-4B on the main test, ranked differently on the mixed workload |
| [CPU/GPU service study](followups-2026-11-06/README.md) | 4 direct services × 5/25/100 requests/s × 5 repeats; 60 cells, 469,804 requests | At 100 requests/s MiniLM-1600 returned 93.43 on-time correct answers per second and StartLux-4B 0.46; StartLux-4B completed about 65 requests per second and Qwen3.5-4B about 47 |
| [StartLux-9B size control](followups-2026-11-06/README.md) | 3,200 ANLI test items, retrospective | 76.69%, +2.50 pp over StartLux-4B, 95% CI [1.34, 3.81] pp |
| [9B serving study](upgrade-9b-serving-2026-11-09/README.md) | StartLux-4B (0.40 memory share), StartLux-9B (0.50) and a StartLux-4B → Qwen3.5-9B cascade (0.40 + 0.50) × 10/20/40/80 requests/s × 3 repeats; 36 cells, 162,801 offers; ANLI test, retrospective | Direct StartLux-9B had a higher median correct goodput than the frozen cascade at every load; at 80 requests/s direct StartLux-4B was highest (38.26 per second at 500 ms). The rates that passed the 99%-on-time rule at 500 ms were {10, 40} requests/s for StartLux-4B, {10, 20} for StartLux-9B and none for the cascade |
| [Direct-accuracy matrix completion](direct-matrix-2026-11-11/README.md) | The 8 previously unmeasured LLM cells of paper Table 2, 20,400 test predictions, plus 28,600 reused from 12 earlier cells (49,000 in 20 cells); retrospective | StartLux-9B had the highest observed accuracy on all four evaluation sets, 0.900 to 2.500 pp above StartLux-4B; the 40 paired intervals are descriptive and uncorrected |
| [SQuAD/ANLI CPU completion](cpu-matrix-2026-11-11/README.md) | The 12 new CPU cells of Table 2: 4 recipes × S1, S2 and ANLI, 400 or 1,600 labels per task, 8 fits, 36,800 test predictions on a local CPU; retrospective | 52.10–59.05% on the SQuAD splits and 34.25–36.00% on ANLI, 32.725 to 42.4375 pp below StartLux-4B and -9B; all 24 intervals exclude 0, and 3 of the 12 between-recipe intervals do; all 36 are descriptive and uncorrected |
| [Study 4: ANLI routing learnability](learnability-2026-11-15/README.md) | 67,311 formal predictions; 1,800/6,000/18,000 fitting labels, two fallbacks, two feature sets; 1,737 eligible dev and 1,800 train-holdout inputs | Pre-specified text minus front +0.921 pp, 95% CI [−0.114, +1.882] pp; the text router's 71.91% stayed below direct StartLux-4B (72.71%). The frozen threshold handed off 25.22%, far from the offline 10% quota |
| [Study 4 full text-head refit](learnability-refit-2026-11-18/README.md) | 176 embedding arrays, 22,437 rows; 12 configurations, 36 candidate pairs | Every choice, deferral set and metric reproduced; largest score difference 9.2e-12; no new model predictions |
| [Online budget serving](budget-serving-2026-11-18/README.md) | 5 deployments × 4 loads × 3 repeats; 60 cells, 269,195 offers; 1,737 already-evaluated inputs | The 10% cap held in every cell. At 40 requests/s the budget cascade returned 29.11 timely-correct answers per second, direct StartLux-4B 28.91 and StartLux-9B 29.63; at 80 requests/s direct StartLux-4B kept 55.86 while the others had medians of 0.27–0.46 (500 ms) |

The primary intervals of Studies 2 and 3 both include zero, so neither study establishes an
improvement from its primary method, and Study 4's pre-specified interval also includes zero
without establishing equivalence or ruling out a meaningful gain. Study 3's positive-gain policy
froze at zero deferrals, matching direct StartLux-4B, although the study still collected every
fallback prediction. Study 3 measured Qwen3.5-9B quality sequentially; the 9B serving study of
2026-11-09 measured the co-resident cascade separately.

## Portable Decision Lab bundles

| Folder | Content |
|---|---|
| [decision-lab-2026-11-02](decision-lab-2026-11-02/) | Study 1 replay cases and saved predictions for the threshold explorer |
| [decision-lab-2026-11-04](decision-lab-2026-11-04/) | Studies 2 and 3: policies, intervals, cases and serving evidence |
| [decision-lab-followups-2026-11-10](decision-lab-followups-2026-11-10/) | CLINC CPU baselines, the CPU/GPU service study and the 9B serving study |
| [decision-lab-learnability-2026-11-15](decision-lab-learnability-2026-11-15/) | Study 4 and the direct-accuracy matrix |
| [decision-lab-budget-serving-2026-11-18](decision-lab-budget-serving-2026-11-18/) | Budget serving and the Study 4 refit status |

`python -m decision_study.lab check` verifies all five bundles and rebuilds the last two from the
tracked files above; [docs/DEMO.md](../docs/DEMO.md) explains the Lab.

## Figures and tables to browse

| Study | Files |
|---|---|
| Study 1 | [CLINC accuracy and complementarity](formal-2026-11-02/figures/clinc_accuracy_complementarity.png), [SQuAD routing](formal-2026-11-02/figures/squad_routing.png), [throughput](benchmark-2026-11-02/figures/throughput.png), [serving summary CSV](benchmark-2026-11-02/summary.csv) |
| Study 2 | [primary comparison](v2-complete-2026-11-03/primary_difference.png), [SLO goodput](v2-complete-2026-11-03/slo_goodput.png) |
| Study 3 | [accuracy](v3-complete-2026-11-03/accuracy.png), [deferral budget and primary comparison](v3-complete-2026-11-03/routing_budget_and_primary.png) |
| Follow-ups | [service goodput](followups-2026-11-06/figures/service_correct_goodput.png), [size control](followups-2026-11-06/figures/size_control_accuracy.png), [9B serving goodput at 500 and 1,000 ms](upgrade-9b-serving-2026-11-09/figures/correct_goodput.png), [9B serving cells](upgrade-9b-serving-2026-11-09/evidence/metrics/cells.csv) |
| Matrices | [direct accuracy, 20 cells](direct-matrix-2026-11-11/matrix.csv), [40 paired intervals](direct-matrix-2026-11-11/comparisons.csv), [CPU completion, 12 cells](cpu-matrix-2026-11-11/matrix.csv), [36 paired intervals](cpu-matrix-2026-11-11/comparisons.csv), [ANLI by round](cpu-matrix-2026-11-11/anli-per-round.csv) |
| Study 4 | [learning curve](learnability-2026-11-15/learning_curve.png), [frozen results JSON](learnability-2026-11-15/results.json) |
| Budget serving | [timely-correct answers at 500 and 1,000 ms](budget-serving-2026-11-18/fig_goodput.png), [capacity](budget-serving-2026-11-18/fig_capacity.png), [60 cells](budget-serving-2026-11-18/cells.csv), [summary](budget-serving-2026-11-18/summary.csv), [repeat-wise differences](budget-serving-2026-11-18/paired.csv) |

## Provenance

The original reports were written in Chinese and accepted with SHA-256 manifests (`SHA256.json`,
`AUDIT_MANIFEST.json`) that still list those files. They are preserved at tag
[`course-submission-2026-11-22`](https://github.com/jzdscience/e6998_decision_models/tree/course-submission-2026-11-22/reports);
the English `README.md` in each folder carries their content. The 2026-11-08 errata to the
follow-up reports are applied in [followups-2026-11-06/README.md](followups-2026-11-06/README.md).
Links inside historical receipts that point to `results/`, `.validation/` or raw ZIP archives need
the external evidence.
