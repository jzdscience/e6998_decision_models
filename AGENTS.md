# decision-study working conventions

These rules apply to anyone, person or coding agent, who changes this repository. Before changing
experiments, read [docs/CURRENT_STATE.md](docs/CURRENT_STATE.md),
[docs/EXPERIMENT_LOG.md](docs/EXPERIMENT_LOG.md) and [docs/ARTIFACTS.md](docs/ARTIFACTS.md). Older
project trees keep the original returns, audits and history; their paths do not describe where the
current source lives.

1. Establish status from release manifests, original returned bundles and audit results. A folder
   name, an old error message or a single exported bundle does not prove that a step finished.
2. Studies 1–4 and every follow-up are complete and accepted. No new experiment is authorised by
   repository maintenance; future scope is recorded in the current-state page.
3. Keep the identity of released scientific source and configuration. Do not edit the V1-bound
   `adapters.py`, `runner.py`, `runtime.py`, `storage.py` or `common.py` and then rewrite their
   recorded hashes, and do not relax a release check to make a directory pass it.
4. Original ZIPs, frozen policies, evaluation receipts and accepted reports are kept by SHA-256. New
   analyses go into new files. A holdout that has already been seen is never reused to select a
   method and then claim a confirmatory improvement, and no model result is ever fabricated.
5. Git holds source, protocols, selected reports and the evidence index. Data, model weights,
   environments, logs and raw result bundles stay outside Git; a clone has no prepared data or GPU
   environment. Restore and verify them with [docs/ARTIFACTS.md](docs/ARTIFACTS.md).
6. The GPU node is operated by the project owner. Its runtime directory has absolute-path bindings,
   so the runtime is never moved and its bindings are never rewritten. A session is initialised only
   after a real new allocation, with the time actually remaining; availability is never inferred
   from history.
7. After substantive progress, update the current-state page and append to the experiment log,
   keeping local verification, remote execution and acceptance of returned results apart. Existing
   commits and uncommitted changes are preserved; commits and pushes happen only on request.
8. All documentation is written in English, and the original Chinese protocols, runbooks and
   reports are preserved at tag `course-submission-2026-11-22`; the report SHA manifests still list
   them.
9. Every test module is classified in [tests/conftest.py](tests/conftest.py) as `unit` or
   `integration`; add new integration modules to that list. [docs/TESTING.md](docs/TESTING.md)
   describes the suite.

## Workspace layout

Since 2026-11-22 this repository sits in `project/repo/` next to a non-Git `project/materials/`
folder that holds the paper, course files, presentation and writing notes. Experiment source,
technical documentation, analysis, selected reports and the audit trust roots stay in Git (see
[docs/WORKSPACE_LAYOUT.md](docs/WORKSPACE_LAYOUT.md)). The local evidence root defaults to
`../materials/artifacts/decision-study`. Historical absolute paths inside receipts stay as recorded.

The course repository is `jzdscience/e6998_decision_models`; its `main` branch starts from a new
root commit. Historical source objects are imported from a SHA-pinned external bundle without
pushing old refs. Run `scripts/restore_audit_history.py` before the historical source audits; the
manifest is [records/AUDIT_SOURCE_HISTORY.json](records/AUDIT_SOURCE_HISTORY.json).
