# Scripts

Files marked **bound** are hashed by `SOURCE_SHA256.json` or a V2/V3 release manifest; keep their
path and bytes. Node commands run from a pinned checkout with the existing runtime root (see the
top-level README).

## Local, CPU only

| Script | Purpose |
|---|---|
| `reproduce_cpu.sh` | All CPU checks: tests, Lab evidence, the 11/6 and 9B serving audits, the 9B report tables and figure, result figures and the Study 4 audit; optional manuscript build with `--paper-dir` (`--strict` fails on missing selected inputs, `--only <step>` selects a step) |
| `run_lab.sh` | Start the Decision Lab at `http://127.0.0.1:7860` (`--port` to change) |

## GPU node: experiment entry points

| Script | Study |
|---|---|
| `run_with_cuda_tools.sh` and its helper `run_with_cuda_tools.py` (helper **bound**) | Study 1 jobs (`smoke`, `startlux_full`, `qwen_test`, `benchmark`) with the isolated CUDA 13.0 toolchain |
| `run_with_vllm_tools.sh` | Earlier Study 1 launcher that only puts the installed build tools on `PATH` |
| `run_v2.sh` **bound** | Study 2: `init-runtime`, `pipeline`, `benchmark`, `evaluate`, `export` |
| `run_v3.sh` **bound** | Study 3: `start` (resumable) |
| `run_light_baseline.sh` | TF-IDF-400 CLINC baseline |
| `run_cheap_baselines.sh`, `run_cheap_baseline_suite.sh` | TF-IDF-1600 and MiniLM baselines; the suite also prepares the pinned CPU environment |
| `run_service_study.sh`, `run_size_control.sh` | CPU/GPU service study and StartLux-9B size control, one at a time |
| `run_followup_suite.sh` | Both follow-ups in sequence; reads the Slurm time left (`--new-allocation` after a new session) |
| `run_upgrade_study.sh` | StartLux-9B serving-cost study: `--preflight-only` first, then the full run (`--resume-interrupted`, `--new-allocation`, `--retry-preflight`) |
| `run_direct_matrix.sh` | Direct-accuracy matrix completion (8 cells; accepted 11 November 2026): one command runs prepare, runtime binding, preflight, collection, evaluation and export; `--preflight-only` stops after the preflight; `--resume`, `--new-allocation`, `--retry-preflight`. Refuses to run from the runtime root or a dirty checkout |
| `run_vm.sh` **bound** | Original Study 1 batch entry: all jobs, then evaluation (`JOB=all bash scripts/run_vm.sh`) |
| `prepare_node_checkout.py` | Connect a pinned Git checkout to the existing runtime root and verify the prepared data |

## Release identity and runtime tooling

| Script | Purpose |
|---|---|
| `verify_v2_release.py`, `verify_v3_release.py` **bound** | Read-only check of the node's files against the V2/V3 release manifests |
| `build_v3_release.py` **bound** | Builds the additive V3 package and its manifest |
| `package_release.py` **bound** | Source-only handoff archive for V1 (uses `SOURCE_SHA256.json`, `VALIDATION.md`) |
| `bootstrap_models.py` **bound** | Install environments and download pinned weights on a Linux CUDA machine |
| `model_probe.py` **bound** | Probe run inside the model environment |
| `cuda_toolchain_preflight.py` **bound** | Verify the isolated CUDA 13.0 toolkit with a FlashInfer sampling compile |
| `prepare_cuda_toolkit.py` **bound** | Install the hash-pinned CUDA toolkit into an isolated directory |
| `build_notebooks.py` **bound** | Build the two thin V1 notebooks in `notebooks/` |

## Historical repairs (Study 1, 31 Oct to 1 Nov)

| Script | Purpose |
|---|---|
| `recover_kev.sh` **bound**, `cleanup_legacy_cache.py` **bound** | Kev `Python.h` incident and removal of three legacy caches |
| `recover_startlux.sh`, `repair_startlux_reference.py` | Missing reference-only dependencies for StartLux; receipt in `records/patches/` |

## Current follow-ups and analysis

| Entry point | Purpose |
|---|---|
| `run_cpu_matrix.sh` | Fixed SQuAD/ANLI CPU classifier fits and evaluation |
| `run_learnability.sh` | Study 4 collection, frozen router fitting and evaluation |
| `run_budget_serving.sh` | Accepted online budget-serving protocol |
| `audit_learnability_return.py` | Replay the original Study 4 audit from its fixed Git commit |
| `reproduce_learnability_refit.py` | Refit from the hash-pinned embedding supplement |
| `audit_budget_serving_return.py` | Independently reconstruct service metrics from the accepted raw archive |
| `../analysis/figures/make_figures.py` | Generate the six result figures from tracked accepted summaries |
| `../analysis/results_tables.py` | Print paper Table 2, the Study 1 primary endpoint and the budget-serving medians from tracked files |
| `../analysis/check_figure_pins.py` | Report plotting packages whose versions differ from `analysis/requirements-figures.txt` |

`reproduce_cpu.sh` runs seven experiment/analysis checks by default. Include the external manuscript
with `--paper-dir ../materials/paper`; compile it alone with `--only paper --paper-dir ../materials/paper`.
See `docs/REPRODUCIBILITY.md` for the inputs and boundaries of each check.

`restore_audit_history.py` verifies the external bundle pinned by `records/AUDIT_SOURCE_HISTORY.json` and imports historical objects without adding refs. Run it before the full tests or original-source audits in the new public repository.
