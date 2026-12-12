# Troubleshooting

Failures met while running this project, with the cause and the fix that worked. The first section
covers installing and running the CPU parts on a reviewer's machine; the others cover the GPU node
and macOS. Node commands assume the runtime root `<root>` (on our node
`/home/<user>/e6998/decision-study`) and its controller environment `<root>/.venv-controller`.

## Installing and running the CPU parts

### `ERROR: Package 'decision-study' requires a different Python: 3.14.3 not in '<3.14,>=3.11'`

The package supports Python 3.11–3.13, and current Homebrew installs 3.14 as `python3`. Install a
supported interpreter next to it and create the environment with that interpreter by name:
`brew install python@3.13 && python3.13 -m venv .venv-lab`, or
`uv python install 3.13 && uv venv --python 3.13 .venv-lab`. See [SETUP.md](SETUP.md).

### `run_lab.sh` asks you to create the environment although `.venv-lab` exists

The script runs `.venv-lab/bin/python` only if it is executable. After a Homebrew upgrade removes
the Python the environment was built with, `.venv-lab/bin/python` becomes a dangling symlink
(`ls -l .venv-lab/bin/` shows a target under `/opt/homebrew/opt/python@3.13` that no longer exists,
and running it prints `no such file or directory`). This happened on the authors' Mac on
2026-12-11. Move the old environment aside (`mv .venv-lab .venv-lab.old`) and recreate it with an
installed 3.11–3.13 interpreter as in [SETUP.md](SETUP.md); `.venv-cheap-baselines` needs the same
treatment.

### `ModuleNotFoundError: No module named 'gradio'` or `No such kernel named python3`

The Lab needs the `lab` extra and notebook execution needs the `notebook` extra in the same
environment: `.venv-lab/bin/python -m pip install -e '.[lab,test,notebook]'`.

### `byte comparison of figures needs analysis/requirements-figures.txt versions: fonttools 4.69.1 (pinned 4.68.0)`

`scripts/reproduce_cpu.sh` reports this as a skip, or as a failure with `--strict`. The figures
were regenerated, but their bytes depend on the plotting stack: matplotlib draws, fontTools subsets
the embedded fonts and Pillow writes the PNGs. Install the pins with
`.venv-lab/bin/python -m pip install -r analysis/requirements-figures.txt` and confirm with
`.venv-lab/bin/python analysis/check_figure_pins.py`, which prints nothing when all pins match.
Before 2026-12-11 the file pinned only matplotlib and numpy, so a fresh environment with
fontTools 4.69.1 produced six PDFs that differed from the tracked ones.

### `No matching distribution found for numpy==2.5.4`

The figure pins in `analysis/requirements-figures.txt` include numpy 2.5.4, which requires Python
3.12 or later. On Python 3.11, install the package and its extras without that file
(`pip install -e '.[lab,test]'`); everything runs, and `reproduce_cpu.sh` regenerates the figures
and reports the byte comparison as a skip. Use a 3.12 or 3.13 environment for the byte-identical
check.

### Node-recovery rehearsal tests fail with `Phase env-vllm needs about 30 GiB free`

Checkouts before 2026-12-11 let five rehearsals in `tests/test_recover_node_runtime*.py` read the
real free space of the machine running the tests. The rehearsal runner now reports 1 TiB (override
with `REHEARSAL_FREE_BYTES`), and `tests/conftest.py` disables bytecode files, which those
rehearsals reject inside their fixture checkout. Update to the current `main`.

### Node-recovery tests skip with `needs os.waitid with WNOWAIT`

The recovery tool for the GPU node supervises its child processes with `os.waitid(..., WNOWAIT)`,
which CPython provides on Linux and, from Python 3.13, on macOS. On macOS with Python 3.11 or 3.12
those tests skip; use Python 3.13 or Linux to run them. Before 2026-12-11 they failed instead.

### A test run stalls or fails while another test run is active

Integration tests bind fixed loopback ports and spawn local services. Run one test session at a
time, and keep `TMPDIR` outside the repository.

### Windows

The helper scripts are written in Bash, so on Windows use WSL 2 or start the Lab without the script:
`python -m decision_study.lab serve --port 7860` from an environment with the `lab` extra.

## On the GPU node

### The code-server session disappears while a run is loading models

Slurm killed the job for host memory (`sacct` shows `OUT_OF_MEMORY`); GPU memory was not the
limit. Request at least 64 GB of host RAM for the allocation; our runs used 100 GB. To confirm:
`sacct -j <jobid> --units=G --format=JobID,State%20,ExitCode,ReqMem,MaxRSS,Elapsed`.
Completed predictions survive; rerun the same command in the new allocation.

### `BLOCKED: Session deadline reached` (Study 1 controller)

The controller stops at the session end it recorded. In a new allocation run
`.venv-controller/bin/python -m decision_study session --renew-session --session-hours-left <H> --output-dir results/solo-v1`
with the remaining hours the platform shows, minus a margin.

### `BLOCKED: Renewal requires an explicitly acknowledged different Slurm job` (follow-up suite)

The suite reads the Slurm time left by itself and refuses to switch jobs silently. After opening a
new session, add `--new-allocation`. Study 2 uses
`bash scripts/run_v2.sh init-runtime --new-allocation --session-hours-left <H> ...`.

### `argument --session-hours-left: invalid float value: 'bash scripts/...'`

A `read -rp` prompt captured the next pasted command. Type the number directly on the command line.

### vLLM cannot find `ninja` while compiling

The environment had ninja, but the launch path did not include it. Start Qwen through
`bash scripts/run_with_vllm_tools.sh smoke`.

### Qwen sampling JIT fails: missing `nvcc`, CUDA 13.4 compiler against 13.0 headers, or missing `curand.h`

The node's default CUDA did not match the PyTorch/vLLM build. `bash scripts/run_with_cuda_tools.sh <job>`
prepares an isolated CUDA 13.0 toolchain with cuRAND (about 160 MB on first use) and leaves the
model environment unchanged. The repairs of 1–2 November 2026 are logged in
[EXPERIMENT_LOG.md](EXPERIMENT_LOG.md), with receipts in `records/patches/`.

### `BLOCKED: Model dependencies changed after installation` from a fresh Git checkout

The new checkout no longer exposed the old runtime's `decision-study==0.1.0` metadata, so the
dependency hash changed by one line. Fixed in commit `8b5370d` (`decision_study/runtime_compat.py`).
Do not edit the expected hashes.

### `BLOCKED: Could not verify that port 18120 is unused: timed out` (service study, CPU cells)

Check `ss -ltnp 'sport = :18120'` and `pgrep -a -u "$USER" -f 'decision_study|vllm|startlux'`. If both
print nothing, rerun the same command: completed cells are verified and skipped. If a process is
listed, report it before stopping anything.

### `BLOCKED: File differs from release: decision_study/artifacts.py` (V2 release check)

An older, already audited `artifacts.py` was present. The release verifier now accepts that
recorded version; preserve the file and rerun `scripts/verify_v2_release.py`.

### A result bundle is too large to upload

Copy the ZIP directly to the analysis machine. If only chat upload is available, split it with
`split_for_chat.py` and rebuild with `join_chunks.py` (in `transfer-tools/` beside this
repository; 19 MiB parts with per-part and whole-file SHA-256).

## On macOS

### Reads hang or time out on files under `~/Desktop` or `~/Documents`

Typical messages are `git status` failing with `mmap failed: Operation timed out`, or a ZIP read
that stalls. iCloud has evicted the file contents and left placeholders, and `ls -lO` shows
`dataless`. In Finder, choose Download Now or Keep Downloaded for the folder, or restore the files
from their archived ZIPs. Archive evidence by SHA-256 as soon as it arrives, because a file synced
from another Mac under the same name can replace the local copy first.

### `Unable to create '.git/index.lock': File exists`

Make sure no git process is running, then remove `.git/index.lock`. If `.git/index` itself is
missing, rebuild it from the last commit with `git reset --mixed`; the working tree is untouched,
and anything that was staged has to be staged again; `records/git-recovery-2026-11-04.json` documents one such recovery.

### A search in zsh reports zero matches for everything

An unquoted glob in a flag (`grep -rl --include=*.py ...`) makes zsh stop with
`no matches found` before grep runs. Quote the pattern: `--include='*.py'`.

### The Decision Lab port is taken

`bash scripts/run_lab.sh --port 7861`.

### The paper does not compile on BasicTeX (missing `phvb`, `pcrr8t` or `inconsolata`)

The manuscript is supplied separately from this repository. Its `main.tex` uses the non-review ACL
mode and falls back to Latin Modern typewriter, and its own build notes cover the missing fonts.
`bash scripts/reproduce_cpu.sh --only paper --paper-dir <manuscript-dir>` compiles a temporary
copy.
