# Study 4 full text-head refit (accepted 2026-11-18)

The embedding supplement returned on 2026-11-18 contains the 176 frozen MiniLM pair-embedding arrays
of Study 4, 22,437 rows of 1,536 float32 values each. The compact bundle accepted on 2026-11-15 had
left these arrays out, so that acceptance could recompute the objective and gradient of the front-only
heads alone. On a local CPU, this refit re-ran fitting, candidate selection, threshold search and
scoring of both evaluation populations for all 12 configurations from the original vectors, and a
separately written implementation that imports no project code checked every result.

The final run (run-05) ended with status `PASS_FULL_TEXT_REFIT_REPRODUCED`, with all 28 gates and
1,472 checks passing. Every discrete decision equalled the frozen record, the largest coefficient
difference was 1.1e-12 and the largest score difference 9.2e-12, and the primary Study 4 contrast
stayed at +0.921 pp (95% CI −0.114 to 1.882 pp). A rerun from the archived ZIPs in the evidence root
(run-06) produced the same numeric receipt. The compact receipt of run-05 is
[refit-summary.json](refit-summary.json).

## Design

| Item | Setting |
|---|---|
| Purpose | Reproduce the frozen Study 4 computation from the returned vectors without re-selecting anything or changing the protocol |
| Compact bundle | 76,459,118 bytes, SHA-256 `08d88006855aef956bac8722293e24f333afd6cb4249f400dd9393cdf9649874`, 1,457 members, all 1,455 manifest files matched |
| Embedding supplement | Three returned parts joined into 130,758,157 bytes, SHA-256 `b1db99604470463184c7ffda38e07e1f0858dd4db6050d9bc9d39e0ec4f687d5`; its 355 members match the manifest and the frozen hashes. Archived as `records/bundles/learnability-embeddings-20261118-b1db99604470.zip` in the evidence root |
| Freeze record | `freeze.json`, SHA-256 `a1b4d4e2b17ce3f57cda7de7d8c1190f21e89601da04ab2b084647b901f6a967`; the copies in the supplement and the compact bundle are identical |
| Released helper | `scripts/archive_learnability_embeddings.py` exported from commit `cb817901` (SHA-256 `e1c7cf461b79e81e8105aac404862bb622386bcacd25cfe0e81c80452acd2786`) and run with `--verify-only --strict` on a byte-identical copy: `PASS_ARCHIVED_ONLY`, 176 arrays, no new file in the copy |
| Overlay | Compact bundle plus supplement. The 179 overlapping members are byte-identical to the compact bundle, and the 176 added arrays are exactly the files that `OMITTED_FEATURES.json` declares |
| Arrays | All `<f4`, C order, shape (rows, 1536) and finite; largest deviation of a row norm from 1 is 6.1e-9; the receipt ID order equals the collection inputs and the prepared examples |
| Historical source | 152 files exported from commit `41dfb75`, byte-identical to the source hashes recorded by the study |
| Historical replay | A child process started with `-I -B` that imports project modules only from the exported pinned source. It first runs `verify_freeze` on the overlay without the omission allowance, the first check of the complete freeze including the 176 arrays, then calls `fit_suite`, `score_suite` and `evaluate_suite` with the original L-BFGS, L2 grid [1, 0.1, 0.01], gradient tolerance 1e-6 and selection and threshold rules. It covers 12 configurations, 36 candidate pairs and 72 stored heads, which are 54 distinct fitting problems because each front-correctness head is stored once in each of the two fallback cells. The replay took 13 s, 3.0 s of it fitting |
| Independent check | Separately written NumPy code. Mean binary cross-entropy plus an L2/2 slope penalty (intercept unpenalized) in softplus form, sigmoid in tanh form, and a damped Newton solver with the exact Hessian started from the intercept logit. Exact quota, threshold search, counts and metrics are reimplemented. The seven front features are rebuilt from the raw StartLux-4B answers and joined to the 1,536-dimensional vectors; standardization uses only the nested 1,800, 6,000 and 18,000 fitting subsets |
| Tolerances | Written to a pre-registration file at 2026-11-18 08:15:11 UTC, before any overlay, replay or comparison (file SHA-256 `e83266f688ad05e4fec462e990597e1eb4c3ead9b7a553c0e05b670463b0add7`, canonical tolerance SHA-256 `db43c0357fe600db2f1db643a89db90150ab3f825de49050e4900a95b1979b44`). [tolerance-preregistration.json](tolerance-preregistration.json) is a byte-identical copy that keeps the original timestamp, and the script checks the tolerances in its code against it. Discrete decisions are compared for exact equality |
| Environment | Both paths: Python 3.13.3, NumPy 2.3.5, Apple Accelerate BLAS and LAPACK, macOS 26.6.2 arm64, one BLAS thread. The node fit used the same NumPy version in `.venv-cheap-baselines` on RHEL 8 x86_64; the bundle does not record the node's BLAS |
| Tests | [tests/test_reproduce_learnability_refit.py](../../tests/test_reproduce_learnability_refit.py), 42 tests on synthetic data |

## Results

### Historical replay against the frozen records

The replayed `models.json`, both score files and the evaluation results differ from the frozen files
at the byte level. All 54 L-BFGS iteration counts equal the frozen ones (8 to 71 iterations). The
largest absolute coefficient difference is 1.3e-15 for front heads and 1.1e-12 for text heads, the
largest L2 distance is 8.6e-12, equal to 2.4e-9 of the strong-convexity radius bound, and objective
values differ by at most 1.1e-16.

The 36 selection counts, the 12 selected candidates, the 12 threshold decisions (whether a threshold
exists, its deferrals and net correct answers) and the selection-set deferral sets of the 7 non-null
thresholds all equal the frozen record. Non-null threshold values differ by at most
1.4e-12. Across the 24 score vectors (12 configurations × 2 populations) the largest difference is
9.2e-12 for text and 1.2e-15 for front, and all 24 rank orders are identical. The exact-quota deferral
sets (173 of 1,737 on eligible dev, 180 of 1,800 on the holdout) and the deferral sets of the frozen
thresholds are identical too. The threshold rule applies no 10% truncation at run time, so
`startlux9b/n18000/front` still defers 438 of 1,737 eligible-dev inputs.

The pre-registered replay-versus-frozen bounds follow from the convergence condition and cover any two
iterates that meet the 1e-6 stopping rule, so they are wide: up to 5.8e-3 for the coefficient radius
and up to 0.11 per element for text scores. The observed differences are eight to nine orders of
magnitude smaller, and this part of the evidence rests mainly on those observed differences and on the
exact equality of every discrete decision.

`evaluate_suite` run on the replayed scores reproduces every reported metric and both bootstrap
intervals of the accepted results. Only `frozen_scores_sha256` differs, because the scores are not
bitwise equal. The primary contrast (eligible dev, Qwen3.5-9B fallback, 18,000 labels, text minus
front) remains +0.921 pp with 95% CI −0.114 to 1.882 pp.

| Configuration | Selected L2 | Selection correct, L2 = 1 | L2 = 0.1 | L2 = 0.01 | Frozen threshold | Selection deferrals | Selection net gain | Eligible-dev threshold deferrals |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen9b/n1800/front | 1 | 825 | 820 | 819 | none | 0 | 0 | 0 |
| qwen9b/n1800/text | 0.1 | 819 | 827 | 825 | 0.258033 | 11 | 1 | 11 |
| qwen9b/n6000/front | 1 | 825 | 812 | 811 | none | 0 | 0 | 0 |
| qwen9b/n6000/text | 0.1 | 821 | 823 | 821 | none | 0 | 0 | 0 |
| qwen9b/n18000/front | 1 | 823 | 822 | 815 | none | 0 | 0 | 0 |
| qwen9b/n18000/text | 0.01 | 821 | 822 | 825 | 0.100886 | 32 | 1 | 64 |
| startlux9b/n1800/front | 0.01 | 828 | 828 | 830 | 0.079454 | 14 | 2 | 38 |
| startlux9b/n1800/text | 0.1 | 824 | 827 | 826 | none | 0 | 0 | 0 |
| startlux9b/n6000/front | 0.01 | 828 | 829 | 831 | 0.036051 | 66 | 4 | 250 |
| startlux9b/n6000/text | 1 | 831 | 831 | 831 | 0.026571 | 87 | 3 | 107 |
| startlux9b/n18000/front | 0.01 | 828 | 829 | 833 | 0.027109 | 87 | 5 | 438 |
| startlux9b/n18000/text | 0.01 | 829 | 830 | 832 | 0.098801 | 87 | 4 | 156 |

All three candidates of `startlux9b/n6000/text` answered 831 selection inputs correctly, and the fixed
tie rule took the larger L2 = 1.

### Independent check

At the frozen and the replayed coefficients, the independent code reproduced the recorded objective to
within 1.7e-16 and the standardization means and scales to within 2.8e-17. The largest gradient
infinity norm at the frozen coefficients over the 54 problems is 9.88e-7, below the protocol tolerance
of 1e-6. The kind, sample count, positive count and L2 of all 72 head records agree with their fitting
subsets, and the two stored copies of each front-correctness head are identical.

The Newton solver converged on all 54 problems within 9 iterations, with gradient infinity norms of at
most 1e-10, and the smallest Hessian eigenvalue per problem lies between 0.0051 and 0.137. The
precondition of the strong-convexity bound was also checked on the data. Within each problem the training logits
at the frozen and replayed coefficients move at most 0.0013 from the Newton point, less than log 2,
and since the derivative of log p(1 − p) with respect to the logit is at most 1 in absolute value,
the Hessian along the segment stays at least half the Hessian at the Newton point. The coefficient and
objective bounds with strong-convexity constant λ_min/2 therefore hold. The largest L2 distance from
frozen coefficients to the Newton optimum is 4.0e-4, at most 40% of the radius bound, as expected when
L-BFGS stops at a 1e-6 gradient tolerance. The Newton optimum serves only to certify coefficients and
produced no alternative selection or evaluation result.

Recomputed from the frozen heads, the 36 selection counts, the 12 selected candidates and the 12
threshold searches all match. The selection rule takes the candidate with the most correct selection
answers and breaks ties toward the larger L2. The threshold search considers positive gains only,
allows at most 90 selection-set deferrals and updates only on strict improvement, so ties keep fewer
deferrals. Evaluation scores recomputed from the frozen coefficients differ from the saved scores by at
most 1.2e-15. Evaluation gold was read only after the replayed scores had been written. An independent
recount on the replayed scores of the quota and threshold metrics for all 24 cells of both populations,
and of the text − front differences, equals the accepted results.

### Mutation checks and tests

All 18 isolated in-memory mutants were rejected by the intended gate: one embedding byte flipped, two
row IDs swapped in a receipt, a float64 array, a Fortran-ordered array, an unsafe member path, a
supplement that replaces different bytes, a text coefficient +1e-3, one fitting label flipped, a
selection count +1, a frozen threshold +1e-6, a changed selected candidate, one saved score +1e-8, a
deleted replay radius entry, a radius entry under a wrong key, a replayed threshold +0.5, one replayed
score +0.5, the lowest replayed score moved into the deferral set, and a reported correct count +1.
The sizes of the last three replay mutants match the wide convergence bounds above; smaller
perturbations that would change a deferral decision are caught by the mask gates.
`tests/test_reproduce_learnability_refit.py` checks NPY parsing, path safety, the overlay rules, quota
ties, threshold search against brute-force enumeration, gradients against finite differences, Newton
certification, exit code 2 for a missing prerequisite, and rejection of a missing radius entry and of
a logit displacement above log 2; all 42 tests passed.

### Run history

Runs before the accepted one found problems in the refit script itself. None of the fixes changed a
pre-registered tolerance, and every run is kept outside Git as a diagnostic.

1. run-01 stopped while writing JSON, because the radius between replayed and frozen coefficients was
   looked up under a wrong key, fell back to infinity and was refused by the strict JSON writer. The key
   was corrected.
2. In run-02 four cells had differing selection-set threshold masks. Each frozen threshold equals a
   gain computed by the historical code, the independent code computed the same input's gain 1 to 2
   ulp (at most 2.2e-16) away, and that one input at the cut point moved in or out, while deferral
   counts and net gains always agreed. The gate now lets each side build its mask from the cutoff its
   own threshold rule picks from the same gains, and the masks must still be equal; in run-03 all 7
   checks of this gate passed.
3. In run-02 and run-03 the independent Newton solver stalled at the floating-point floor on
   `text/n1800/L2=0.1/startlux9b`. The gradient had reached 2.4e-10, but the expected decrease of
   2.8e-18 was below the resolution of an objective near 0.16, so the Armijo rule could accept only a
   near-zero step. The solver now accepts a full Newton step in this case only when it shrinks the
   gradient, and the problem then converged within 6 iterations.
4. run-04 passed every gate, after which the acceptance review noted that a missing radius still fell
   back to the rounding floor alone and that the strong-convexity bound lacked a curvature check along
   the segment, and asked for a tracked copy of the pre-registration.
5. run-05 added a gate that fails on a missing or non-finite radius entry, the log 2 displacement check
   and 5 new mutants. It is the final result and took 33 s. run-06 repeated the refit from the archived
   supplement ZIP and compact bundle; its numeric receipt equals run-05 and only the input-source
   fields differ.

## Interpretation and limits

1. The returned vectors and the frozen recipe reproduce the frozen fit, selection, thresholds, scores
   and every reported metric of the text routers; cross-platform numerical differences are of order
   1e-12 and change no decision.
2. The vectors were checked byte for byte against the frozen hashes. Regenerating them from the MiniLM
   weights was outside this check.
3. The historical replay and the independent check share the inputs and the recipe definition; the
   independent code shares no project source.
4. All evaluation outcomes had been viewed before this run. It confirms the frozen computation, changes
   no model selection or protocol and adds no new scientific conclusion.
5. Floating-point differences between platforms are reported against the pre-registered bounds, and
   decisions are compared exactly. The node's BLAS was not recorded and the exact source of the
   cross-platform differences was not traced; they are consistent with ordinary floating-point and
   platform differences.
6. The refit is an offline CPU replay and supports no serving, latency or SLO inference.

## Reproduce the refit

Prerequisites:

1. Git history that contains commits `41dfb75` and `cb817901`. The public repository starts from a new
   root, so import them first with
   `python3 scripts/restore_audit_history.py --bundle <path>/audit-source-history-2026-11-22.bundle`;
   [records/AUDIT_SOURCE_HISTORY.json](../../records/AUDIT_SOURCE_HISTORY.json) pins that bundle and
   lists both commits.
2. A Python interpreter with NumPy; the accepted runs used `.venv-cheap-baselines` (Python 3.13.3,
   NumPy 2.3.5). `--replay-python` selects the interpreter of the pinned child and defaults to the
   running one.
3. The compact Study 4 bundle, read by default from
   `<evidence-root>/records/bundles/anli-learnability-complete-20261115-08d88006855a.zip`;
   `--bundle-zip` names another path.
4. The embedding supplement, passed with `--supplement-dir` as either the returned parts directory
   with its manifest and capture receipt, in which case the released helper runs again, or the archived
   joined ZIP. Without the flag the script reads `LEARNABILITY_EMBEDDINGS_DIR` or
   `<evidence-root>/records/bundles/learnability-embeddings-20261118-b1db99604470.zip`.

From the repository root:

```bash
.venv-cheap-baselines/bin/python -I -B scripts/reproduce_learnability_refit.py \
  --evidence-root <evidence-root> \
  --supplement-dir <evidence-root>/records/bundles/learnability-embeddings-20261118-b1db99604470.zip \
  --preregistration reports/learnability-refit-2026-11-18/tolerance-preregistration.json \
  --output <new-output-directory>
```

`--evidence-root` falls back to the `EVIDENCE_ROOT` environment variable and then to the project's
local default evidence directory. Exit code 0 means every gate passed, 1 an evidence or reproduction
failure and 2 a missing prerequisite. The output directory must be new; the script only reads the original
ZIPs and supplement, so downloaded originals stay unchanged. The script fixes every BLAS thread
variable to 1 before NumPy loads.

The output directory holds `inputs/` (byte copies of the supplement and the joined ZIP),
`released-helper/` (helper output), `overlay/` (compact bundle plus the 176 arrays),
`historical-replay/` (replayed models, scores, results, environment and logs), `per-head.json`,
`per-score-vector.json`, `independent-newton-coefficients.npz`, `summary.json` and `receipt.json`.
For the accepted run, `summary.json` equals [refit-summary.json](refit-summary.json). The full outputs
of runs 01 to 06 stay outside Git, and the complete audit is archived under
`records/audits/learnability-refit-2026-11-18` in the evidence root.

## Files

| File | Content |
|---|---|
| `README.md` | This summary |
| [refit-summary.json](refit-summary.json) | Compact numeric receipt of run-05: per-cell selections and thresholds, the 28 gates with check counts, replay and independent-check statistics, input identities, environments, mutants, metrics and limitations |
| [tolerance-preregistration.json](tolerance-preregistration.json) | Byte-identical copy of the tolerance pre-registration written before the comparison, with its rules, tolerances and rationale |

The acceptance record pins the SHA-256 of `refit-summary.json` and of the original Chinese report
`RESULTS_ZH.md`, which is preserved at tag `course-submission-2026-11-22`.

## Provenance

- The acceptance record [records/learnability-embeddings-refit-2026-11-18-acceptance.json](../../records/learnability-embeddings-refit-2026-11-18-acceptance.json)
  has status `PASS_FULL_TEXT_REFIT_REPRODUCED` and lists the review items, the run history, the
  archived-ZIP rerun and the SHA-256 of the script and tests.
- The Study 4 results are in [reports/learnability-2026-11-15/README.md](../learnability-2026-11-15/README.md),
  and the audits of the compact bundle in [its audit description](../learnability-2026-11-15/audit/README.md).
- The refit code is [scripts/reproduce_learnability_refit.py](../../scripts/reproduce_learnability_refit.py).
- The original report, preserved at tag `course-submission-2026-11-22`, is at
  <https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/reports/learnability-refit-2026-11-18/RESULTS_ZH.md>.
