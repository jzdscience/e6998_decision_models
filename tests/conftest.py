"""Shared pytest configuration: every collected test is marked ``unit`` or ``integration``.

Integration modules cross a process, network or file-system boundary on purpose. They run the real
CLIs or Bash launchers, talk to loopback HTTP fakes, spawn and reap processes, drive Git or ZIP
archives, or build the Decision Lab from the tracked evidence bundles. Every other module tests one
module or function in process and is marked ``unit``.

Select a layer with ``pytest -m unit`` or ``pytest -m integration``. docs/TESTING.md lists what
each integration module covers.
"""
from __future__ import annotations

import os
from pathlib import Path
import sys

import pytest

# Several tests assert that a fixture checkout stays clean under `git status --ignored`, so no test
# and no child process may leave __pycache__ behind. scripts/reproduce_cpu.sh exports the same
# setting; this keeps a plain `pytest` run equivalent to the driver.
sys.dont_write_bytecode = True
os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")

INTEGRATION_MODULES = frozenset({
    "test_anli_exposure_audit",                # runs the exposure-audit script as a subprocess
    "test_budget_serving",                     # budget-serving units against loopback HTTP
    "test_budget_serving_captured",            # captured StartLux payloads through HTTP, parser and router
    "test_budget_serving_integration",         # whole-CLI simulation with only provisioning faked
    "test_cpu_matrix_lifecycle",               # cpu-matrix CLI lifecycle on artificial fixtures
    "test_cpu_matrix_real_smoke",              # real pinned MiniLM encoder (skips without its cache)
    "test_direct_matrix",                      # direct-matrix software acceptance and rehearsals
    "test_followup_launcher",                  # the actual Bash launchers against inert executables
    "test_lab_app",                            # Decision Lab launch path
    "test_lab_budget_serving",                 # Lab page built from the tracked budget-serving bundle
    "test_lab_evidence",                       # V2/V3 Lab evidence loaded from tracked bundles
    "test_lab_followups",                      # Lab page built from the tracked follow-up bundle
    "test_lab_learnability",                   # Lab pages built from the tracked learnability bundle
    "test_lab_serving_animation",              # serving-animation tab built from tracked reports
    "test_learnability_pidfd",                 # process identity through Linux pidfds
    "test_learnability_pipeline",              # full Study 4 orchestration with artificial data
    "test_learnability_profile",               # owned subprocesses and their cleanup
    "test_learnability_reproduction",          # no-GPU adapter executed in a subprocess
    "test_node_checkout",                      # node preparation script on a fixture checkout
    "test_recover_node_runtime",               # recovery tool with real processes, Git and ZIPs
    "test_recover_node_runtime_acceptance",    # acceptance cases of the recovery rehearsal
    "test_recover_node_runtime_shared_blobs",  # rehearsal with a shared Hugging Face blob store
    "test_reproduce_cpu",                      # scripts/reproduce_cpu.sh end to end
    "test_restore_audit_history",              # history restoration with real Git bundles
    "test_results_notebook",                   # executes notebooks/results_walkthrough.ipynb in a kernel
    "test_runtime",                            # V1 runtime with sockets and subprocesses
    "test_runtime_compat",                     # pip metadata reproduced in a subprocess
    "test_service_client",                     # service client against loopback responses
    "test_service_study",                      # service-study chronology on artificial records
    "test_service_subprocess",                 # real cell subprocess with synthetic HTTP
    "test_upgrade_study",                      # 9B serving study with subprocesses and HTTP servers
    "test_v2_lab",                             # V1/V2 Decision Lab behaviour and evidence
    "test_v3_collection",                      # local HTTP -> client -> prediction store
    "test_v3_study",                           # V3 chronology and evidence gates across modules
})


def layer_for(module_name: str) -> str:
    """Return ``"integration"`` for the modules listed above and ``"unit"`` for every other module."""
    return "integration" if module_name in INTEGRATION_MODULES else "unit"


def pytest_collection_modifyitems(config, items):
    for item in items:
        item.add_marker(getattr(pytest.mark, layer_for(Path(str(item.fspath)).stem)))
