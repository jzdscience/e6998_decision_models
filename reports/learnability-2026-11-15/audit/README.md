# Independent audit: Study 4 (ANLI routing learnability)

The audits behind the 2026-11-15 acceptance re-derived the Study 4 results from the returned compact
archive. They re-parsed all 67,311 raw model answers and recomputed every reported metric and both
2,000-replicate bootstrap families from the saved predictions and frozen routing scores. They matched
the 22,437 inputs and their gold labels against the official ANLI source, recomputed the objective,
gradient and standardization of the 36 front-only heads, and replayed front candidate selection,
thresholds and the 21,222 frozen front-router evaluation scores. They also reconstructed the recorded
process lifecycle and the freeze-before-gold chronology. This folder keeps the selected receipts. The
raw ZIP, gold labels, full logs and per-input predictions stay outside Git, and the
[acceptance record](../../../records/anli-learnability-2026-11-15-acceptance.json) binds them to these
receipts by SHA-256.

The compact archive leaves out the 176 embedding arrays, so these audits did not replay text-head
fitting, text thresholds or text scores from the vectors. They checked that every stored text head is
finite, converged and bound to the right targets, that the text L2 winners agree with the saved
selection counts and the tie rule, and they recomputed all text metrics from the frozen text scores.
The [2026-11-18 refit](../../learnability-refit-2026-11-18/README.md) later replayed the text heads
from the returned arrays. The stop records are packaged evidence, so no audit observed the node's GPU
directly, and the serial predictions measure no online serving or SLO behaviour.

## Inputs

| Input | Location |
|---|---|
| Compact archive | `<evidence-root>/records/bundles/anli-learnability-complete-20261115-08d88006855a.zip`, SHA-256 `08d88006855aef956bac8722293e24f333afd6cb4249f400dd9393cdf9649874`, 76,459,118 bytes |
| Extraction | `<evidence-root>/results/returned-learnability-complete-2026-11-15` |
| Independent scripts and full audit outputs | `<evidence-root>/records/audits/anli-learnability-2026-11-15/` |
| Pinned source | A separate checkout of commit `41dfb7547698691634fa0e5a4b8f87824436fc8f` with NumPy; the commit comes from the audit-source history bundle restored by `python3 scripts/restore_audit_history.py --bundle <path>/audit-source-history-2026-11-22.bundle` |
| Fitting audit only | The official ANLI source ZIP (SHA-256 `e5c058f2bb4e6190b0651badca2c590e45db95248f8b28cde674615ee40820bf`) and the pinned MiniLM tokenizer (SHA-256 `be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037`) |

The independent scripts import no project evaluation or fitting function. They first ran in a
Git-ignored `.validation/` folder of the source checkout and keep the local paths and file SHA-256
values of that run, so the archived copies need configuring before use. The statistics script needs
NumPy and a sibling `extracted/` directory; the fitting audit also needs the ANLI source ZIP, the
tokenizer and the release checkout; the lifecycle audit also needs the release checkout. On another
machine, set these locations first, keep a copy of the original script and record the changes.
Run audit code from the pinned checkout and never from code shipped inside the bundle.

## Command

The official audit runs from the pinned checkout on the absolute path of the extraction:

```bash
python -B -m decision_study.learnability audit \
  --output-dir <evidence-root>/results/returned-learnability-complete-2026-11-15
```

The CPU replay from this repository exports the pinned source from Git, checks it against the bundle
and runs the official audit in isolation. It needs the restored audit-source history, Git and NumPy,
and uses `.venv-lab/bin/python` unless `DECISION_PYTHON` names another interpreter.

```bash
EVIDENCE_ROOT=<evidence-root> bash scripts/reproduce_cpu.sh --strict --only audits-learnability
```

The adapter runs the same replay on its own and needs an output directory that does not exist yet:

```bash
.venv-lab/bin/python -I -B scripts/audit_learnability_return.py \
  --evidence-root <evidence-root> \
  --output <new-audit-output>
```

The learning-curve figure reads the saved summary values and fits nothing. It was made with
Matplotlib 3.11.2; run from the repository root:

```bash
python reports/learnability-2026-11-15/plot_results.py \
  --results reports/learnability-2026-11-15/results.json \
  --output reports/learnability-2026-11-15
```

## Outputs and acceptance

| Receipt | What it covers | Status |
|---|---|---|
| [archive-check.json](archive-check.json) | ZIP SHA-256 and size, 1,457 members, 1,455 manifest files verified (the manifest and the omitted-feature list are handled separately), 176 omitted matrices bound to the freeze, no unsafe or duplicate member | `PASS` |
| [official-audit.json](official-audit.json) | Official audit of the pinned code over the packaged evidence, with all recomputed results for both populations | `PASS_PACKAGED_EVIDENCE` |
| [statistics.json](statistics.json) | NumPy-only re-parse of 67,311 raw answers (176 chunks per model), 44,874 probability vectors, 934 scalar comparisons, both intervals, per-round direct accuracies; a wrong correct count and a wrong interval end were both caught as negative controls | `PASS_INDEPENDENT_NUMERICAL_AUDIT` |
| [fitting.json](fitting.json) | Exact match of 22,437 inputs and gold with the official source, role and stratum counts, nested-set prefixes and zero premise overlap, 72 head records (54 unique), objective and gradient of 36 front heads (largest error 1.1e-16), 21,222 front scores (largest error 2.22e-16), 44,874 re-tokenized fields with 1,902,732 tokens (longest 214, none over 254), separation of fitting and evaluation gold | `PASS_WITH_STATED_SCOPE_LIMITS` |
| [lifecycle.json](lifecycle.json) | 152 source files, native process-ownership gate (unrelated decoy survived), timings of the 90-input preflight and the formal collection, hardware, 9 stop receipts with an empty GPU, freeze before evaluation gold; 590,543 assertions | `PASS_RECORDED_LIFECYCLE` |
| [source-proof.json](source-proof.json) | Line-numbered excerpts with SHA-256 of the pinned source behind the lifecycle claims | Evidence file |

The CPU replay passes when all five of its steps succeed:

1. It checks the ZIP size and SHA-256, unpacks it safely and verifies the 1,455 manifest files; the
   manifest itself and the omitted-feature list are handled separately.
2. It exports the pinned commit from Git and compares it byte for byte with the 152 source files bound
   in the bundle before running anything.
3. It runs the audit with `python -I -B` and an explicit source path and checks the import location, so
   an editable install or `PYTHONPATH` cannot take precedence.
4. The pinned audit re-parses the raw answers, validates the freeze and evaluation receipts and
   recomputes every reported metric and both bootstrap families from the saved predictions and frozen
   routing scores.
5. It requires process success and `PASS_PACKAGED_EVIDENCE` in the JSON, and the result must equal the
   SHA-pinned accepted official receipt and [results.json](../results.json).

The replay writes `official-audit.json`, `official-audit.stderr` and `receipt.json` to the new output
directory and removes its temporary source and extraction trees. Exit code 0 means pass, 2 a missing
prerequisite and 1 an evidence or audit failure. Without `--strict`, `reproduce_cpu.sh` reports a
missing prerequisite as SKIP; with `--strict` any skipped selected step fails. A wrong ZIP, an altered
accepted summary or a failed audit fails in both modes. The returned archive, the reports in this
repository and the old frozen files stay unchanged.

[results.json](../results.json) one level up is a byte copy of `evaluation/results.json` from the
archive, and [NODE_REPORT.md](../NODE_REPORT.md) keeps the bytes of the node's `REPORT.md`. The
acceptance record lists these receipts under `selected_evidence` and records the status
`PASS_PACKAGED_EVIDENCE_AND_INDEPENDENT_AUDITS`. The Chinese text that this file replaces, preserved
at tag `course-submission-2026-11-22`, is at
<https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/reports/learnability-2026-11-15/audit/README.md>.
