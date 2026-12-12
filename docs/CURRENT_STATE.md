# Current state

This page records the state on 2026-11-22 (America/Los_Angeles), when the course source integration and the
pre-release verification were complete.

## Research and evidence

Study 1 (V1), Study 2 (V2), Study 3 (V3), Study 4 and the follow-up studies in the table below are accepted. Their
reports are in [reports/](../reports/), acceptance receipts are in [records/](../records/), and every accepted archive is
listed in [records/BUNDLE_INDEX.json](../records/BUNDLE_INDEX.json). The reorganisation of 2026-11-22 ran no new GPU
experiment and changed no frozen scientific source, configuration, raw result or accepted metric. The setup and results
of each study are described in [EXPERIMENTS.md](EXPERIMENTS.md), reproduction scope and boundaries in
[REPRODUCIBILITY.md](REPRODUCIBILITY.md), and the source of each paper table and figure in
[RESULTS_MAP.md](RESULTS_MAP.md).

| Study | Accepted | Report folder |
|---|---|---|
| Study 1: three 4B models on CLINC150 and SQuAD 2.0, with closed-loop serving | 2026-11-02 | [formal-2026-11-02](../reports/formal-2026-11-02/), [benchmark-2026-11-02](../reports/benchmark-2026-11-02/) |
| Study 2: routing on a fresh SQuAD 2.0 holdout, with open-loop serving | 2026-11-03 | [v2-complete-2026-11-03](../reports/v2-complete-2026-11-03/) |
| Study 3: ANLI with Qwen3.5-4B and Qwen3.5-9B fallbacks | 2026-11-03 | [v3-complete-2026-11-03](../reports/v3-complete-2026-11-03/) |
| CLINC150 CPU baselines (TF-IDF and MiniLM) | 2026-11-04 | [light-baseline-2026-11-04](../reports/light-baseline-2026-11-04/), [cheap-baselines-2026-11-04](../reports/cheap-baselines-2026-11-04/) |
| CPU/GPU service study and StartLux-9B size control | 2026-11-07 | [followups-2026-11-06](../reports/followups-2026-11-06/) |
| 9B serving follow-up | 2026-11-10 | [upgrade-9b-serving-2026-11-09](../reports/upgrade-9b-serving-2026-11-09/) |
| Direct-accuracy matrix completion (eight LLM cells) | 2026-11-11 | [direct-matrix-2026-11-11](../reports/direct-matrix-2026-11-11/) |
| SQuAD and ANLI CPU baselines (twelve cells) | 2026-11-11 | [cpu-matrix-2026-11-11](../reports/cpu-matrix-2026-11-11/) |
| Study 4: ANLI routing learnability | 2026-11-15 | [learnability-2026-11-15](../reports/learnability-2026-11-15/) |
| Online budget serving | 2026-11-18 | [budget-serving-2026-11-18](../reports/budget-serving-2026-11-18/) |
| Study 4 full text-head refit | 2026-11-18 | [learnability-refit-2026-11-18](../reports/learnability-refit-2026-11-18/) |

## Where things live

1. The active source is the public repository `jzdscience/e6998_decision_models`, which starts from one new root commit.
   The course version is tagged `course-submission-2026-11-22`.
2. Material outside Git sits in a separate materials folder with the subfolders `paper/`, `presentation/`, `course/`,
   `references/`, `notes/`, `artifacts/` and `archive/`. The manuscript and course material are managed there.
3. The raw evidence root is `artifacts/decision-study` inside that folder; its internal relative paths and file bytes
   are unchanged. Other machines point `EVIDENCE_ROOT` at a restored copy ([ARTIFACTS.md](ARTIFACTS.md)).
4. The historical local validation trees and four old Git worktrees are in `archive/validation-2026-11-22`, with their
   worktree paths repaired.
5. The original repository and its Git history are in `archive/legacy-repo-2026-11-22`; the historical source commits
   are also distributed as a SHA-pinned external bundle.
6. The pre-migration source backup, its hashes and the per-file move map are in `archive/migration-2026-11-22`.

[WORKSPACE_LAYOUT.md](WORKSPACE_LAYOUT.md) defines the boundary between Git content, external raw evidence and paper
material. The earlier working copies `decision_study_repo/` and `solo-experiments-2026-10-30/decision-study` are
historical locations, and paths in records that describe old runs keep their original form. The full pre-migration text
of this page is saved in the materials folder as `notes/history/pre-reorganization-CURRENT_STATE.md`. The GPU node's
runtime directory stayed in place ([GPU_NODE.md](GPU_NODE.md)).

## Entry points

```bash
.venv-lab/bin/python -m decision_study.lab check
bash scripts/run_lab.sh
python3 scripts/restore_audit_history.py --bundle <bundle-dir>/audit-source-history-2026-11-22.bundle
bash scripts/reproduce_cpu.sh --strict
```

The default CPU reproduction runs seven experiment and analysis steps, and the full audits need the external evidence.
The manuscript build is added with an explicit paper directory:

```bash
bash scripts/reproduce_cpu.sh --strict --paper-dir <paper-dir>
```

Figure source and its pinned dependencies are in `analysis/`. The paper's availability paragraph was updated for the
external storage and the earlier draft was archived; the paper's experiment tables, figures and scientific conclusions
were left unchanged.

## Release verification (2026-11-22)

1. In a fresh clone with fresh environments the seven strict CPU checks passed, with 1,050 tests passed, 22
   conditionally skipped and 64 subtests passed. The separate baseline environment passed 65 tests, and the
   audit-history restore script passed its 6 standalone tests.
2. The clone's reachable history was the single new root commit both before and after the historical source was
   restored, and all 10 historical commits were verified.
3. The Lab check and the figure checks passed without the materials folder. The local demo answered with HTTP status
   200, four of its interactive endpoints were checked, and the original encoder cache passed its smoke check.
4. After the migration, all 30 original ZIP archives matched their SHA-256, and 332 frozen experiment source,
   configuration and result files were identical to their pre-migration bytes.
5. The paper's links point to the new public repository, and the PDF has 20 pages.

The receipt [course-release-2026-11-22-acceptance.json](../records/course-release-2026-11-22-acceptance.json) records
these checks, and the actual SHA of the remote `main` and of the tag is the one GitHub and the local publication check
record show. Its two recorded limits are that raw archives, prepared data, model weights and the historical source
bundle are outside Git, and that the seven CPU steps replay Study 4's fixed-source metrics without rerunning the
separately accepted full text-head refit.

## Changes since the release of 2026-11-22

1. On 2026-12-07 the Decision Lab gained the Serving animation tab, which draws the five serving
   studies from tracked report files (`decision_study/lab/serving_animation.py`).
2. On 2026-12-11 the documentation became English-only. The Chinese protocols, runbooks, reviews
   and reports were removed from the branch and remain at tag `course-submission-2026-11-22`; their
   content is carried by [EXPERIMENTS.md](EXPERIMENTS.md), the report `README.md` files,
   [ARTIFACTS.md](ARTIFACTS.md) and [GPU_NODE.md](GPU_NODE.md).
3. The same day the node-recovery rehearsal tests stopped depending on the host's free disk space,
   two test files became valid Python 3.11, every test module was marked `unit` or `integration`,
   and `analysis/requirements-figures.txt` gained the fontTools and Pillow pins that byte-identical
   figures need. A results notebook, `analysis/results_tables.py`, a GitHub Actions workflow and
   the tutorial documents listed in [README.md](README.md) were added.

No new experiment was run, and no frozen source, configuration, raw result or accepted metric
changed. The history of runs and acceptances is in [EXPERIMENT_LOG.md](EXPERIMENT_LOG.md).
