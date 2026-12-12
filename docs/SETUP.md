# Environment setup

The Decision Lab, the test suite, the results notebook and the clone-only reproduction all run on
a CPU. The GPU experiments ran on a Slurm node with one NVIDIA L40S and
cannot be rerun from a clone alone; their environment is described at the end for completeness.

## 1. Requirements

| Item | Requirement |
|---|---|
| Operating system | macOS or Linux. On Windows, use WSL 2; the helper scripts are Bash. |
| Python | 3.11, 3.12 or 3.13 (`requires-python = ">=3.11,<3.14"` in `pyproject.toml`). |
| Disk | About 450 MB for `.venv-lab` (Gradio and its dependencies, such as pandas, take most of it); about 330 MB more for the optional CPU-baseline environment. |
| Network | Only for `pip install`. The Lab, tests and notebook make no network calls. |
| GPU, model weights, raw evidence | Not needed for anything in sections 2–5. |

Check your interpreter first:

```bash
python3 --version            # must print 3.11.x, 3.12.x or 3.13.x
```

Python 3.14 is rejected by pip with
`ERROR: Package 'decision-study' requires a different Python: 3.14.3 not in '<3.14,>=3.11'`.
If your default `python3` is 3.14 (current Homebrew), install 3.13 alongside it and use that
interpreter by name, for example `brew install python@3.13` followed by `python3.13 -m venv .venv-lab`,
or `uv python install 3.13` followed by `uv venv --python 3.13 .venv-lab`.

## 2. The Lab and test environment (`.venv-lab`)

From the repository root:

```bash
python3 -m venv .venv-lab
.venv-lab/bin/python -m pip install --upgrade pip
.venv-lab/bin/python -m pip install -e '.[lab,test]'
```

The package declares three optional extras in `pyproject.toml`:

| Extra | Installs | Needed for |
|---|---|---|
| `lab` | `gradio==6.31.0` | `bash scripts/run_lab.sh` and `python -m decision_study.lab serve` |
| `test` | `pytest>=8,<10` | the test suite |
| `notebook` | `nbformat`, `nbclient`, `ipykernel` | executing `notebooks/results_walkthrough.ipynb` and its execution test |

The core dependencies are `numpy>=2.0,<3` and `matplotlib>=3.9,<4`. The editable install also
provides two console commands, `decision-study` (the Study 1 CLI) and `decision-lab` (the Lab CLI).

## 3. Pinned plotting versions (byte-identical figures)

The tracked figures in `analysis/figures/` and `reports/upgrade-9b-serving-2026-11-09/figures/`
are compared byte for byte by `scripts/reproduce_cpu.sh`. That comparison needs the exact versions
in [analysis/requirements-figures.txt](../analysis/requirements-figures.txt):

```bash
.venv-lab/bin/python -m pip install -r analysis/requirements-figures.txt
.venv-lab/bin/python analysis/check_figure_pins.py     # prints nothing when every pin matches
```

matplotlib draws the figures, fontTools subsets the embedded fonts and Pillow writes the PNGs, so
each of the four pins (matplotlib 3.11.2, numpy 2.5.4, fonttools 4.68.0, pillow 12.3.0) changes
the output bytes. numpy 2.5.4 requires Python 3.12 or later, so the byte comparison needs a 3.12 or
3.13 environment; on Python 3.11 install the package without this file. With other versions the
figures are still regenerated, and the byte comparison is reported as a skip naming the
mismatching packages.

For the notebook, add the `notebook` extra:

```bash
.venv-lab/bin/python -m pip install -e '.[lab,test,notebook]' -r analysis/requirements-figures.txt
```

## 4. The CPU-baseline environment (`.venv-cheap-baselines`, optional)

The CLINC TF-IDF and MiniLM baselines use scikit-learn and ONNX Runtime, which are pinned in a
separate environment so they never touch the Lab environment:

```bash
python3 -m venv .venv-cheap-baselines
.venv-cheap-baselines/bin/python -m pip install -r configs/cheap_baseline_requirements.txt pytest
```

`scripts/reproduce_cpu.sh` runs `tests/test_cheap_baselines.py` and `tests/test_light_baseline.py`
in this environment when it exists and reports a skip otherwise. `BASELINE_PYTHON` selects a
different interpreter.

## 5. Verify the setup

```bash
.venv-lab/bin/python -m decision_study.lab check        # prints JSON with "status": "verified" and "model_calls": 0
.venv-lab/bin/python -m pytest -q -m unit               # about 400 tests, seconds
.venv-lab/bin/python -m pytest -q                       # the full suite, about 3 minutes
bash scripts/reproduce_cpu.sh --strict --only lab,report-9b,figures
```

The last command ends with `All checks that ran passed.` when the pins of section 3 are installed.
[TESTING.md](TESTING.md) explains the suite and [TROUBLESHOOTING.md](TROUBLESHOOTING.md) lists
the problems seen during installation.

## 6. Environment variables

| Variable | Read by | Effect |
|---|---|---|
| `EVIDENCE_ROOT` | `scripts/reproduce_cpu.sh` | Location of the restored raw evidence for the audit steps (default `../materials/artifacts/decision-study`). See [ARTIFACTS.md](ARTIFACTS.md). |
| `DECISION_PYTHON` | `scripts/reproduce_cpu.sh` | Interpreter for the checks (default `.venv-lab/bin/python`, then `.venv/bin/python`). |
| `BASELINE_PYTHON` | `scripts/reproduce_cpu.sh` | Interpreter for the CPU-baseline tests (default `.venv-cheap-baselines/bin/python`). |
| `DECISION_LAB_PYTHON` | `scripts/run_lab.sh` | Interpreter for the Lab (default `.venv-lab/bin/python`, then `.venv/bin/python`). |
| `TMPDIR` | tests and scripts | Keep it outside the repository; temporary checkouts and outputs go there. |
| `REHEARSAL_FREE_BYTES` | `tests/recover_node_runtime_runner.py` | Free space reported to the node-recovery rehearsals (default 1 TiB), so those tests never depend on the host's disk. |

## 7. The GPU environment (reference only)

Each GPU study ran in a Slurm allocation with one NVIDIA L40S (48 GB), and from 2026-11-01 with
100 GB of host RAM, from
a clean checkout pinned to one commit and an existing runtime directory that holds the controller
environment, one isolated environment per model and the model weights. StartLux and Qwen ran in
vLLM 0.31.0 in BF16 with an 8,192-token limit and prefix caching disabled; Kev-4B ran on its
official PyTorch serving stack ([configs/runtime_defaults.json](../configs/runtime_defaults.json)).
Model revisions, seeds and per-study GPU memory shares are listed in
[REPRODUCIBILITY.md](REPRODUCIBILITY.md#4-pinned-models-data-and-settings). Preparing a node,
restoring the runtime and handling allocations are covered in [GPU_NODE.md](GPU_NODE.md); the
commands for each study are in [EXPERIMENTS.md](EXPERIMENTS.md).
