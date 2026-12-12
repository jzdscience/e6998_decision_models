# Testing

The suite runs on a CPU in a few minutes and needs no GPU, model weights, network or raw evidence.
It holds 928 test functions; in the Lab environment pytest collects 1,095 tests after
parametrisation, and five modules that need the CPU-baseline libraries skip at import. Each module is
marked `unit` or `integration` in [tests/conftest.py](../tests/conftest.py), and 416 of the test
functions are named for a failure path: tampered, corrupt, missing, unsafe, mismatched, stale or
blocked inputs that the code must refuse.

## Running the tests

From the repository root, after the setup in [SETUP.md](SETUP.md):

```bash
.venv-lab/bin/python -m pytest -q                    # everything
.venv-lab/bin/python -m pytest -q -m unit            # in-process tests of one module or function
.venv-lab/bin/python -m pytest -q -m integration     # CLIs, launchers, subprocesses, loopback HTTP, Git, the Lab
.venv-lab/bin/python -m pytest -q tests/test_v3_stats.py   # one module
```

Run one test session at a time, because integration tests bind fixed loopback ports, and keep
`TMPDIR` outside the repository. `tests/conftest.py` disables bytecode files for the tests and
their child processes, matching `scripts/reproduce_cpu.sh`, so fixture checkouts stay clean.

The CLINC CPU-baseline tests need scikit-learn and ONNX Runtime and run in their own environment:

```bash
.venv-cheap-baselines/bin/python -m pytest -q tests/test_cheap_baselines.py tests/test_light_baseline.py
```

`bash scripts/reproduce_cpu.sh --only tests` runs both, and the GitHub Actions workflow in
[.github/workflows/ci.yml](../.github/workflows/ci.yml) runs the unit and integration suites on
Python 3.11, 3.12 and 3.13 (Ubuntu) and 3.13 (macOS), plus the strict clone-only reproduction.

## Unit tests

Unit tests check one module or function in process, on small artificial fixtures that are labelled
as software fixtures and never used as experimental observations.

| Area | Example modules |
|---|---|
| Data preparation and splits | `test_data.py`, `test_v2_data.py`, `test_v3_data.py`, `test_learnability_data.py` |
| Model-answer parsing and storage | `test_controller.py`, `test_analysis.py` |
| Statistics: temperature scaling, risk gate, bootstrap, routing controls | `test_analysis.py`, `test_v3_stats.py`, `test_v2_policies.py`, `test_v3_policies.py` |
| Study logic with hardware boundaries faked | `test_v2_study.py`, `test_size_control.py`, `test_cpu_matrix_units.py`, `test_learnability_modeling.py` |
| Audits and release identity | `test_audit_budget_serving_return.py`, `test_reproduce_learnability_refit.py`, `test_archive_learnability_embeddings.py` |
| Analysis outputs | `test_results_tables.py` (Table 2, primary endpoint, budget table), `test_figure_pins.py` |
| Test harness | `test_test_infrastructure.py` (host-independent rehearsals, marker coverage) |

## Integration tests

Integration tests cross a process, network or file-system boundary on purpose. The table lists the
boundary each module exercises; the authoritative list is `INTEGRATION_MODULES` in
`tests/conftest.py`.

| Module | Boundary exercised |
|---|---|
| `test_budget_serving_integration.py` | The whole budget-serving CLI with only provisioning faked |
| `test_budget_serving.py`, `test_budget_serving_captured.py` | Loopback HTTP, captured StartLux payloads through parser and router |
| `test_direct_matrix.py`, `test_upgrade_study.py` | Study software acceptance with subprocesses and local HTTP servers |
| `test_cpu_matrix_lifecycle.py` | The cpu-matrix CLI from prepare to bundle |
| `test_learnability_pipeline.py`, `test_learnability_profile.py`, `test_learnability_pidfd.py` | Full Study 4 orchestration, owned subprocesses and Linux pidfd process identity |
| `test_service_client.py`, `test_service_subprocess.py`, `test_service_study.py`, `test_v3_collection.py` | Real local HTTP into the clients and prediction stores |
| `test_followup_launcher.py`, `test_reproduce_cpu.py` | The actual Bash launchers and the CPU reproduction driver |
| `test_recover_node_runtime*.py`, `test_node_checkout.py`, `test_restore_audit_history.py` | Node preparation and recovery rehearsals with real processes, Git and ZIP archives |
| `test_lab_*.py`, `test_v2_lab.py` | The Decision Lab built from the tracked evidence bundles, including tampered copies |
| `test_results_notebook.py` | Executes `notebooks/results_walkthrough.ipynb` in a kernel and checks its saved outputs |

## Error-handling tests

Failure paths are tested alongside the normal path. A few examples:

1. `test_calibration_checksum_rejects_threshold_tampering_and_unknown_ids` and
   `test_freeze_cannot_be_rewritten_to_accept_tampering` check that frozen thresholds and freezes
   cannot be altered after the fact.
2. `test_zip_duplicates_and_unsafe_paths_rejected`, `test_symlinked_source_members_are_refused_even_with_identical_bytes`
   and `test_target_symlink_rejected_before_any_deletion` check archive and file-system safety.
3. `test_label_mapping_and_malformed_probabilities` checks that malformed model answers are
   refused before they are stored.
4. `test_incomplete_tail_recovered_but_complete_corruption_rejected` and
   `test_unknown_or_corrupt_historical_rows_fail_closed` check recovery of interrupted runs.
5. The Lab tests copy the evidence bundles to a temporary directory, alter one value and expect
   the loader to refuse the copy.

## Skipped tests

Some tests skip when an optional input is absent, and pytest reports each skip with its reason
(`pytest -rs`).

In a fresh clone without the external evidence, 54 tests skip on macOS with Python 3.13. Each
skip names its reason, and the tests run once the missing input is present:

| Reason | Tests | Modules | What enables them |
|---|---:|---|---|
| Raw evidence absent: accepted study returns, archived Study 1 evidence, the local audit and refit runs, the Study 4 extraction | 40 | `test_direct_matrix.py` (20), `test_v2_lab.py` (8), `test_upgrade_study.py` (6), `test_recover_node_runtime.py` (3), three others (1 each) | The evidence root described in [ARTIFACTS.md](ARTIFACTS.md) |
| Linux process features (pidfd signals, child subreaper) | 8 | `test_learnability_pidfd.py` (4), `test_budget_serving_runtime.py` (2), `test_learnability_profile.py` (2) | Running on Linux, where the GPU node runs |
| CPU-baseline libraries (scikit-learn, SciPy, ONNX Runtime) | 5 | `test_cheap_baselines.py`, `test_light_baseline.py`, `test_cpu_matrix_real_smoke.py`, `test_cpu_matrix_lifecycle.py`, `test_cpu_matrix_units.py` | `.venv-cheap-baselines` (see above) |
| Official dataset cache | 1 | `test_data.py` | A previously verified source cache; the tests never download |

On macOS with Python 3.11 or 3.12, 25 node-recovery tests in `test_recover_node_runtime*.py`
skip with the reason "needs os.waitid with WNOWAIT", two of which would otherwise skip for missing
evidence, so a fresh clone reports 77 skips there. The recovery tool supervises its child
processes with `os.waitid(..., WNOWAIT)`, which CPython provides on Linux and on macOS only from
Python 3.13. In the authors' checkout, which has
the evidence root, 22 tests skip in all.
