# Workspace layout and review boundary

The course submission uses one Git repository under a local project root:

```text
project/
  repo/                         Git source, tests, protocols, analysis and portable evidence
  materials/                    local materials, outside Git
    paper/                      manuscript and final PDF
    presentation/               slides, talk notes and recordings
    course/                     syllabus, proposal and TA feedback
    references/                 reading material
    notes/                      planning and discussions
    artifacts/decision-study/   original raw-evidence root
    archive/                    previous local validation and source snapshots
```

A reviewer can clone `repo`, install its declared dependencies, check the portable evidence,
start the Decision Lab, run the test suite and generate result figures without `materials/`.
The original-source metric audits need the external audit-source bundle. Metric audits additionally
need the raw archives listed in [BUNDLE_INDEX.json](../records/BUNDLE_INDEX.json). Request those
archives from the project team, preserve their relative layout and verify their SHA-256 values.
Set `EVIDENCE_ROOT` to the restored evidence directory. Its local default is
`../materials/artifacts/decision-study`; no reviewer is expected to have the author's filesystem.
Model reruns additionally require the pinned models, prepared inputs and GPU runtime described in
the [reproduction guide](REPRODUCIBILITY.md) and the study pages of [EXPERIMENTS.md](EXPERIMENTS.md).

Experiment source, analysis, tests, dependency declarations, scientific protocols, result summaries,
portable demo data and machine-readable acceptance receipts stay in Git. Course documents, writing,
slides and discussion transcripts are maintained under `materials`. Result-figure code and its
pinned plotting dependencies live in `analysis/`, so relocating the manuscript does not remove
analysis code from the repository.

The default CPU reproduction selects seven experiment/analysis checks. Manuscript compilation is
an additional explicit option:

```bash
bash scripts/reproduce_cpu.sh --strict --only lab,figures
bash scripts/reproduce_cpu.sh --strict --paper-dir ../materials/paper
```

The second command also requires the raw inputs for the audit steps. Each missing selected input
fails strict mode. Platform-conditional pytest skips remain visible and are reported separately.

## Migration provenance

The 22 November 2026 migration separated source and materials. The course repository starts with
a new root commit at `jzdscience/e6998_decision_models`. The original repository and its complete
history are archived under `materials/archive/legacy-repo-2026-11-22`; its four linked worktrees
remain in the local validation archive. Original audit-source objects are distributed in an external
SHA-pinned bundle, restored with `scripts/restore_audit_history.py`; see the reproduction guide. The original scientific files,
protocols, accepted experiment reports, raw archives and receipts retain their original bytes.
Historical paths inside receipts record original execution locations and must not be rewritten.

The previous source tree was backed up with all tracked and non-ignored untracked files before
migration; its hash manifest and move map are in the local migration archive. Paper-specific layout
receipts now accompany the manuscript. Mixed paper/demo integration receipts stay in `records/`
because they also establish the portable application's provenance. Their old paper paths are
historical references, not files required to run the current code repository.

The GPU server's absolute runtime paths and allocations are unchanged. Local environments are
recreated at the new path; archived environments are not the supported installation route.
