# From proposal to implementation

The final proposal of 2026-10-26 ("When Can Open Decision Models Replace Generative LLM Calls?")
promised the items below. Each row names the code that implements the item and the tracked file
that holds its result. Study 1 is the V1 pipeline; Studies 2–4 and the follow-ups extended the
proposal and are listed at the end.

## Promised items

| Proposal item | Implementation | Result in the repository | Status |
|---|---|---|---|
| CLINC150 with 15 banking intents plus out-of-scope: 400 calibration, 400 validation, 600 test (450 banking, 150 OOS), and 850 more OOS inputs for a prevalence-shift stress test | `decision_study/data.py`, [docs/data_protocol.md](data_protocol.md) | `reports/formal-2026-11-02/analysis/metrics.json` (`clinc.main` n = 600, `clinc.stress` n = 1,300) | Implemented |
| SQuAD 2.0 answerability: 1,000 calibration and 1,000 validation questions from article-disjoint training subsets, 2,000 balanced test questions from official dev; manifests and deduplication | `decision_study/data.py`, [docs/data_protocol.md](data_protocol.md) | `metrics.json` (`squad.main` n = 2,000 over 35 articles) | Implemented |
| Frozen Kev-4B v1.0, StartLux-Decision-v1.1-4B-Instant and Qwen3.5-4B, Qwen with thinking disabled and constrained JSON | `decision_study/adapters.py` (`decision_request`, `qwen_request`), `decision_study/runtime.py` | 15,950 Study 1 predictions (`metrics.json` `prediction_counts`); [Study 1 report](../reports/formal-2026-11-02/README.md) | Implemented |
| Released versus task-specific refitted temperature, fitted only on calibration data | `decision_study/analysis.py` | `metrics.json` (`probability` and `routes` entries for `released` and `refitted`) | Implemented |
| Direct decisions, always-Qwen and low-confidence fallback on actual predictions | `decision_study/analysis.py`, `decision_study/benchmark.py` | `metrics.json` (`direct`, `routes`), [benchmark report](../reports/benchmark-2026-11-02/README.md) | Implemented |
| Primary endpoint: test coverage at the threshold that maximises validation coverage with at most 5% empirical error and at least 50 accepted cases; zero coverage when no threshold is feasible | `decision_study/analysis.py` (risk gate, `max_empirical_risk` 0.05, `min_accepted` 50) | Paper Table 3; `python analysis/results_tables.py` prints it from `metrics.json` | Implemented |
| Actual test risk with 95% intervals, target misses flagged, no risk guarantee claimed | `decision_study/analysis.py` (`target_miss`, `risk_guarantee: false`) | `metrics.json` (`routes`, `uncertainty`); the 5% target was missed for three of four model/task pairs | Implemented |
| Cascade accuracy, Brier score and ECE | `decision_study/analysis.py` | `metrics.json` (`cascade_accuracy`, `brier`, `ece`) | Implemented |
| Live end-to-end p50/p95 latency, throughput and GPU-seconds per 1,000 decisions on matched hardware | `decision_study/benchmark.py` | `reports/benchmark-2026-11-02/summary.csv` (`p50_ms_*`, `p95_ms_*`, `throughput_inputs_per_second_*`, `allocated_gpu_seconds_per_1000_*`) | Implemented |
| Control: serial versus supported batching | `decision_study/benchmark.py` measures every deployment with one request in flight and with eight concurrent requests, the highest level all deployments passed; the servers' internal batching kept its defaults and is not reported separately | `summary.csv` rows with `concurrency` 1 and 8 (StartLux-4B/Qwen3.5-4B throughput ratio 3.42 and 3.63 at concurrency 1, 1.81 and 1.88 at 8, CLINC and SQuAD) | Implemented as client concurrency 1 versus 8 |
| Controls: random routing and a gain-based hindsight oracle at matched deferral rates | `decision_study/analysis.py` | `metrics.json` (`routes.*.controls.random`, `routes.*.controls.oracle`) | Implemented |
| Paired bootstrap with article clusters for SQuAD | `decision_study/analysis.py` (`paired_bootstrap`, 2,000 replicates, seed 6998) | `metrics.json` (`squad.main.uncertainty`, unit `article`, 35 clusters) | Implemented |
| Probability calibration and ranking reported separately | `decision_study/analysis.py`; `tests/test_analysis.py::test_temperature_improves_nll_and_preserves_binary_ranking` | `metrics.json` (NLL, Brier and ECE next to coverage and risk) | Implemented |
| Optional StartLux-4B comparison of explicit OOS with none-based OOS detection | The adapters run StartLux with `allow_none=False` and `none_check=False` | — | Not run |
| Release of the evaluation harness, manifests and versioned configurations | `decision_study/`, `configs/`, data manifests, `SOURCE_SHA256.json`, `V2_RELEASE_MANIFEST.json`, `V3_RELEASE_MANIFEST.json`, [records/BUNDLE_INDEX.json](../records/BUNDLE_INDEX.json) | This repository | Implemented |
| A reproducible notebook/CLI demo | CLIs `decision-study` and `decision-lab`; `notebooks/Run_Experiments.ipynb` and `notebooks/Analyze_and_Demo.ipynb` (Study 1 run and analysis); [notebooks/results_walkthrough.ipynb](../notebooks/results_walkthrough.ipynb) (executed, from tracked files); the Decision Lab | [DEMO.md](DEMO.md) | Implemented |
| Scope: single-GPU inference and scalar calibration, no fine-tuning, no required UI | One NVIDIA L40S per run; temperature scaling only | [REPRODUCIBILITY.md](REPRODUCIBILITY.md) section 4 | Kept; the Lab is an optional addition |

## Work added after the proposal

| Addition | Why it was added | Where |
|---|---|---|
| Study 2: routing policies on a fresh 4,000-question SQuAD holdout, open-loop serving | Test the routing policies on unseen inputs after Study 1 had used its test split | [EXPERIMENTS.md](EXPERIMENTS.md), [report](../reports/v2-complete-2026-11-03/README.md) |
| Study 3: ANLI with Qwen3.5-4B and Qwen3.5-9B fallbacks | A harder task where a generative fallback could help | [report](../reports/v3-complete-2026-11-03/README.md) |
| CPU classifiers (TF-IDF, frozen MiniLM) on CLINC, SQuAD and ANLI | Low-cost baselines for the direct-decision comparison | [CLINC](../reports/cheap-baselines-2026-11-04/README.md), [SQuAD/ANLI](../reports/cpu-matrix-2026-11-11/README.md) |
| StartLux-9B, Qwen3.5-9B and the completed five-LLM matrix | Size control and a complete direct-accuracy table | [size control](../reports/followups-2026-11-06/README.md), [matrix](../reports/direct-matrix-2026-11-11/README.md) |
| Open-loop serving with deadlines: CPU/GPU service study, 9B serving study, budget serving | Measure on-time correct answers under load | [service study](../reports/followups-2026-11-06/README.md), [9B serving](../reports/upgrade-9b-serving-2026-11-09/README.md), [budget serving](../reports/budget-serving-2026-11-18/README.md) |
| Study 4: learned routers with more fitting labels | Ask whether routing improves with more supervision | [report](../reports/learnability-2026-11-15/README.md), [refit](../reports/learnability-refit-2026-11-18/README.md) |
| Decision Lab | Inspect every accepted result without a GPU | [DEMO.md](DEMO.md) |
