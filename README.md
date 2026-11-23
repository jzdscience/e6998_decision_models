# When Can Open Decision Models Replace Generative LLM Calls?

COMS E6998-007, Fall 2026, final project. Ju Zhang, Weiyu Chen, Yizhi Hu (Columbia University).
中文说明见 [README_ZH.md](README_ZH.md).

Decision models score a fixed set of candidate labels in one forward pass and return a probability
distribution. This repository evaluates them as replacements for generative LLM calls on
classification-shaped tasks (CLINC150 banking intents with out-of-scope queries, SQuAD 2.0
answerability, ANLI), and evaluates cascades that defer uncertain inputs to a generative LLM. It
holds the evaluation harness, frozen protocols, audited results, analysis code and a CPU-only demo.

The final paper and presentation are separate course deliverables, stored locally under
`../materials/paper/` and `../materials/presentation/`. The GitHub repository contains the accepted
experiment reports, audit scripts, figure-generation code and portable Lab evidence. See the
[workspace layout](docs/WORKSPACE_LAYOUT.md), [result-to-source map](docs/RESULTS_MAP.md) and
[Chinese reading guide](docs/START_HERE_ZH.md).

The latest additions are an [online budget-serving follow-up](reports/budget-serving-2026-11-18/RESULTS_ZH.md) and a
[full refit of Study 4's text routers](reports/learnability-refit-2026-11-18/RESULTS_ZH.md), both accepted on 18 Nov;
[Study 4: ANLI routing learnability](reports/learnability-2026-11-15/RESULTS_ZH.md) came before them.
Across the project there are 135,361 formal LLM prediction records; these are not independent examples.
CPU classifier predictions (44,200) and repeated serving requests are counted separately.

## Results at a glance

| Question | Finding |
|---|---|
| Can a decision model make the call directly? | StartLux-4B beats Qwen3.5-4B on CLINC (93.50% vs. 88.00%), SQuAD answerability (91.25% vs. 86.00%) and ANLI (74.19% vs. 55.41%). In Study 1's CLINC and SQuAD benchmark at concurrency 8 it served 1.8–1.9× the throughput of Qwen3.5-4B on one L40S. |
| How do all five LLMs compare? | In the retrospectively completed matrix (paper Table 2), StartLux-9B has the highest observed accuracy on all four evaluation sets, 0.90 to 2.50 points above StartLux-4B. Qwen3.5-9B stays below StartLux-4B on each set, and Kev-4B is the lowest of the five. The 40 paired intervals are descriptive and uncorrected for multiplicity. |
| How do the CPU classifiers do beyond CLINC? | Fitted to SQuAD and ANLI text pairs with 400 or 1,600 task labels, fixed TF-IDF and frozen-MiniLM probes scored 52.10–59.05% on the two SQuAD splits and 34.25–36.00% on ANLI, 32.7 to 42.4 points below StartLux-4B and -9B; all 24 descriptive, unadjusted paired intervals exclude zero. The CLINC near-parity (MiniLM-1600 559 of 600 against StartLux-4B's 561) did not extend to these probes, which leave out fine-tuned encoders, cross-encoders and task-specialist models. See [reports/cpu-matrix-2026-11-11](reports/cpu-matrix-2026-11-11/RESULTS_ZH.md). |
| Can text features learn better routing with more labels? | At 18,000 fitting labels, adding frozen text features to front information changed the primary Qwen-9B router's accuracy by +0.921 pp (95% CI −0.114 to +1.882) on 1,737 eligible dev inputs, but its 71.91% accuracy remained below direct StartLux-4B (72.71%). This does not establish a reliable gain or rule out a 1 pp benefit. |
| Does deferring to a generative model help? | A gain-aware router trailed confidence routing on a fresh 4,000-question holdout (−0.225 pp, 95% CI −0.91 to 0.48). On ANLI the primary policy frozen on validation deferred nothing. |
| Do validation operating points hold on test? | The 5% selective-risk target was missed for three of four front-model/task pairs, and a 10% deferral budget became 23.2% on ANLI. |
| What changes under load? | At 100 requests/s with a 500 ms SLO, a CPU MiniLM classifier (93.17% on CLINC) returned 93.4 on-time correct answers per second. Under our client and vLLM settings the GPU services completed about 65 (StartLux) and 47 (Qwen) requests per second, almost all late. |
| A bigger front model or a fallback? | StartLux-9B adds 2.50 points on ANLI (95% CI 1.34–3.81), more than any of the frozen cascades we evaluated with a 9B generative fallback. In a follow-up on one L40S at 10–80 requests/s, it returned more correct answers within 500 ms than the most accurate of those cascades at every tested load, with a 0.50 GPU memory share against the cascade's 0.90; at 80 requests/s StartLux-4B alone returned the most (38.3 per second). See [reports/upgrade-9b-serving-2026-11-09](reports/upgrade-9b-serving-2026-11-09/RESULTS_ZH.md). |
| Can an online cap hold the fallback budget? | For Study 4's StartLux-4B → StartLux-9B cascade, chosen after its results were seen and served on the same 1,737 dev items, a causal ledger kept StartLux-9B calls at 0.099–0.100 per offer; the same threshold without the cap called StartLux-9B for about a quarter of admitted requests. At 20–40 requests/s the capped cascade returned 0.11–0.29 more correct answers per second within 500 ms than StartLux-4B in every repeat and fewer than StartLux-9B. At 80 requests/s StartLux-4B alone kept 55.86 per second while every deployment calling StartLux-9B fell below 0.5, with the client's 16 workers and 64-request limit binding as well. Three repeats per cell carry no interval. See [reports/budget-serving-2026-11-18](reports/budget-serving-2026-11-18/RESULTS_ZH.md). |

On 2026-11-11 a retrospective follow-up measured the last eight cells of the five-LLM direct-accuracy matrix
(paper Table 2), StartLux-9B and Qwen3.5-9B on CLINC and both SQuAD splits and Kev-4B on the Study 2 SQuAD holdout
and ANLI, collecting 20,400 new test predictions with the models and prompts held fixed. The bundle passed
independent re-scoring, an integrity audit and a frozen-code replay, so all 20 LLM cells now have accepted values
and the LLM rows need no further GPU run. Results and evidence:
[reports/direct-matrix-2026-11-11](reports/direct-matrix-2026-11-11/RESULTS_ZH.md); protocol:
[docs/DIRECT_MATRIX_PROTOCOL_ZH.md](docs/DIRECT_MATRIX_PROTOCOL_ZH.md).

A second retrospective follow-up the same day filled the twelve SQuAD and ANLI cells of the CPU rows on a local Mac
CPU: eight fits (four recipes per task), 36,800 test predictions, and each SQuAD classifier scores both SQuAD splits.
The fixed text-pair features and long-passage chunking are adapted to these tasks, so these classifiers are separate
models from the CLINC ones. The bundle passed independent re-scoring and an independent replay of every probability,
so every cell of Table 2 now has an accepted value. Results and evidence:
[reports/cpu-matrix-2026-11-11](reports/cpu-matrix-2026-11-11/RESULTS_ZH.md); protocol:
[docs/CPU_MATRIX_PROTOCOL_ZH.md](docs/CPU_MATRIX_PROTOCOL_ZH.md).

## Repository layout

```text
decision_study/   Python package: V1 pipeline (adapters, runner, runtime, storage; hash-frozen),
                  v2/, v3/, baselines/, cheap_baselines/, service_study/, size_control/,
                  upgrade_study/ (9B serving follow-up), direct_matrix/ (direct-accuracy matrix completion),
                  cpu_matrix/ (SQuAD/ANLI CPU completion), learnability/ (Study 4), lab/ (CPU Decision Lab)
configs/          frozen protocol and runtime configurations
scripts/          entry points (see scripts/README.md)
tests/            CPU test suite
reports/          accepted result reports, figures and audit receipts, one folder per return
records/          bundle index, acceptance and preparation receipts, patch receipts
docs/             protocols, runbooks and project state (see docs/README.md)
analysis/         result-figure source, pinned plotting dependencies and reference figures
notebooks/        V1 analysis and run notebooks
*_MANIFEST.json, SOURCE_SHA256.json, VALIDATION.md
                  release identities read by the verifiers and the packager; keep them at the root
```

## Quick start (CPU only)

The course review version is tagged `course-submission-2026-11-22`. The public repository starts from a new source snapshot.
Original audit-source objects are restored separately from a pinned external bundle. Python 3.11–3.13 is supported.
The demo and portable checks need no GPU, model weights or raw result archives.

```bash
git clone --branch course-submission-2026-11-22 https://github.com/jzdscience/e6998_decision_models.git
cd e6998_decision_models
python3 -m venv .venv-lab
.venv-lab/bin/python -m pip install -e '.[lab,test]'
.venv-lab/bin/python -m decision_study.lab check
bash scripts/run_lab.sh                   # http://127.0.0.1:7860
```

On Ju's Mac the active checkout is `/Users/zhanj289/Desktop/COMS6998/project/repo`.
Use `bash scripts/run_lab.sh --port 7861` if 7860 is occupied; Ctrl-C stops the service.
The eight top-level tabs replay accepted measurements and saved predictions. The V1 sandbox
recomputes exploratory thresholds on saved data; it does not call a model or measure new latency.

Start with **Direct accuracy**, **ANLI learnability** and **Budget serving**. They cover all
20 LLM and 16 CPU direct-accuracy cells, 12 fitted router configurations with 48 evaluation
combinations, and all 60 measured budget-serving cells. See [Lab details](docs/LAB_CURRENT_ZH.md).

## Reproducing the reported numbers

```bash
.venv-lab/bin/python -m pip install -r analysis/requirements-figures.txt
bash scripts/reproduce_cpu.sh --strict --only lab,report-9b,figures
```

These selected steps use files in the clone. The default command `bash scripts/reproduce_cpu.sh`
selects seven checks: CPU tests, portable Lab evidence, the 11/6 audits, 9B serving audits, the 9B
report tables/figure, the six result figures and the fixed-source Study 4 audit. Missing raw inputs
are visible skips; `--strict` fails on missing selected prerequisites. Conditional pytest skips
are reported separately. Run full suites one at a time, with `TMPDIR` outside the source checkout.

Full CPU reproduction and legacy-source regression tests need the original source bundle and raw evidence described in
[REPRODUCIBILITY.md](docs/REPRODUCIBILITY.md) and the separate baseline environment:

```bash
python3 -m venv .venv-cheap-baselines
.venv-cheap-baselines/bin/python -m pip install -r configs/cheap_baseline_requirements.txt pytest
python3 scripts/restore_audit_history.py --bundle /path/to/audit-source-history-2026-11-22.bundle
EVIDENCE_ROOT=/path/to/restored-evidence bash scripts/reproduce_cpu.sh --strict
```

The local default evidence directory is `../materials/artifacts/decision-study`. Original archives
and prepared inputs remain outside Git; the guide explains how to obtain and verify them.
Study 4's complete text-head refit and the budget-serving raw-trace audit have separate commands in
the guide. The seven-step driver does not independently regenerate embeddings or rerun GPU models.

Manuscript compilation is optional and requires separately supplied TeX source:

```bash
bash scripts/reproduce_cpu.sh --strict --only paper --paper-dir ../materials/paper
```

Adding `--paper-dir` to the full command includes this additional check. Compilation uses a
temporary copy. The result-figure generator is `analysis/figures/make_figures.py`; its inputs and
expected outputs remain in Git. [records/BUNDLE_INDEX.json](records/BUNDLE_INDEX.json) identifies
every accepted raw archive by SHA-256, and [ARTIFACTS_ZH.md](docs/ARTIFACTS_ZH.md) explains restoration.

## Running the GPU experiments

Each GPU run used one NVIDIA L40S (48 GB) with 100 GB of host RAM in a Slurm allocation,
driven from a code-server terminal on the node. The node runs a clean checkout pinned to one commit
and reuses an existing runtime directory that holds the environments and weights:

```bash
git clone https://github.com/jzdscience/e6998_decision_models.git decision-study-src
cd decision-study-src
python3 scripts/restore_audit_history.py --bundle /path/to/audit-source-history-2026-11-22.bundle
git checkout --detach <commit>
<runtime-root>/.venv-controller/bin/python scripts/prepare_node_checkout.py \
  --runtime-root <runtime-root> --expected-commit <commit>
```

| Study | Entry point | Runbook |
|---|---|---|
| Study 1: three 4B models on CLINC and SQuAD, closed-loop serving | `bash scripts/run_with_cuda_tools.sh {smoke,startlux_full,qwen_test,benchmark}`, then `python -m decision_study {evaluate,export}` | [docs/QUICKSTART_ZH.md](docs/QUICKSTART_ZH.md) |
| Study 2: routing on a fresh SQuAD holdout, open-loop serving | `bash scripts/run_v2.sh pipeline --v1-dir ... --output-dir ...` | [docs/CONTINUE_V2_ZH.md](docs/CONTINUE_V2_ZH.md) |
| Study 3: ANLI with 4B and 9B fallbacks | `bash scripts/run_v3.sh start` | [docs/RUN_V3_ZH.md](docs/RUN_V3_ZH.md) |
| Study 4: ANLI learnability (67,311 formal predictions, accepted 15 Nov; no continuation needed) | `bash scripts/run_learnability.sh <runtime-root>` at fixed release `41dfb754` | [docs/RUN_ANLI_LEARNABILITY_RHEL8_ZH.md](docs/RUN_ANLI_LEARNABILITY_RHEL8_ZH.md) |
| Budget-serving follow-up: StartLux-4B → StartLux-9B cascade with and without an online 10% cap on the 1,737 Study 4 dev items (60 cells, 269,195 offers, accepted 18 Nov; no continuation needed) | `bash scripts/run_budget_serving.sh <runtime-root>` at fixed release `cb817901` | [docs/RUN_BUDGET_SERVING_ZH.md](docs/RUN_BUDGET_SERVING_ZH.md) |
| CLINC CPU baselines | `bash scripts/run_cheap_baseline_suite.sh <runtime-root>` | [docs/RUN_CHEAP_BASELINES_ZH.md](docs/RUN_CHEAP_BASELINES_ZH.md) |
| CPU/GPU service study and StartLux-9B size control | `bash scripts/run_followup_suite.sh <runtime-root> [--new-allocation]` | [docs/RUN_FOLLOWUPS_ZH.md](docs/RUN_FOLLOWUPS_ZH.md) |
| 9B serving follow-up: StartLux-4B, StartLux-9B and a 4B → Qwen3.5-9B cascade on ANLI | `bash scripts/run_upgrade_study.sh <runtime-root> --preflight-only`, then without the flag | [docs/RUN_UPGRADE_STUDY_ZH.md](docs/RUN_UPGRADE_STUDY_ZH.md) |
| Direct-accuracy matrix completion: the 8 previously unmeasured LLM cells of Table 2, 20,400 test predictions (accepted 2026-11-11; the LLM rows need no further run) | `bash scripts/run_direct_matrix.sh <runtime-root>` (preflight, collection, evaluation and export; `--preflight-only`, `--resume`, `--new-allocation`) | [docs/RUN_DIRECT_MATRIX_ZH.md](docs/RUN_DIRECT_MATRIX_ZH.md) |
| SQuAD/ANLI CPU completion: the 12 SQuAD and ANLI cells of the CPU rows, 36,800 test predictions on a local CPU without GPU or node (accepted 2026-11-11) | `bash scripts/run_cpu_matrix.sh run --output-dir <new-dir> ... --stop-after fit`, then `evaluate`, `audit`, `bundle` | [docs/RUN_CPU_MATRIX_ZH.md](docs/RUN_CPU_MATRIX_ZH.md) |

Every run exports a result bundle. A result is reported only after the bundle has been archived by
SHA-256, re-scored by an independent audit script and added to the bundle index. Policies and
thresholds are frozen before holdout predictions, and holdout gold stays sealed until evaluation.

## Troubleshooting

[docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) covers the failures met during the project: Slurm
out-of-memory kills, session deadlines, CUDA toolchain mismatches, port checks, iCloud placeholder
files, git lock files, oversized result bundles, zsh glob errors and LaTeX on BasicTeX.

## Documentation

[docs/README.md](docs/README.md) indexes the protocols, runbooks and history. Most protocol and runbook
documents are written in Chinese. [docs/CURRENT_STATE.md](docs/CURRENT_STATE.md) is the current
project status and [docs/EXPERIMENT_LOG.md](docs/EXPERIMENT_LOG.md) the full experiment log.
