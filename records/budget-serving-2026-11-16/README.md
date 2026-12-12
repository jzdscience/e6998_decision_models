# Budget-serving software acceptance and node release (2026-11-16)

This folder records the local software acceptance and the node release of the budget-serving
protocol `anli-budget-serving-v1` revision 1 on 2026-11-16, the day before the node run. The run on
2026-11-17 and its acceptance are
documented in [reports/budget-serving-2026-11-18/README.md](../../reports/budget-serving-2026-11-18/README.md)
and [budget-serving-return-2026-11-18-acceptance.json](../budget-serving-return-2026-11-18-acceptance.json);
the frozen design is [configs/budget_serving_protocol.json](../../configs/budget_serving_protocol.json).

## Files

| File | Content |
|---|---|
| `README.md` | This description |
| [software-acceptance.json](software-acceptance.json) | Local acceptance with status `SOFTWARE_ACCEPTED_LOCALLY_NODE_PENDING`: release base commit and branch, test counts with every skip reason, the whole-command simulation, mutation evidence, the final-round fixes, the SHA-256 of the 48 released files and the known limits |
| [node-release.json](node-release.json) | Published release with status `PUBLISHED_SOFTWARE_NODE_PENDING`: branch, commit and parent, the acceptance review items and inventory check, the node command, the output root, the instruction to download every file named in `exports/TRANSFER-*.json` (embedding archive parts included) and the release limits |

## Release

The node branch `anli-budget-serving-2026-11-16` starts from commit
`41dfb7547698691634fa0e5a4b8f87824436fc8f` and adds only what the budget-serving study needs: the 17
modules of `decision_study/budget_serving/`, `configs/budget_serving_protocol.json`,
`scripts/run_budget_serving.sh`, `scripts/archive_learnability_embeddings.py`, seven test files with a
fixture of captured StartLux responses, the runbook and protocol description, and the Study 4 report
and acceptance records they link to. A commit cannot contain its own SHA, so
[node-release.json](node-release.json) records the release commit
`cb817901f35401855cea7bd92cccc8551f46044d`. The commit is among the required commits of the
audit-source history bundle listed in [AUDIT_SOURCE_HISTORY.json](../AUDIT_SOURCE_HISTORY.json), and
`scripts/restore_audit_history.py` imports it into a fresh clone. The node command below writes its
output under `<runtime-root>/results/aux-anli-budget-serving-v1`.

```bash
bash scripts/run_budget_serving.sh <runtime-root>
```

The acceptance review of the release covered the freeze bindings and inventory, the attempt
history, the recording and replay of malformed HTTP responses, the trace writer and the 50-path
release diff with a clean worktree. All 48 committed inventory files matched, the 312 preserved frozen
scientific files were unchanged, and the only other change against the baseline was a Finder metadata
file.

## Tests

| Scope | Result |
|---|---|
| Full pytest in the release checkout (root `.venv-lab`, Python 3.13.3, release directory first on `PYTHONPATH`) | 828 passed, 46 skipped, 64 subtests, exit 0 (191.2 s) |
| The seven budget-serving and archive test files in the main worktree | 107 passed, 2 skipped (Linux-native runtime) |

All 46 skips in the release run depend on the environment or on archived evidence: Linux-native
process ownership and pidfd tests (2 in the budget runtime, 6 in Study 4 code), historical returns
that are not installed (20 direct-accuracy matrix, 6 9B serving follow-up and 8 Study 2 (V2) Lab
tests), optional CPU environments or data caches (3), and one fixed-input test that needs the Study 4 extraction, which ran and passed in
the main worktree. Loopback HTTP tests and a whole-command simulation also ran. An earlier run with
929 passed and 22 skipped came from the main worktree before the final fixes and does not describe
this release.

The whole-command simulation used 10 cells (5 conditions × 2 rates × 1 repeat), 40 synthetic
eligible-dev inputs, 90 synthetic development rows and windows of about 1 s. Slurm, the
process-ownership self-test, GPU listing and the StartLux services were fakes, while the controller,
`runtime.supervise`, the worker command, acceptance, freeze, gold gate, audit and export ran as real
code. The production protocol stays at 60 cells, 1,737 inputs and 120-second windows.

## Mutation evidence

| Source | Result |
|---|---|
| Self-check harness on an early draft (summaries only) | 26 mutants, 25 caught. The survivor removed an explicit check that StartLux-9B starts after its permit, which the verified order of the attempt log already implies |
| Isolated source copies, with the full pytest output kept for each mutant | 7 mutants, all caught at the intended assertion: freeze binding, freeze inventory, attempt history, `null` body text, JSON claim replay, `null` byte count, strict JSON trace writer |
| Independent reviewers' isolated copies | Runtime 6, archive helper 5, captured responses 7 |

The independent acceptance also reported 14 of 14 captured-response tests, 10 of 10 protocol-audit
regressions and 28 runtime tests passed with 2 Linux-only skips in its environment. After the fixes,
a reviewer's freeze-reproduction script exited 0. The unmodified audit passed with 386 frozen files,
and a copy whose manifest had been emptied and whose digest had been rewritten was rejected at the
freeze binding.

## Final-round fixes

1. Freeze verification recomputes every binding from disk. The evidence inventory and digests must
   match exactly, with only the session, self-test pointer, status and Finder metadata excluded, and
   the token receipt, the three preflight receipts, all cell receipts and the source fingerprint must
   match their actual SHA-256.
2. Each accepted receipt requires the stage's attempt folders to equal its recorded earlier attempts
   plus itself, so a failed or interrupted attempt cannot be deleted.
3. Unusable HTTP 200 bodies (JSON `null`, non-JSON, non-UTF-8, oversized or with an invalid answer) are
   recorded as failed calls with an explicit decode phase that the audit replays, and a valid answer
   cannot be relabelled as a failure.
4. Trace rows tolerate `NaN`, infinities and lone surrogates from malformed answers without failing
   the cell, and HTTP errors are classified before the size limit.
5. The runbook no longer says that logs over 32 MiB stay out of the bundle; every file under the freeze
   is packaged.

The execution conventions fixed at this point (pair-control mapping, a 1,200-second limit for each of
the four tokenizer reports, the exact seed derivation, the `router_input` and `invalid_response`
failure rules, the fixed driver identity, start margins based on the full watchdog ceiling, and an
offline audit on the same released source) are listed in the
[budget-serving report](../../reports/budget-serving-2026-11-18/README.md).

## Limits at release

1. No node, GPU, co-residency, KV-cache, latency or formal-cell run had happened.
2. The Linux-native ownership and pidfd tests are skipped on macOS; the node runs the native self-test
   before any GPU work.
3. A node with a different GPU driver cannot continue the study without a new protocol revision and
   output root.
4. The offline audit must run in the released source checkout recorded in `study.json`.
5. The embedding archive step stores the Study 4 embedding bytes only and performs no text-head refit.

The original Chinese text of this file, preserved at tag `course-submission-2026-11-22`, is at
<https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/records/budget-serving-2026-11-16/README.md>.
