# GPU node: checkout, runtime and recovery

All GPU runs used a Slurm GPU node with one NVIDIA L40S (48 GB), operated from a code-server terminal on the node, and
from 2026-11-01 on each allocation had 100 GB of host RAM. The node keeps one long-lived runtime directory,
`<runtime-root>`, with the controller environment, the model environments, the Hugging Face caches and each study's
output directory. Runtime metadata records these absolute paths, so the directory stays in place and is never copied
or renamed. Each experiment runs from a separate clean Git checkout, `<source-checkout>`, pinned to the full
40-character commit SHA `<commit>` named by the study's protocol or runbook. The study entry scripts are listed in the
[README](../README.md); this page covers the procedures that all studies share. Artifacts that live outside Git are
described in [ARTIFACTS.md](ARTIFACTS.md), and failures met on the node with their fixes in
[TROUBLESHOOTING.md](TROUBLESHOOTING.md).

## Layout on the node

| Path | Content |
|---|---|
| `<runtime-root>/.venv-controller/` | Controller environment (Python 3.11.5) used by every entry script; `bin/uv` is the original installer |
| `<runtime-root>/results/solo-v1/runtime/` | Study 1 (V1) runtime: `lock.json`, `installations.json` and `work/`, which holds the model environments `envs/vllm-0.31.0` and `envs/kev`, the caches `cache/huggingface` and `cache/uv`, the uv-managed CPython 3.12.8 in `python/` and the CUDA toolchains |
| `<runtime-root>/results/solo-v2/`, `results/solo-v3/` | Study 2 (V2) and Study 3 (V3) runs; `solo-v3/runtime-work/` holds the Qwen3.5-9B cache and builds |
| `<runtime-root>/results/aux-size-control-v1-r2/` | Size-control run, including the StartLux-9B snapshot (19G) |
| `<runtime-root>/results/aux-*/` | One output directory per later study, for example `aux-clinc-cheap-v1`, `aux-clinc-service-v1-r2`, `aux-anli-upgrade-service-v1-r2`, `aux-direct-matrix-v1`, `aux-anli-learnability-v1-r2` and `aux-anli-budget-serving-v1` |
| `<source-checkout>/` | Clean clone at `<commit>`, placed beside `<runtime-root>` |
| `<source-checkout>/.validation/node-checkout/receipt.json` | Receipt of the checkout preparation, ignored by Git |

The `vllm-0.31.0` environment serves StartLux and Qwen in separate processes, and `kev` holds the official Kev source
with its serving extra. Study 1 also used `startlux-reference`, the official StartLux Transformers reference; the
2026-11-11 recovery below did not restore it. Qwen jobs compile FlashInfer sampling kernels with an isolated CUDA 13.0
toolchain that `scripts/run_with_cuda_tools.sh` prepares (about 160 MB on first use). The runtime tree was about 89 GB.

## Procedure 1. First checkout

1. Pick `<source-checkout>` outside `<runtime-root>`; `git clone` stops if the target exists and is non-empty, and in
   that case check where the directory came from and keep it.
2. Bring `audit-source-history-2026-11-22.bundle` to the node when `<commit>` is a historical commit
   ([ARTIFACTS.md](ARTIFACTS.md) lists the ten commits it supplies).
3. Run this block in one terminal; it stops at the first failing command, and the plain HTTPS URL needs no SSH alias.

   ```bash
   (
     set -eu
     git clone --branch main https://github.com/jzdscience/e6998_decision_models.git <source-checkout>
     cd <source-checkout>
     python3 scripts/restore_audit_history.py --bundle <bundle-dir>/audit-source-history-2026-11-22.bundle
     git checkout --detach <commit>
     <runtime-root>/.venv-controller/bin/python scripts/prepare_node_checkout.py \
       --runtime-root <runtime-root> --expected-commit <commit>
   )
   ```

4. A successful run prints `READY <commit>`, then `Source:`, `Runtime:`, `Prepared files: N copied, M reused` and the
   scope line `Source/data verification only; no GPU, session initialization or experiment run.` A failed run prints
   `BLOCKED: <reason>`, exits with status 2 and leaves the files as they were.

`prepare_node_checkout.py` checks, in this order:

1. `--expected-commit` is a full lowercase SHA; the checkout is the repository root, its HEAD equals that SHA and
   `git status --porcelain=v1 --untracked-files=all` is empty.
2. The source and runtime roots are existing, non-symlink, distinct and non-overlapping directories.
3. The controller (`--python-bin`, default `<runtime-root>/.venv-controller/bin/python`) is executable and imports
   `decision_study` from the new checkout. A different import location usually comes from `PYTHONPATH` or an old
   editable install.
4. For the eight prepared files pinned by `V2_RELEASE_MANIFEST.json` and `V3_RELEASE_MANIFEST.json`, every source under
   `<runtime-root>/results/solo-v2/` and `results/solo-v3/` must match its SHA-256 and every existing target in the
   checkout must match too. Symlinked paths are refused. Only missing targets are copied, through an exclusive hard link
   that never replaces a file.
5. It runs `scripts/verify_v2_release.py`, `scripts/verify_v3_release.py` and the `--help` of `decision_study`,
   `decision_study.v2` and `decision_study.v3` with the controller, confirms the checkout is still clean and writes the
   receipt.

The script renews no session, downloads no model, initialises no allocation and starts no pipeline, and the controller's
packages stay as installed. The eight files serve file-identity checks only. On 2026-11-04 a temporary clone with the
original eight files (about 20.2 MB) printed `Prepared files: 8 copied, 0 reused` on the first run and
`Prepared files: 0 copied, 8 reused` on the second, and 14 focused tests passed
([node-git-preparation-2026-11-04.json](../records/node-git-preparation-2026-11-04.json)). On the node, commit
`3dc18faa6c20edf8dc0c6824489f5b8297625186` printed READY with 8 copied and 0 reused
([node-git-acceptance-2026-11-04.json](../records/node-git-acceptance-2026-11-04.json)); that acceptance covered source
and data preparation, and GPU or session initialisation was outside its scope.

## Procedure 2. Updating the checkout

Update only while no experiment uses the checkout. Changes are made, verified, committed and pushed on the analysis
machine, and the node runs pinned commits.

```bash
(
  set -eu
  cd <source-checkout>
  test "$(git remote get-url origin)" = "https://github.com/jzdscience/e6998_decision_models.git" || {
    echo "STOP: origin differs; inspect this checkout."; exit 2; }
  test -z "$(git status --porcelain)" || {
    echo "STOP: local changes exist; preserve and inspect them."; git status --short; exit 2; }
  git fetch origin main
  git checkout --detach <commit>
  <runtime-root>/.venv-controller/bin/python scripts/prepare_node_checkout.py \
    --runtime-root <runtime-root> --expected-commit <commit>
)
```

1. `git checkout --detach` also runs on a dirty tree, so the explicit status check stays in the block.
2. `<commit>` is `$(git rev-parse refs/remotes/origin/main)` when the current course source is wanted; a frozen run uses
   the full SHA its protocol names.
3. `git fetch origin main` brings only the current course history. A historical SHA needs the audit-source bundle
   imported first, as in Procedure 1.
4. The Study 2 and Study 3 launchers accept an explicit controller, for example
   `PYTHON_BIN=<runtime-root>/.venv-controller/bin/python bash scripts/run_v3.sh --help`.

## Procedure 3. Sessions and allocations

1. Initialise a session only inside a real Slurm allocation and only from its actual remaining time. A record from an
   earlier allocation says nothing about the current one.
2. Request at least 64 GB of host RAM; the runs used 100 GB. A Study 1 repair attempt with less RAM ended with Slurm
   state `OUT_OF_MEMORY` and closed the code-server session. Inspect a job with
   `sacct -j <jobid> --units=G --format=JobID,State%20,ExitCode,ReqMem,MaxRSS,Elapsed`.
3. The later entry scripts read the remaining time of the running job through `squeue` and `SLURM_JOB_ID` and never
   reuse an old deadline; the job must be RUNNING, and the direct-matrix and Study 3 controllers subtract a 5-minute
   margin. Where `squeue` cannot be queried, standalone `start` or `init-runtime` commands accept
   `--session-hours-left <H>` with the observed value (Study 3 accepts values in (0, 24]). Type the number on the
   command line, because a `read -rp` prompt once captured the next pasted command
   (`argument --session-hours-left: invalid float value: 'bash scripts/...'`).
4. `--new-allocation` acknowledges a different Slurm job; it is refused inside the same job, never extends the old
   deadline and moves the old session record to `runtime/session-history/`. After a job switch the controller checks the
   previous deployment passively. On the same host no recorded process-group member may remain; on another host `sacct`
   must show the previous job in a terminal state such as COMPLETED, CANCELLED, TIMEOUT or FAILED. If the old job still
   runs or cannot be queried, the command stops.
5. `tmux` or `screen` keeps a long command alive inside the allocation and does not extend the allocation.

| Entry point | After a new allocation | Resume and retry |
|---|---|---|
| Study 1 controller | `.venv-controller/bin/python -m decision_study session --renew-session --session-hours-left <H> --output-dir results/solo-v1` after `BLOCKED: Session deadline reached` | Completed predictions are kept; rerun the same job command |
| Study 2, `scripts/run_v2.sh` | `bash scripts/run_v2.sh init-runtime --new-allocation --session-hours-left <H> ...` | `pipeline` resumes from its job journal |
| Study 3, `scripts/run_v3.sh` | `bash scripts/run_v3.sh start --new-allocation` | `start` is resumable |
| Service study and size control, `scripts/run_followup_suite.sh <runtime-root>` | `--new-allocation` | `--resume-interrupted` for an interrupted attempt; completed cells are verified and skipped |
| 9B serving, `scripts/run_upgrade_study.sh <runtime-root>` | `--new-allocation` | `--resume-interrupted`, `--retry-preflight`; `--preflight-only` stops after the preflight |
| Direct-accuracy matrix, `scripts/run_direct_matrix.sh <runtime-root>` | `--new-allocation` | `--resume` for a failed or interrupted attempt (usually `--new-allocation --resume` after the time ran out), `--retry-preflight`; `--preflight-only` |
| Study 4, `scripts/run_learnability.sh <runtime-root>` | The same command; it checkpoints at allocation limits and verifies that the old job ended | `--retry-failed` after a real failure has been investigated |
| Budget serving, `scripts/run_budget_serving.sh <runtime-root>` | The same command | `--retry-failed`; `--output-dir DIR` |

6. Use `--retry-preflight` only for transient preflight failures such as sporadic I/O or a port check. A preflight that
   fails with OOM, insufficient KV cache or an engine exit needs a new protocol revision and a new output directory, and
   the failed output is kept. In the direct-matrix controller a GPU driver change between allocations also changes the
   effective configuration and requires a new output directory.
7. `BLOCKED: Could not verify that port 18120 is unused: timed out` came from a one-second check on the service study's
   CPU port. If `ss -ltnp 'sport = :18120'` and `pgrep -a -u "$USER" -f 'decision_study|vllm|startlux'` print nothing,
   rerun the same command; completed cells are verified and skipped.

## Procedure 4. Restoring a deleted runtime with `scripts/recover_node_runtime.py`

On the node, `results/solo-v1/runtime/` and `results/solo-v3/runtime-work/` were deleted before the direct-accuracy
matrix run. `scripts/recover_node_runtime.py` (tool name `runtime-recovery-2026-11-11`) restores, from archived evidence,
the parts that `direct-matrix-v1` reads, and its READY status `MATRIX_RUNTIME_READY` applies to that study only. It
restores:

1. Study 1 runtime metadata, namely the 108 members under `runtime/` of the archived
   `results/solo-v1/exports/benchmark_bundle.zip` (SHA-256 `72138989815c…`). Each member is checked byte for byte against
   `configs/runtime_recovery_2026_11_11_pins.json` and hard-linked into place, and existing files are never
   overwritten. `session.json` and `last_services.json` (historical sessions and PIDs) are left out;
   `selected_profiles.json` and `selected_memory.json` never existed in Study 1 and stay absent.
2. The environments `vllm-0.31.0` and `kev` on uv-managed CPython 3.12.8, installed with the original commands from the
   archived `install.log` plus the exact versions of the archived freeze. A phase completes only when the frozen
   `_verify_environment`, run in the frozen legacy context, computes a `pip freeze --all` hash equal to the archived
   value. A mismatch is recorded and stops the tool, and target versions are never re-pinned.
3. The Kev and StartLux-Decision sources at the original commits and paths used by Study 1's `_checkout`.
4. The CUDA 13.0 toolchain, installed with the matrix checkout's pinned `scripts/prepare_cuda_toolkit.py`, validated
   with its `validate_target` and compared with the archived receipt for tree, wheels, distributions, installer and
   requirements file.
5. Weights for the Kev LoRA `139fdd94…` and Qwen3.5-4B-Base `1001bb4d…` in the Study 1 cache and Qwen3.5-9B
   `c2022362…` in the new `solo-v3/runtime-work`; each download record must equal the archived record. StartLux-9B
   (19G, under `aux-size-control-v1-r2`) is verified read-only.

The `startlux-reference` environment and the StartLux-4B and Qwen3.5-4B weights are left out because the matrix does not
read them, while `installations.json` still lists them in its original bytes; Procedure 5 restores the StartLux-4B cache.

The tool writes only the new `results/solo-v1/runtime/`, the new `results/solo-v3/runtime-work/` and its state directory
`results/runtime-recovery-2026-11-11/` (state, logs, receipts, install inputs, failure evidence and preserved earlier
attempts). The uv cache and managed Python follow the Study 1 locations `solo-v1/runtime/work/cache/uv` and
`work/python`. Subprocesses use the system temporary directory and their own user caches (uv, pip, setuptools builds such
as `Building llguidance==1.7.6`, which may write `~/.cargo`, and huggingface_hub), and the tool does not sandbox them.
`verify` creates one check directory under `TMPDIR`, which must lie outside the runtime root and every checkout; the
directory is removed on READY and kept, with its path in the report, on NOT READY. The installation needs about 30 GiB
for `env-vllm`, 20 GiB for `env-kev`, 6 GiB for the toolkit, 14 GiB for the Kev weights and 24 GiB for Qwen3.5-9B,
about 97 GiB including the uv cache. `statvfs` does not see quotas, so check them with `quota`.

### Steps

1. Record the disk and matrix state.

   ```bash
   ROOT=<runtime-root>
   df -h "$ROOT"
   quota -s 2>/dev/null || true
   python3 -m json.tool "$ROOT/results/aux-direct-matrix-v1/status.json" | head -60
   ```

2. Prepare a separate recovery checkout while the matrix checkout stays clean at
   `4b4e38ab9c040fe7eb02ae5075e87c595399d980`, a commit that the matrix output's `settings.json` binds; the matrix
   checkout is prepared with the history bundle as in Procedure 1.

   ```bash
   SRC=<matrix-checkout>
   REC=<recovery-checkout>
   git -C "$SRC" rev-parse HEAD                                  # 4b4e38ab9c040fe7eb02ae5075e87c595399d980
   git -C "$SRC" status --porcelain=v1 --untracked-files=all     # no output
   git clone --branch main https://github.com/jzdscience/e6998_decision_models.git "$REC"
   (cd "$REC" && python3 scripts/restore_audit_history.py --bundle <bundle-dir>/audit-source-history-2026-11-22.bundle)
   git -C "$REC" checkout --detach 5db9d5650c82667390e950126972a644bccf72bf
   git -C "$REC" rev-parse HEAD
   sha256sum "$REC/configs/runtime_recovery_2026_11_11_pins.json"
   # expected 7f3e27c095ead75991eef9a822695d211bb7fe649506687bead57806810c4e56
   ```

   The tool re-checks the matrix checkout itself (HEAD, `git status --porcelain=v1 --untracked-files=all`,
   assume-unchanged and skip-worktree flags, and the SHA-256 of the 17 files it imports or runs).

3. Define the common variables in a terminal on the compute node with access to PyPI, GitHub and Hugging Face. The tool
   uses no GPU (children run with an empty `CUDA_VISIBLE_DEVICES`) and can take hours.

   ```bash
   ROOT=<runtime-root>
   SRC=<matrix-checkout>
   REC=<recovery-checkout>
   PY="$ROOT/.venv-controller/bin/python"
   OUT=<output-dir>     # outside the runtime root
   mkdir -p "$OUT"
   recover() {  # usage: recover plan|execute|verify
     env -u PYTHONPATH -u PYTHONSTARTUP "$PY" -I -B "$REC/scripts/recover_node_runtime.py" "$1" \
       --runtime-root "$ROOT" --matrix-checkout "$SRC" \
       --matrix-commit 4b4e38ab9c040fe7eb02ae5075e87c595399d980
   }
   ```

   `--matrix-commit` must equal `4b4e38a…`, and `--uv` defaults to `$ROOT/.venv-controller/bin/uv`. The tool blocks when
   variables that change resolution are set, among them `PYTHONPATH`, `PYTHONHOME`, `UV_*` (except `UV_NATIVE_TLS`,
   `UV_HTTP_TIMEOUT`, `UV_HTTP_RETRIES` and `UV_NO_PROGRESS`), `PIP_*`, `HF_ENDPOINT`, `HF_HUB_CACHE`, `HF_HUB_OFFLINE`
   and `DECISION_STUDY_RUNTIME_DIR`; unset each one the report names. uv runs with `--no-config`.

4. Run `plan`, which writes nothing.

   ```bash
   recover plan | tee "$OUT/plan.json"; echo "exit=${PIPESTATUS[0]}"
   ```

   `READY_TO_EXECUTE` exits with 0 and `BLOCKED` with 1. Blockers include an archive hash mismatch, a runtime root that
   differs from the archived absolute path, a missing original `decision_study.egg-info` (0.1.0), a missing or held
   `.active.lock` in any of the four study outputs (`solo-v1`, `solo-v3`, `aux-size-control-v1-r2`,
   `aux-direct-matrix-v1`), V3 or size-control control files that differ from the pins, and restore targets that exist
   without recovery state. `common.exclusive_run` creates `.active.lock` and never deletes it, so every used output has
   one; without it the tool cannot exclude concurrent study commands and refuses to run.

5. Run `execute`, the only command that writes.

   ```bash
   recover execute | tee "$OUT/execute-$(date -u +%Y%m%dT%H%M%SZ).json"; echo "exit=${PIPESTATUS[0]}"
   ```

   It holds the four `.active.lock` files (opened, never created) and a state lock, and runs the phases metadata,
   sources, env-vllm, toolkit, env-kev, weights-kev and weights-qwen9b, followed by a full verify. Before each phase it
   re-checks the Study 1 metadata and the V3 and size-control control files against the pins; before each source
   installation it re-checks HEAD, every tracked file's blob and the untracked and ignored files. The current phase is
   in `results/runtime-recovery-2026-11-11/state.json` and its log under `logs/`.

   | Exit | Status | Action |
   |---|---|---|
   | 0 | `MATRIX_RUNTIME_READY` | Go to step 7 |
   | 1 | `MATRIX_RUNTIME_NOT_READY` | Phases finished but the final check failed; send `problems` for review |
   | 2 | `FAILED` | Ordinary failure (network, timeout, process group confirmed stopped); fix the cause and rerun the same `execute` to resume |
   | 3 | `TERMINAL_MISMATCH` | A rebuilt result differs from the archived identity, for example a freeze hash; do not retry, send the differences under `failures/` |
   | 4 | `STOP_UNVERIFIED` | A child process group could not be confirmed stopped; check `ps -eo pid,pgid,stat,lstart,args`, after which `execute` and `verify` refuse to continue until a manual review |
   | 130 | `INTERRUPTED` | Stopped by a signal with child groups confirmed stopped; rerun `execute` to resume |

   On resume, an interrupted environment is rebuilt with `uv venv --clear`, only inside directories the recovery created.
   A source checkout with changed tracked content is kept in place and fails the run. An incomplete checkout created by
   the recovery, or one with extra files such as old build copies, is moved under
   `results/runtime-recovery-2026-11-11/preserved/` and cloned again; nothing is deleted. huggingface_hub resumes
   downloads, the toolkit installer publishes atomically, and failed staging directories stay under `work/toolchains/`.

6. Run `verify`, which is read-only.

   ```bash
   recover verify | tee "$OUT/verify.json"; echo "exit=${PIPESTATUS[0]}"
   ```

   `MATRIX_RUNTIME_READY` (exit 0) requires all of the following: the matrix checkout's identity; the 108 restored
   metadata files equal to the pins, the four absent records absent and no extra files beside them; both environments
   reporting Python 3.12.8 in the frozen legacy context, with headers present and the freeze hash matching; the toolchain
   identity; HEAD and tracked content of both source checkouts; every snapshot file resolving to its repository blob,
   whose SHA-256 or Git blob SHA-1 equals the blob name (the Hub ETag), with all shards present and StartLux-9B also
   passing the frozen `_verify_model_metadata`; unchanged V3 and size-control control files; a successful frozen
   `direct_matrix.runtime.plans()` for the matrix output, equal to `runtime/binding.json` when that exists; and an
   existing `settings.json` passing the frozen `study.settings(check_source=True)`. When a pinned file differs, the tool
   neither runs nor reads the programs, sources or snapshot paths derived from it and reports NOT READY.

7. READY covers files and identities, and GPU, CUDA and model behaviour remain untested until the preflight. Inside an
   actual GPU allocation, run the original wrapper from the unchanged matrix checkout. `--retry-preflight` allows a retry
   of a preflight that failed because the environment was missing; add `--new-allocation` only when the matrix output
   already records an allocation and the current Slurm job is a different one. Return
   `$ROOT/results/aux-direct-matrix-v1/exports/direct_matrix_bundle.zip` for review.

   ```bash
   cd "$SRC"
   bash scripts/run_direct_matrix.sh "$ROOT" --preflight-only --retry-preflight
   ```

8. Package the state for review; it contains state, logs, receipts, install inputs and failure evidence, without
   environments or weights. Return it with the plan, execute and verify JSON files.

   ```bash
   tar -czf "$OUT/runtime-recovery-state.tgz" -C "$ROOT/results" runtime-recovery-2026-11-11
   ls -l "$OUT"
   ```

### Node run of 2026-11-11 and the shared-blob fix

On 2026-11-11 the node ran `plan` and `execute` with recovery commit `d1633be`. `plan` reported `READY_TO_EXECUTE` with
8,467.2 GiB free and the four study locks idle. All seven phases completed. Both environments ran Python 3.12.8 in the
legacy context with freeze hashes equal to the archive, and the CUDA toolchain tree (`56cbb21d…`), installer
(`0a5f3eac…`) and requirements file (`5fd9773b…`) matched the archived receipt. The final `verify` reported 16 snapshot
files as `does not resolve to a blob of its repository` (3 in kev4b-adapter, 3 in kev4b-base, 5 in qwen9b and 5 in
startlux9b), so the run ended as `MATRIX_RUNTIME_NOT_READY` with exit status 1, and `set -e` skipped the chained
preflight. The cause was huggingface_hub's shared blob store, introduced in version 1.32. Files downloaded through Xet
are stored once under the cache root as `blobs/<xet[:2]>/<xet>`, and the repository's `blobs/<etag>` becomes a relative
link to that file, as in the node's chain
`snapshots/…/model-00001-of-00004.safetensors -> ../../blobs/6de4c4ab… -> ../../blobs/76/76981d8e…`. The store carries a
marker file `.huggingface-shared-blobs` containing `1` and a newline (bytes `31 0a`); the archived huggingface_hub
versions 1.33.0 (vLLM) and 2.4.0 (kev) write the same layout. The Xet name is a different hash from the file's SHA-256.

The fix at commit `5db9d56` (script SHA-256 `b140e16c8fee33346011095c7f56b548420eb2f2524cbf2a0577559139f7ebb3`) changes
only `verify_snapshot` and adds `hub_blob_payload`. A repository blob that is a regular file follows the original rule.
A linked repository blob is accepted only when its literal target is `../../blobs/<2 hex>/<64 lowercase hex>`, the
prefix equals the start of the hash, the repository directory is named `models--…`, the store has the version-1 marker,
the endpoint is a regular file and every directory below the cache root is a real directory. Content is still hashed
against the repository blob name by streaming SHA-256 or Git blob SHA-1, and the Xet name plays no part. Any other cache
or target, extra link hops, dangling or looping links, directory links that leave the cache, and a repository `blobs`
directory that is itself a link are rejected, with the reason in parentheses at the end of the message. `verify` writes
nothing to the cache and downloads nothing; the fix passed 74 tests, 18 independent cache probes and 5 isolated mutants
([runtime-cache-layout-2026-11-11-acceptance.json](../records/runtime-cache-layout-2026-11-11-acceptance.json); first
release [runtime-recovery-2026-11-11-acceptance.json](../records/runtime-recovery-2026-11-11-acceptance.json)). Because
`execute` had recorded all seven phases as complete, the follow-up was a read-only verify in the existing recovery
checkout:

```bash
ROOT=<runtime-root>
SRC=<matrix-checkout>
REC=<recovery-checkout>
OUT=<output-dir>
mkdir -p "$OUT"
git -C "$SRC" rev-parse HEAD                                  # 4b4e38ab9c040fe7eb02ae5075e87c595399d980
git -C "$SRC" status --porcelain=v1 --untracked-files=all     # no output
git -C "$REC" status --porcelain=v1 --untracked-files=all     # no output
git -C "$REC" cat-file -e '5db9d5650c82667390e950126972a644bccf72bf^{commit}'
git -C "$REC" checkout --detach 5db9d5650c82667390e950126972a644bccf72bf
git -C "$REC" rev-parse HEAD
sha256sum "$REC/configs/runtime_recovery_2026_11_11_pins.json"
# still 7f3e27c095ead75991eef9a822695d211bb7fe649506687bead57806810c4e56
env -u PYTHONPATH -u PYTHONSTARTUP "$ROOT/.venv-controller/bin/python" -I -B \
  "$REC/scripts/recover_node_runtime.py" verify --runtime-root "$ROOT" --matrix-checkout "$SRC" \
  --matrix-commit 4b4e38ab9c040fe7eb02ae5075e87c595399d980 | tee "$OUT/verify-shared-blobs.json"; echo "exit=${PIPESTATUS[0]}"
```

This verify re-hashes every file of the four snapshots, which can take minutes. The report's `tool.script_sha256` should
equal the released value and `tool.pins_sha256` should still be `7f3e27c0…`. After exit 0, run the preflight of step 7.
On exit 1 send the JSON for review and leave the cache as it is. `blob content does not match its name` means the file's
bytes differ from its ETag; reasons containing `unsupported link`, `symlinked path component`,
`missing or not a regular file` or `not a version-1` mean the node cache departs from the huggingface_hub shared layout.
The direct-matrix preflight passed on the node later on 2026-11-11; its bundle contains no verify JSON from the recovery
tool, so the weight hashes on the node were not recomputed on the analysis machine
([direct-matrix-preflight-2026-11-11-acceptance.json](../records/direct-matrix-preflight-2026-11-11-acceptance.json)).

### Known limits

1. The archive records only the Python version, so the python-build-standalone build that uv selected for 3.12.8 cannot
   be compared with the original build.
2. Byte equality of the toolchain tree can be confirmed only on the node; the tool runs under umask 027, matching the
   archived file permissions.
3. Child cleanup covers the owned process group, and descendants that leave it through `setsid` or `setpgid` are outside
   that scope. Process groups are enumerated through `/proc` on Linux; tests on macOS exercised the `ps` branch.
4. The restored metadata is the state exported at 2026-11-02T21:07Z, so later changes to the Study 1 runtime cannot be
   restored; the direct-matrix study does not read them.

## Procedure 5. Restoring the StartLux-4B cache

On 2026-11-15 the first Study 4 start stopped at its model-path check. The installation record for StartLux-4B revision
`416088f77cfce09633906a3675c7cd2e5dabcf10` existed but the snapshot directory did not, because the runtime recovery of
Procedure 4 had left StartLux-4B out. The two 9B directories, their configs and four shards were present, which is short
of a full content check. The stop came before allocation initialisation, the native self-test and any GPU start, so no
failed model attempt existed and `--retry-failed` was not needed.

The repair uses only the original vLLM environment and the frozen downloader. It downloads the same revision into the
original cache, requires the download record to equal the original installation record, verifies snapshot blob content
hashes and indexed shards with the recovery tool's `verify_snapshot`, confirms that `lock.json` and `installations.json`
are unchanged, and then continues the study. It involves no commit change, new clone, output cleanup or environment
rebuild, and any failure stops with the existing files kept.

1. Work in the Study 4 checkout at its pinned commit (`c3c8b657285225225b4c81a177f1430ade3f7155` on 2026-11-15), inside
   the allocation.
2. Run the block below; it stops at the first failure and keeps the existing files.

```bash
(
set -euo pipefail
cd <source-checkout>
test "$(git rev-parse HEAD)" = <commit>
RUNTIME_ROOT=<runtime-root>
V1="$RUNTIME_ROOT/results/solo-v1"
REPAIR_DIR=$(mktemp -d "$RUNTIME_ROOT/results/startlux4b-cache-repair-XXXXXXXX")

unset PYTHONPATH PYTHONHOME PYTHONSTARTUP HF_ENDPOINT HF_HUB_OFFLINE TRANSFORMERS_OFFLINE
export HF_HOME="$V1/runtime/work/cache/huggingface"
export HF_HUB_CACHE="$HF_HOME/hub" HUGGINGFACE_HUB_CACHE="$HF_HOME/hub"
sha256sum "$V1/runtime/lock.json" "$V1/runtime/installations.json" > "$REPAIR_DIR/metadata.sha256"

"$V1/runtime/work/envs/vllm-0.31.0/bin/python" -I -B \
  scripts/model_probe.py download --model startlux --output-dir "$V1" \
  --result "$REPAIR_DIR/download-startlux.json"

"$RUNTIME_ROOT/.venv-controller/bin/python" -I -B - "$V1" "$REPAIR_DIR" <<'PY'
import json, runpy, sys
from pathlib import Path
v1, repair = map(Path, sys.argv[1:])
expected = json.loads((v1/'runtime/installations.json').read_text())['models']['startlux']
actual = json.loads((repair/'download-startlux.json').read_text())
if actual != expected or actual['revision'] != '416088f77cfce09633906a3675c7cd2e5dabcf10':
    raise SystemExit('BLOCKED: restored snapshot differs from the original installation record')
problems = []
verify = runpy.run_path('scripts/recover_node_runtime.py')['verify_snapshot']
checked = verify(actual['model_path'], 'startlux4b', problems)
if problems or checked == 0:
    raise SystemExit('BLOCKED: ' + '; '.join(problems or ['No verified snapshot files']))
(repair/'verification.json').write_text(json.dumps({
    'status': 'PASS', 'model': actual, 'verified_files': checked,
    'scope': 'Pinned snapshot content; no GPU inference performed by this repair'
}, indent=2) + '\n')
print(f'STARTLUX4B_CACHE_READY: {checked} files verified; receipt: {repair}', flush=True)
PY

sha256sum -c "$REPAIR_DIR/metadata.sha256"
bash scripts/run_learnability.sh "$RUNTIME_ROOT"
)
```

3. Success prints `STARTLUX4B_CACHE_READY: <n> files verified; receipt: <dir>`, and the receipt directory under
   `results/startlux4b-cache-repair-*` holds `metadata.sha256`, `download-startlux.json` and `verification.json`. The
   block then restarts the study, whose completion is judged by `STUDY_COMPLETE` and the acceptance of the returned
   bundle.

The node reported 13 verified files and both metadata checksums OK; an unauthenticated Hugging Face warning did not stop
the download ([node-pidfd-diagnosis-2026-11-15.json](../records/anli-learnability-full-2026-11-13/node-pidfd-diagnosis-2026-11-15.json)).
The study then stopped at a separate pidfd check, which the RHEL8 release `41dfb75` resolved. The command and its local
validation on synthetic files are recorded in
[startlux4b-cache-repair-2026-11-15.json](../records/anli-learnability-full-2026-11-13/startlux4b-cache-repair-2026-11-15.json).
The repair performed no GPU inference.

## Working between the analysis machine and the node

1. A change is made and verified locally, its diff is reviewed and committed, the node fetches the pinned commit and
   verifies source, data, environment and allocation, the run executes, the returned bundle is archived by SHA-256, an
   independent audit accepts it, and the reports and bundle index are updated.
2. Besides the commit, each run records whether the working tree had changes, the release-manifest SHA, the protocol and
   data manifests, the model revisions, the runtime environment and the allocation. The commit alone does not replace
   these identity checks.
3. A checkout used by a running experiment is never updated. If the node cannot reach the Git remote, a Git bundle can
   carry committed code history; it carries no results or environments.
4. Existing `results/`, environments and caches are bound by absolute paths in runtime metadata and stay where they are.
   Moving a directory and editing its JSON does not reproduce the original run, and macOS virtual environments are never
   copied to Linux.
5. Commands that reuse the Study 1 runtime pass its original absolute `--v1-dir`, and each new study writes to a new
   output directory. The Study 2 and Study 3 release verifiers keep their fixed prepared-data locations, so an
   `--output-dir` argument alone does not relocate a run.

## Provenance

The receipts cited above are in [records/](../records/). The original Chinese runbooks are preserved at tag
`course-submission-2026-11-22`:

- <https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/docs/NODE_GIT_ZH.md>
- <https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/docs/REPO_MANAGEMENT_ZH.md>
- <https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/docs/RECOVER_NODE_RUNTIME_ZH.md>
- <https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/docs/RESTORE_STARTLUX4B_CACHE_ZH.md>
