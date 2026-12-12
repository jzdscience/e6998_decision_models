# Reproducing the reported numbers

This guide describes the current `main` branch. The source repository contains the experiment
harness, frozen protocols, analysis and audit code, tests, selected accepted reports, portable Lab
evidence and source-identity manifests. The manuscript and presentation are supplied separately.
See [WORKSPACE_LAYOUT.md](WORKSPACE_LAYOUT.md) and [RESULTS_MAP.md](RESULTS_MAP.md) for file boundaries
and the source of each paper table and figure.

## 1. Source and external inputs

The public review repository starts from a new root commit. `decision_study/`, `configs/`,
`scripts/`, `tests/`, technical `docs/`, selected `reports/`, `records/`, `analysis/` and `notebooks/`
are included in Git. The original audits check exact historical source identities, so their
Git objects are supplied in `audit-source-history-2026-11-22.bundle` outside Git, alongside the raw
result archives. Its SHA-256, size and ten required commits are pinned in
[AUDIT_SOURCE_HISTORY.json](../records/AUDIT_SOURCE_HISTORY.json).

Before running the complete tests, original audits, or a historical GPU checkout, restore it once:

```bash
python3 scripts/restore_audit_history.py --bundle /path/to/audit-source-history-2026-11-22.bundle
```

Omitting `--bundle` uses the local default `../materials/artifacts/audit-source-history-2026-11-22.bundle`.
The script verifies a private copy, checks that the bundle is self-contained, and imports Git objects
without creating refs or changing HEAD, the index or working-tree status. Re-run it after Git garbage
collection if old objects are pruned. The new `main` history stays independent of those objects.
Request this bundle from the project team with the original result archives. The demo and portable
Lab/figure checks below work without it, and so does standalone `pytest`, in which the tests that
need raw evidence skip and name the missing input ([TESTING.md](TESTING.md#skipped-tests)). The restoration
is needed for the original-source audits and for checking out a historical commit on a GPU node.

Raw answers, predictions, serving traces, prepared/sealed data, model weights, environments and
runtime logs remain outside Git. Request original result archives from the project team by their
filenames in [BUNDLE_INDEX.json](../records/BUNDLE_INDEX.json), retain the relative layout and
verify every SHA-256. Model checkpoints come from the public repositories at the revisions below.
The local evidence root is `../materials/artifacts/decision-study`; on another machine set
`EVIDENCE_ROOT` to the restored directory. [ARTIFACTS.md](ARTIFACTS.md) gives the prepared-data
and archive restoration instructions. The project does not publish the raw archives via GitHub.

## 2. Install, check and run the CPU demo

Python 3.11–3.13. These commands need no model weights or original result archives:

```bash
git clone https://github.com/jzdscience/e6998_decision_models.git
cd e6998_decision_models
python3 -m venv .venv-lab
.venv-lab/bin/python -m pip install -e '.[lab,test]'
.venv-lab/bin/python -m decision_study.lab check
bash scripts/run_lab.sh
```

Open http://127.0.0.1:7860; use `--port 7861` if needed and Ctrl-C to stop. `check` reports
`verified` and `model_calls: 0`. [SETUP.md](SETUP.md) covers the environments in detail and
[DEMO.md](DEMO.md) walks through the Lab.

For byte-identical figures and the isolated CPU-baseline tests:

```bash
.venv-lab/bin/python -m pip install -r analysis/requirements-figures.txt
python3 -m venv .venv-cheap-baselines
.venv-cheap-baselines/bin/python -m pip install -r configs/cheap_baseline_requirements.txt pytest
```

The plotting pins are in [analysis/requirements-figures.txt](../analysis/requirements-figures.txt):
matplotlib 3.11.2, numpy 2.5.4, fonttools 4.68.0 and pillow 12.3.0. fontTools subsets the embedded
fonts and Pillow writes the PNGs, so all four versions affect the bytes.
`python analysis/check_figure_pins.py` prints any mismatch. numpy 2.5.4 requires Python 3.12 or
later, so byte-identical figures need a Python 3.12 or 3.13 environment. With other versions the script
regenerates the figures but reports the byte comparison as a skip that names the mismatching
packages; strict mode fails on that skip. No GPU is needed for the tests and audits below.

## 3. CPU reproduction checks

```bash
bash scripts/reproduce_cpu.sh --strict --only lab,report-9b,figures
EVIDENCE_ROOT=/path/to/restored-evidence bash scripts/reproduce_cpu.sh --strict
```

The first command needs only the clone and plotting dependencies. The second runs all seven default
checks and needs the raw inputs listed below. Outputs go to a temporary directory. Run full suites
serially: integration tests bind fixed fake-service ports. Keep `TMPDIR` outside the repository.
`--strict` fails if a selected step or explicit prerequisite is skipped. Pytest's platform,
optional-dependency and optional-archive skips remain visible and are reported separately.

| Step | What is checked | Additional inputs |
|---|---|---|
| `tests` | CPU suite and separately pinned CLINC baseline tests | Both environments; conditional tests may use local archived inputs |
| `lab` | Portable V1–V3, follow-up, matrix, learnability and budget evidence; latter bundles are rebuilt byte for byte | None |
| `audits-1106` | Service and size-control receipts, including raw metrics and runtime checks | Original 11/6 bundles and V1 CLINC gold |
| `audits-9b` | 2,097 integrity checks, all 36 serving cells and rebuilt Lab follow-up evidence | 9B, Study 3 and size-control bundles, sealed gold and Git commit `7c81947` |
| `report-9b` | Accepted 9B report tables and figure | Plotting pins |
| `figures` | Six result figures regenerated from tracked accepted summaries and compared byte for byte | Plotting pins; code in `analysis/figures/` |
| `audits-learnability` | Original Study 4 raw-answer/metric audit replayed from fixed Git source | Original compact ZIP and Git commit `41dfb754` |

`audits-learnability` re-parses answers and recomputes metrics/intervals from frozen scores. Complete
text-head refitting from the returned embedding supplement is a separate audit below; embeddings
are not regenerated from model weights. The budget-serving trace audit also runs separately.

The manuscript is optional. Its source directory must be explicitly supplied:

```bash
bash scripts/reproduce_cpu.sh --strict --only paper --paper-dir ../materials/paper
# Include manuscript compilation alongside all seven default checks:
bash scripts/reproduce_cpu.sh --strict --paper-dir ../materials/paper
```

The `paper` check requires `main.tex`, its supporting files, `pdflatex` and `bibtex`. It compiles a
temporary copy and rejects unresolved references or overfull boxes. Relative `--paper-dir` paths
are resolved from the caller's working directory. `--only paper` without that argument is an error.

## 4. Pinned models, data and settings

| Model | Hugging Face repository | Revision |
|---|---|---|
| Kev-4B v1.0 | `jaredpalmer/kev-4b` | `139fdd94f1b6a6ad80cc15e08fcb99cac885a101` |
| StartLux-Decision-v1.1 4B Instant | `startlux-models/StartLux-Decision-v1.1-4B-Instant` | `416088f77cfce09633906a3675c7cd2e5dabcf10` |
| StartLux-Decision-v1.1 9B Instant | `startlux-models/StartLux-Decision-v1.1-9B-Instant` | `18a17f734966b213b2f00fa9c915e8b9af2a9b20` |
| Qwen3.5-4B | `Qwen/Qwen3.5-4B` | `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a` |
| Qwen3.5-9B | `Qwen/Qwen3.5-9B` | `c202236235762e1c871ad0ccb60c8ee5ba337b9a` |
| all-MiniLM-L6-v2 | `sentence-transformers/all-MiniLM-L6-v2` | `1110a243fdf4706b3f48f1d95db1a4f5529b4d41` |

StartLux and Qwen ran in vLLM 0.31.0 in BF16 with an 8,192-token limit, no truncation and prefix caching disabled;
Kev ran on its official PyTorch serving stack (`configs/runtime_defaults.json`). The GPU memory share (vLLM's memory
utilisation per engine) differs by study:

- 0.40 per model in Study 1, Study 2 and the service study, also when two models were resident
  (`configs/runtime_defaults.json`, `configs/service_study_protocol.json`);
- 0.80 for the one-model-at-a-time 9B collections of Study 3, the size control, the matrix completion and Study 4
  (`configs/v3_protocol.json`, `configs/size_control_protocol.json`, `configs/direct_matrix_protocol.json`,
  `configs/anli_learnability_full_protocol.json`), with engines capped at 64 sequences in the last two;
- 0.40 for StartLux-4B and 0.50 for each 9B engine in the 9B serving follow-up (`configs/upgrade_study_protocol.json`);
- 0.90 for each direct model and 0.40 + 0.50 for each cascade in the budget-serving follow-up
  (`configs/budget_serving_protocol.json`).

Dataset sources are pinned by SHA-256 in each study's preparation code and protocol, and splits are selected by
hashing sample IDs or normalised premises with a fixed seed: `6998-solo-v1` for Study 1 (`decision_study/data.py`),
`6998-solo-v2` for Study 2 (`decision_study/v2/data_v2.py`), 6998 for Study 3 (`configs/v3_protocol.json`) and
allocation seed 20261112 for Study 4 (`configs/anli_learnability_full_protocol.json`). The follow-up protocols also
record seed 6998. Bootstraps use seed 6998 in Studies 1–3
and the follow-ups and 20261113 in Study 4. The budget-serving arrival traces derive from seed 20261116
(`configs/budget_serving_protocol.json`).

## 5. Separate audits

Each of these reads raw bundles from the evidence root and runs without the project's evaluation code unless noted.

| Entry point | What it reproduces |
|---|---|
| [reports/followups-2026-11-06/audit/README.md](../reports/followups-2026-11-06/audit/README.md) | The service-study and size-control audits that the audits-1106 step reruns |
| [reports/upgrade-9b-serving-2026-11-09/audit/README.md](../reports/upgrade-9b-serving-2026-11-09/audit/README.md) | The integrity and raw-metric audits of the 9B serving follow-up from its original archives (the audits-9b step reruns them) |
| [reports/direct-matrix-2026-11-11/audit/README.md](../reports/direct-matrix-2026-11-11/audit/README.md) | Re-scores the 20 LLM matrix cells and 40 intervals from the original matrix archive with NumPy |
| [reports/cpu-matrix-2026-11-11/audit/](../reports/cpu-matrix-2026-11-11/audit/README.md) | Two standalone scripts: one re-scores the twelve CPU cells and 36 intervals from the archived CPU bundle, the other rebuilds the TF-IDF features from the training texts and replays all 36,800 probabilities from the saved parameters |
| [reports/learnability-2026-11-15/audit/README.md](../reports/learnability-2026-11-15/audit/README.md) | The independent Study 4 acceptance scripts, which re-parse all 67,311 raw answers and recompute every reported metric and both bootstrap families |
| `scripts/reproduce_learnability_refit.py` | Refits all 12 Study 4 configurations on a CPU from the 176 matrices of the embedding supplement, compares every decision and metric with the frozen records and checks the coefficients with an independent Newton solver. It verifies the matrices against their frozen hashes and does not regenerate them from the MiniLM weights. Command and prerequisites: [reports/learnability-refit-2026-11-18/README.md](../reports/learnability-refit-2026-11-18/README.md#reproduce-the-refit) |
| `scripts/audit_budget_serving_return.py` | Recomputes every budget-serving value from the raw traces, ledgers, fallback journals and gold of that archive, using only the standard library and NumPy. Command: [reports/budget-serving-2026-11-18/README.md](../reports/budget-serving-2026-11-18/README.md#reproduce-the-audit) |

## 6. Accepted result bundles

These are the bundles behind the paper's results, in the order of the studies. The full index, including pilot and
diagnostic bundles, is [records/BUNDLE_INDEX.json](../records/BUNDLE_INDEX.json).

| Study | Archive under the evidence root | SHA-256 | Source |
|---|---|---|---|
| Study 1 predictions | `records/bundles/formal-experiment-20261102-181054-be748917f2f2.zip` | `be748917f2f2184e3a7d3468b4fa222e7d1b77c0abbba863fce64f395c1840e7` | frozen V1 source |
| Study 1 closed-loop serving | `records/bundles/benchmark-complete-20261102-210735-72138989815c.zip` | `72138989815c042223cf990517bb32306aec692fe3278055e40d88571fd1f4e8` | frozen V1 source |
| Study 2 | `records/bundles/v2-complete-20261103-082852-f340f4b159cb.zip` | `f340f4b159cb21a0df35a6386db1800e263e85fc012ff85cd2449e7d21f2cdec` | V2 release |
| Study 3 | `records/bundles/v3-return-20261103-232529-a8d0dc672d83.zip` | `a8d0dc672d83c3edcb85d005e66fa4b3d000132729f98f0beaab6865dfc57a9e` | V3 release |
| TF-IDF-400 baseline (CLINC) | `records/bundles/light-baseline-20261105-064105-7fcd28785a06.zip` | `7fcd28785a06bf235ee46ca829e4d839cf88743894c5b965cc3e04fcb215414f` | `797aff1` |
| TF-IDF-1600 and MiniLM baselines (CLINC) | `records/bundles/cheap-baselines-20261105-073350-7f00178c7bd1.zip` | `7f00178c7bd1d86eeeb121929131447675d0053c10072f687f88d7e3ae77b2be` | `1b70899` |
| CPU/GPU service study | `records/bundles/service-complete-20261106-d212c130c707.zip` | `d212c130c707a30fc9b99be759e0ec4386000b21fca0792dbe2867b619e0998b` | `8b5370d` |
| StartLux-9B size control | `records/bundles/size-control-complete-20261106-f427f7762bac.zip` | `f427f7762bac745d9316cb02195c09f98ab551794de1da047509be7f9fe7d1ed` | `8b5370d` |
| 9B serving preflight | `records/bundles/upgrade-preflight-r4-20261109-8adafb29ff45.zip` | `8adafb29ff4501e55c4a5c3e9572d97a63a5e6d82e63cf862d86b54d14589ce3` | `7c81947` |
| 9B serving follow-up | `records/bundles/upgrade-formal-20261109-9baeca3eb7f8.zip` | `9baeca3eb7f84a86fdc1f63bc16114c1a91c756bbefe323840152d7901f91be7` | `7c81947` |
| Direct-accuracy matrix (8 new cells) | `records/bundles/direct-matrix-formal-20261112-045015-689c0b68f5cb.zip` | `689c0b68f5cb4fa094568ece96aea064e32de58aa8b78eea469db17a7e6875a2` | `4b4e38a` |
| CPU completion (12 cells) | `records/bundles/cpu-matrix-formal-20261112-89bf19f06b31.zip` | `89bf19f06b31545246650467ce65acd1c3428364ae6a6e7f440d89739ce17d9a` | 22 source files under `code/` in the bundle |
| Study 4 (ANLI learnability) | `records/bundles/anli-learnability-complete-20261115-08d88006855a.zip` | `08d88006855aef956bac8722293e24f333afd6cb4249f400dd9393cdf9649874` | `41dfb75` |
| Study 4 embedding supplement | `records/bundles/learnability-embeddings-20261118-b1db99604470.zip` | `b1db99604470463184c7ffda38e07e1f0858dd4db6050d9bc9d39e0ec4f687d5` | `41dfb75` |
| Budget-serving follow-up | `records/bundles/budget-serving-complete-20261118-a7ea868624ab.zip` | `a7ea868624abb356b9dc627bd180610f7098a890199ac5f2d001edb58225f939` | `cb81790` |

The direct-accuracy matrix bundle holds the 20,400 predictions of its eight new cells and reference copies of the 12
earlier cells, whose source bundles are listed above. The CPU completion bundle carries its 22 hash-checked source
files under `code/` because that implementation was uncommitted when it ran. The compact Study 4 bundle binds its 176
embedding matrices by SHA-256 and omits their bytes; the supplement carries those matrices, and their hashes match the
bindings. Study 2's report keeps a sensitivity analysis restricted to rounds r1 and r2, because its three r0 cascade
cells ran on a different L40S from the other 33 cells ([reports/v2-complete-2026-11-03/README.md](../reports/v2-complete-2026-11-03/README.md)).

## 7. The Decision Lab

`bash scripts/run_lab.sh` serves the CPU-only Decision Lab on localhost. It reads only the portable evidence under
`reports/decision-lab-*` and never calls a model. It replays recorded cases from Studies 1–3 (the V1–V3 tabs), shows
the four earlier follow-ups and the completed direct-accuracy matrix with its 20 LLM and 16 CPU cells on their
original test denominators, and presents Study 4's 12 frozen router configurations through 48 saved results, indexed
by routing mode (offline quota or frozen threshold) and population (eligible dev or train-source holdout), together
with the status of the full Study 4 refit. Its Budget serving tab shows all 60 measured cells by rate and SLO with the
ledger accounting. The V1 tab's threshold explorer recomputes coverage, risk and cascade previews from recorded
predictions and leaves the frozen results unchanged. `python -m decision_study.lab check` rebuilds the learnability and budget-serving bundles from tracked accepted files
and compares them byte for byte. Usage notes and a walkthrough are in [DEMO.md](DEMO.md).

## 8. GPU experiments

The GPU studies cannot be rerun from a source checkout alone, because they ran in single-GPU Slurm allocations, each
with one NVIDIA L40S, using runtime directories with absolute-path bindings on the node. The entry points and per-study setup pages are listed in the
[README](../README.md#running-the-gpu-experiments). [TROUBLESHOOTING.md](TROUBLESHOOTING.md) covers the failures met
during the project.
