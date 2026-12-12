# When Can Open Decision Models Replace Generative LLM Calls?

[![CPU checks](https://github.com/jzdscience/e6998_decision_models/actions/workflows/ci.yml/badge.svg)](https://github.com/jzdscience/e6998_decision_models/actions/workflows/ci.yml)

Final project for COMS E6998-007, Introduction to LLM-based Generative AI Systems (Columbia
University, Fall 2026), by Ju Zhang, Weiyu Chen and Yizhi Hu.

Decision models score a fixed set of candidate labels in one forward pass and return a probability
distribution. This repository evaluates them as replacements for generative LLM calls on three
classification-shaped tasks (CLINC150 banking intents with out-of-scope queries, SQuAD 2.0
answerability and ANLI), and evaluates cascades that hand uncertain inputs to a generative LLM or
a larger decision model. It holds the evaluation harness, the frozen protocols, the audited
results, the analysis code, a CPU test suite and the Decision Lab, a CPU-only demo that replays
every accepted measurement.

Across the project there are 135,361 formal LLM prediction records, 44,200 CPU classifier
predictions and about 990,000 serving requests. They repeat inputs across models and conditions,
so they are not independent examples.

## Quick start (CPU only, about five minutes)

You need macOS or Linux (on Windows, WSL 2) and Python 3.11, 3.12 or 3.13; 3.13 is recommended,
because on macOS it is the version that runs every test and the byte-identical figure check. No
GPU, model weights or raw evidence are needed.

```bash
git clone https://github.com/jzdscience/e6998_decision_models.git
cd e6998_decision_models
python3 -m venv .venv-lab
.venv-lab/bin/python -m pip install -e '.[lab,test]'
.venv-lab/bin/python -m decision_study.lab check     # verifies the portable evidence
bash scripts/run_lab.sh                              # opens the Decision Lab at http://127.0.0.1:7860
```

`lab check` prints a JSON summary that starts with `"status": "verified"` and ends with
`"model_calls": 0`. If `python3 --version` reports 3.14, pip refuses the install; create the
environment with a 3.11–3.13 interpreter instead ([SETUP.md](docs/SETUP.md)).

Then, from the same folder:

1. Run the tests (about three minutes): `.venv-lab/bin/python -m pytest -q`, or
   `-m unit` / `-m integration` for one layer ([TESTING.md](docs/TESTING.md)).
2. Reproduce the result figures byte for byte (Python 3.12 or 3.13, because the pinned numpy 2.5.4
   has no Python 3.11 build):
   `.venv-lab/bin/python -m pip install -r analysis/requirements-figures.txt`, then
   `bash scripts/reproduce_cpu.sh --strict --only lab,report-9b,figures`, which ends with
   `All checks that ran passed.`
3. Print the headline tables with `.venv-lab/bin/python analysis/results_tables.py`.
4. Open [notebooks/results_walkthrough.ipynb](notebooks/results_walkthrough.ipynb), which is saved
   with its outputs, or follow the ten-minute Lab walkthrough in [DEMO.md](docs/DEMO.md).

![The Decision Lab's serving animation](docs/images/lab-serving-animation.png)

## Results at a glance

Direct accuracy (%) of each system on each test set (paper Table 2; printed by
`analysis/results_tables.py` from the tracked matrices). The test sets hold 600 CLINC queries
(450 banking, 150 out-of-scope), 2,000 SQuAD S1 questions, the 4,000-question SQuAD S2 holdout and
the 3,200-item ANLI test.

| System | Kind | CLINC | SQuAD S1 | SQuAD S2 | ANLI |
|---|---|---:|---:|---:|---:|
| Kev-4B | LLM | 77.50 | 81.35 | 80.55 | 54.09 |
| StartLux-4B | LLM | 93.50 | 91.25 | 91.78 | 74.19 |
| StartLux-9B | LLM | 95.83 | 92.15 | 93.65 | 76.69 |
| Qwen3.5-4B | LLM | 88.00 | 86.00 | 85.95 | 55.41 |
| Qwen3.5-9B | LLM | 93.00 | 86.65 | 87.60 | 66.22 |
| TF-IDF-400 | CPU | 73.83 | 52.90 | 54.15 | 34.25 |
| TF-IDF-1600 | CPU | 84.50 | 52.65 | 57.40 | 36.00 |
| MiniLM-400 | CPU | 90.67 | 55.50 | 52.10 | 35.06 |
| MiniLM-1600 | CPU | 93.17 | 56.85 | 59.05 | 35.25 |

| Question | Finding |
|---|---|
| Can a decision model make the call directly? | StartLux-4B beats Qwen3.5-4B on CLINC (93.50% vs. 88.00%), SQuAD answerability (91.25% vs. 86.00%) and ANLI (74.19% vs. 55.41%). In Study 1's CLINC and SQuAD benchmark at concurrency 8 it served 1.8–1.9× the throughput of Qwen3.5-4B on one L40S. |
| How do all five LLMs compare? | In the retrospectively completed matrix (paper Table 2), StartLux-9B has the highest observed accuracy on all four evaluation sets, 0.90 to 2.50 points above StartLux-4B. Qwen3.5-9B stays below StartLux-4B on each set, and Kev-4B is the lowest of the five. The 40 paired intervals are descriptive and uncorrected for multiplicity. |
| How do the CPU classifiers do beyond CLINC? | Fitted to SQuAD and ANLI text pairs with 400 or 1,600 task labels, fixed TF-IDF and frozen-MiniLM probes scored 52.10–59.05% on the two SQuAD splits and 34.25–36.00% on ANLI, 32.7 to 42.4 points below StartLux-4B and -9B; all 24 descriptive, unadjusted paired intervals exclude zero. The CLINC near-parity (MiniLM-1600 559 of 600 against StartLux-4B's 561) did not extend to these probes, which leave out fine-tuned encoders, cross-encoders and task-specialist models. See [reports/cpu-matrix-2026-11-11](reports/cpu-matrix-2026-11-11/README.md). |
| Can text features learn better routing with more labels? | At 18,000 fitting labels, adding frozen text features to front information changed the primary Qwen-9B router's accuracy by +0.921 pp (95% CI −0.114 to +1.882) on 1,737 eligible dev inputs, but its 71.91% accuracy remained below direct StartLux-4B (72.71%). This does not establish a reliable gain or rule out a 1 pp benefit. |
| Does deferring to a generative model help? | A gain-aware router trailed confidence routing on a fresh 4,000-question holdout (−0.225 pp, 95% CI −0.91 to 0.48). On ANLI the primary policy frozen on validation deferred nothing. |
| Do validation operating points hold on test? | The 5% selective-risk target was missed for three of four front-model/task pairs, and a 10% deferral budget became 23.2% on ANLI. |
| What changes under load? | At 100 requests/s with a 500 ms SLO, a CPU MiniLM classifier (93.17% on CLINC) returned 93.4 on-time correct answers per second. Under our client and vLLM settings the GPU services completed about 65 (StartLux) and 47 (Qwen) requests per second, almost all late. |
| A bigger front model or a fallback? | StartLux-9B adds 2.50 points on ANLI (95% CI 1.34–3.81), more than any of the frozen cascades we evaluated with a 9B generative fallback. In a follow-up on one L40S at 10–80 requests/s, it returned more correct answers within 500 ms than the most accurate of those cascades at every tested load, with a 0.50 GPU memory share against the cascade's 0.90; at 80 requests/s StartLux-4B alone returned the most (38.3 per second). See [reports/upgrade-9b-serving-2026-11-09](reports/upgrade-9b-serving-2026-11-09/README.md). |
| Can an online cap hold the fallback budget? | For Study 4's StartLux-4B → StartLux-9B cascade, chosen after its results were seen and served on the same 1,737 dev items, a causal ledger kept StartLux-9B calls at 0.099–0.100 per offer; the same threshold without the cap called StartLux-9B for about a quarter of admitted requests. At 20–40 requests/s the capped cascade returned 0.11–0.29 more correct answers per second within 500 ms than StartLux-4B in every repeat and fewer than StartLux-9B. At 80 requests/s StartLux-4B alone kept 55.86 per second while every deployment calling StartLux-9B fell below 0.5, with the client's 16 workers and 64-request limit binding as well. Three repeats per cell carry no interval. See [reports/budget-serving-2026-11-18](reports/budget-serving-2026-11-18/README.md). |

![On-time correct responses per second as the offered load grows](analysis/figures/fig_serving.png)

On-time correct responses per second (log scale) under a 500 ms SLO: CLINC with a CPU classifier
and two GPU services (a), and SQuAD with and without a cascade (b). Points are medians over repeats
and whiskers show the range.

![Rescued and harmed inputs under each routing policy](analysis/figures/fig_rescue_harm.png)

Inputs rescued (front model wrong, fallback right) and harmed (front model right, fallback wrong)
by each routing policy. On ANLI the confidence policy harmed more inputs than it rescued, and the
positive-gain policy frozen on validation deferred nothing.

Every accepted report is indexed in [reports/README.md](reports/README.md), and
[docs/RESULTS_MAP.md](docs/RESULTS_MAP.md) gives the source file of every number in the paper.

## Documentation

| To... | Read |
|---|---|
| Install and verify the environment | [docs/SETUP.md](docs/SETUP.md) |
| Try the demo | [docs/DEMO.md](docs/DEMO.md) |
| See how each study was designed and run | [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md) |
| Read the results | [reports/README.md](reports/README.md), [notebooks/results_walkthrough.ipynb](notebooks/results_walkthrough.ipynb) |
| Reproduce the reported numbers | [docs/REPRODUCIBILITY.md](docs/REPRODUCIBILITY.md) |
| Run the tests | [docs/TESTING.md](docs/TESTING.md) |
| Understand the code, its error handling and its performance design | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| Fix an installation or runtime problem | [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) |
| Check what the proposal promised against what was built | [docs/PROPOSAL_TRACEABILITY.md](docs/PROPOSAL_TRACEABILITY.md) |
| Restore the raw evidence or prepare a GPU node | [docs/ARTIFACTS.md](docs/ARTIFACTS.md), [docs/GPU_NODE.md](docs/GPU_NODE.md) |

[docs/README.md](docs/README.md) lists every document.

## Repository layout

```text
decision_study/      Python package: the Study 1 (V1) pipeline at the root (adapters, runner, runtime,
                     storage, analysis, benchmark; hash-frozen) and one subpackage per later study:
                     v2/, v3/, baselines/, cheap_baselines/, service_study/, size_control/,
                     upgrade_study/, direct_matrix/, cpu_matrix/, learnability/, budget_serving/;
                     lab/ is the CPU Decision Lab
configs/             frozen protocols and runtime pins, one file per study
scripts/             entry points for every study, release verifiers, audits, reproduce_cpu.sh, run_lab.sh
tests/               CPU test suite; tests/conftest.py marks every module unit or integration
reports/             accepted result reports with figures and audit receipts, one folder per study,
                     plus the portable Lab bundles (reports/decision-lab-*)
records/             bundle index, acceptance and preparation receipts, patch receipts
analysis/            results_tables.py, figures/make_figures.py, pinned plotting versions
notebooks/           results_walkthrough.ipynb (executed) and the two Study 1 run/analysis notebooks
docs/                tutorial, experiment setup, architecture, testing, troubleshooting
.github/workflows/   CPU checks on GitHub Actions
*_MANIFEST.json, SOURCE_SHA256.json, VALIDATION.md
                     release identities read by the verifiers and the packager; keep them at the root
```

## Reproducing the results

The checks fall into three levels, depending on what you have.

1. A clone alone runs the Lab evidence check, the test suite, the 9B report tables and figure, the
   six result figures (byte for byte with the pinned plotting versions) and the results notebook.
   `bash scripts/reproduce_cpu.sh --strict --only lab,report-9b,figures` runs the first group.
2. The raw evidence adds the independent audits that re-score every accepted result bundle.
   `EVIDENCE_ROOT=/path/to/evidence bash scripts/reproduce_cpu.sh --strict` runs all seven checks.
   The bundles are outside Git and listed by SHA-256 in
   [records/BUNDLE_INDEX.json](records/BUNDLE_INDEX.json); [docs/ARTIFACTS.md](docs/ARTIFACTS.md)
   explains how to obtain and verify them.
3. A GPU node reruns the models themselves, from a checkout pinned to each study's commit
   ([docs/GPU_NODE.md](docs/GPU_NODE.md)).

[docs/REPRODUCIBILITY.md](docs/REPRODUCIBILITY.md) gives the details, including model revisions,
seeds and the per-study GPU memory shares.

## Running the GPU experiments

Each GPU run used one NVIDIA L40S (48 GB) in a Slurm allocation (with 100 GB of host RAM from
2026-11-01, after an out-of-memory kill), from a clean checkout pinned to one commit and an
existing runtime directory that holds the environments and weights. Every run exports a result bundle; a result is reported only after the bundle has been
archived by SHA-256, re-scored by an independent audit script and added to the bundle index.
Policies and thresholds are frozen before holdout predictions, and holdout gold stays sealed until
evaluation.

| Study | Entry point | Setup and commands |
|---|---|---|
| Study 1: three 4B models on CLINC and SQuAD, closed-loop serving | `bash scripts/run_with_cuda_tools.sh {smoke,startlux_full,qwen_test,benchmark}`, then `python -m decision_study {evaluate,export}` | [Study 1](docs/experiments/01-study1.md) |
| Study 2: routing on a fresh SQuAD holdout, open-loop serving | `bash scripts/run_v2.sh pipeline --v1-dir ... --output-dir ...` | [Study 2](docs/experiments/02-study2.md) |
| Study 3: ANLI with 4B and 9B fallbacks | `bash scripts/run_v3.sh start` | [Study 3](docs/experiments/03-study3.md) |
| CLINC CPU baselines | `bash scripts/run_cheap_baseline_suite.sh <runtime-root>` | [CLINC CPU baselines](docs/experiments/04-clinc-cpu-baselines.md) |
| CPU/GPU service study and StartLux-9B size control | `bash scripts/run_followup_suite.sh <runtime-root> [--new-allocation]` | [Service study](docs/experiments/05-service-study.md), [size control](docs/experiments/06-size-control.md) |
| 9B serving follow-up | `bash scripts/run_upgrade_study.sh <runtime-root> --preflight-only`, then without the flag | [9B serving](docs/experiments/07-9b-serving.md) |
| Direct-accuracy matrix completion (8 LLM cells, 20,400 test predictions) | `bash scripts/run_direct_matrix.sh <runtime-root>` | [Direct matrix](docs/experiments/08-direct-matrix.md) |
| SQuAD/ANLI CPU completion (12 CPU cells, 36,800 test predictions, local CPU) | `bash scripts/run_cpu_matrix.sh run --output-dir <new-dir> ...` | [CPU matrix](docs/experiments/09-cpu-matrix.md) |
| Study 4: ANLI learnability (67,311 formal predictions) | `bash scripts/run_learnability.sh <runtime-root>` at fixed release `41dfb754` | [Study 4](docs/experiments/10-study4-learnability.md) |
| Budget-serving follow-up (60 cells, 269,195 offers) | `bash scripts/run_budget_serving.sh <runtime-root>` at fixed release `cb817901` | [Budget serving](docs/experiments/11-budget-serving.md) |

## Troubleshooting and status

[docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) covers installation problems (Python 3.14,
broken virtual environments, figure pins, port conflicts) and the failures met on the GPU node and
on macOS. [docs/CURRENT_STATE.md](docs/CURRENT_STATE.md) records the project status, and
[docs/EXPERIMENT_LOG.md](docs/EXPERIMENT_LOG.md) the dated history of runs and acceptances. The
original release of 2026-11-22, with its Chinese protocols and runbooks, is preserved at tag
`course-submission-2026-11-22`.
