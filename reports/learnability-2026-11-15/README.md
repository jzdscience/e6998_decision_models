# Study 4: ANLI routing learnability (accepted 2026-11-15)

Study 4 tested whether a deferral router for ANLI improves when frozen MiniLM text features are added
to the information the front model already provides. StartLux-4B (StartLux-Decision-v1.1-4B-Instant)
answered first, and Qwen3.5-9B (primary) or StartLux-9B (secondary) answered the deferred inputs. Each
of the three models answered all 22,437 prepared inputs, which gave 67,311 formal predictions, plus
270 preflight predictions on 90 development inputs. Routers were fitted on 1,800, 6,000 or 18,000
train-source labels and evaluated at an exact offline 10% deferral quota on 1,737 eligible
official-dev inputs (1,540 premise groups) and on a 1,800-input train-source holdout.

In the pre-specified primary comparison (18,000 fitting labels, Qwen3.5-9B fallback, eligible dev)
the text router answered 16 more inputs correctly than the front-only router, a difference of
+0.921 pp (95% CI −0.114 to +1.882 pp). Its accuracy of 71.91% stayed below direct StartLux-4B at
72.71%, which answered 14 more inputs correctly. A hindsight oracle with the same 173 deferrals reached
80.54%. On the train-source holdout the same contrast was −0.611 pp (95% CI −1.212 to +0.220 pp).

## Design

The four input roles share no normalized premise.

| Role | Inputs | Premise groups | Use |
|---|---:|---:|---|
| Fitting | 18,000 | 4,813 | Nested training sets of 1,800, 6,000 and 18,000 labels over nine round × class strata (200, 666 or 667, and 2,000 per stratum) |
| Selection | 900 | 93 | Choice of the L2 penalty and of the deployment threshold; 100 per stratum |
| Eligible dev | 1,737 | 1,540 | Primary evaluation population, each input weighted equally; R1 374, R2 484, R3 879 |
| Train-source holdout | 1,800 | 199 | Secondary evaluation population; 200 per stratum |

| Item | Setting |
|---|---|
| Status | The protocol `anli-learnability-full-v1` revision 1 was fixed on 2026-11-13, before any formal prediction ([configs/anli_learnability_full_protocol.json](../../configs/anli_learnability_full_protocol.json)), so the primary comparison is pre-specified. The 2026-11-12 draft is [configs/anli_learnability_protocol.json](../../configs/anli_learnability_protocol.json) |
| Source data | ANLI official release, ZIP SHA-256 `e5c058f2bb4e6190b0651badca2c590e45db95248f8b28cde674615ee40820bf` |
| Exposure screen | After NFKC, casefolding and whitespace normalization, every official dev input whose premise or input matched one of the 5,990 historically used ANLI inputs was removed, which left 1,737 of 3,200 (R1 374 of 1,000, R2 484 of 1,000, R3 879 of 1,200). The R3 share rose from 37.5% to about 50.6% |
| Allocation | Seed 20261112. Premise groups in SHA-ranked order with a guard on future stratum capacity, allocated to the train holdout, then selection, then fitting. Official-test premises (2,854 groups) never enter the new train-source roles, and the train holdout also excludes every historically used group. Two conflicting train inputs and 112 same-label duplicates were dropped. Train labels were used for stratified allocation; dev labels were dropped during preparation |
| Models | Front StartLux-4B; fallbacks Qwen3.5-9B and StartLux-9B; text encoder MiniLM (all-MiniLM-L6-v2, revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, ONNX). All weights frozen; model revisions are in [docs/REPRODUCIBILITY.md](../../docs/REPRODUCIBILITY.md) section 4 |
| Router arms | `front` uses seven features: three class probabilities, three predicted-class indicators and log1p of the input character count. `text` adds a 1,536-dimensional MiniLM pair representation, the L2-normalized concatenation of u, v, abs(u − v) and u·v, where each field is split into chunks of 254 content tokens and pooled with content-count weights without truncation |
| Learner | Two logistic correctness heads per router (front model correct, fallback correct); gain = fallback probability − front probability. Standardization fitted on fitting data only. Objective = mean binary cross-entropy + L2/2 × squared slopes with the intercept unpenalized, solved by deterministic NumPy L-BFGS (history 10, at most 1,000 iterations, gradient tolerance 1e-6, Armijo constant 1e-4) |
| Candidates and selection | L2 ∈ {1, 0.1, 0.01}, one value shared by both heads. The candidate with the most correct answers on the selection set at an exact 10% quota is kept, and ties go to the larger L2. 12 configurations (2 fallbacks × 3 fitting sizes × 2 arms), 36 candidate pairs, 72 stored heads |
| Offline routing | Exact quota floor(0.1·N), 173 of 1,737 on eligible dev and 180 of 1,800 on the holdout, ranked by gain over the whole evaluation batch; ties broken by ascending sample ID |
| Deployment threshold | A positive-gain cutoff chosen on the selection set with at most 10% deferral there, maximizing net correct answers, with ties to fewer deferrals and zero deferral allowed. It is applied unchanged to each evaluation population, and its realized deferral rate is reported as a secondary result |
| Primary endpoint | Eligible dev, 18,000 fitting labels, Qwen3.5-9B fallback: accuracy(text) − accuracy(front) at the exact quota |
| Interval | Paired percentile bootstrap over normalized premise groups, 2,000 replicates, seed 20261113, quota re-ranked in each draw, 95% level, conditional on the fitted models. A 1 pp practical reference is descriptive and carries no equivalence claim |
| Baselines | Direct StartLux-4B, Qwen3.5-9B and StartLux-9B; lowest front confidence at 10%; fixed-seed random selection at 10%; hindsight oracle at 10% |
| Secondary analyses | Other fitting sizes, the StartLux-9B fallback, the train-source holdout, deployment thresholds and official round weights (R1 0.3125, R2 0.3125, R3 0.375); descriptive, with no multiplicity correction |
| Freeze order | Fitted parameters, routing scores for both evaluation populations and supporting evidence were frozen before any evaluation label was read. Fitting ended at 04:37:26 UTC and evaluation gold was first read at 04:37:42 UTC on 2026-11-16 |
| Hardware | A Slurm GPU node with one NVIDIA L40S (48 GB) and 100 GB of host RAM; vLLM 0.31.0; GPU memory share 0.80, at most 64 sequences, 8,192-token limit, client concurrency 1, one model resident at a time |
| Source and run | Commit `41dfb7547698691634fa0e5a4b8f87824436fc8f` (152 source files bound in the bundle); one Slurm job, about 3 h 1 min from the start of the development preflight to the final status at 2026-11-16 04:38 UTC (2026-11-15 20:38 PST) |
| Result archive | `records/bundles/anli-learnability-complete-20261115-08d88006855a.zip`, SHA-256 `08d88006855aef956bac8722293e24f333afd6cb4249f400dd9393cdf9649874`, 76,459,118 bytes. It binds the hashes of the 176 embedding arrays and leaves out their bytes; the arrays came back later in `records/bundles/learnability-embeddings-20261118-b1db99604470.zip` (SHA-256 `b1db99604470463184c7ffda38e07e1f0858dd4db6050d9bc9d39e0ec4f687d5`) |

## Results

### Eligible dev (1,737 inputs)

Routed rows use 18,000 fitting labels and defer exactly 173 inputs (9.96%). A rescue is an input the
front model answered wrongly and the fallback answered correctly after deferral; a harm is the reverse.

| Method | Correct | Accuracy | Rescues | Harms |
|---|---:|---:|---:|---:|
| Direct StartLux-4B | 1,263 | 72.71% | — | — |
| Direct Qwen3.5-9B | 1,072 | 61.72% | — | — |
| Direct StartLux-9B | 1,295 | 74.55% | — | — |
| Qwen3.5-9B fallback, front router | 1,233 | 70.98% | 7 | 37 |
| Qwen3.5-9B fallback, text router | 1,249 | 71.91% | 14 | 28 |
| Qwen3.5-9B fallback, lowest confidence | 1,255 | 72.25% | 28 | 36 |
| Qwen3.5-9B fallback, random | 1,250 | 71.96% | 13 | 26 |
| Qwen3.5-9B fallback, hindsight oracle | 1,399 | 80.54% | 136 | 0 |
| StartLux-9B fallback, front router | 1,290 | 74.27% | 39 | 12 |
| StartLux-9B fallback, text router | 1,272 | 73.23% | 18 | 9 |
| StartLux-9B fallback, lowest confidence | 1,279 | 73.63% | 44 | 28 |
| StartLux-9B fallback, random | 1,267 | 72.94% | 15 | 11 |
| StartLux-9B fallback, hindsight oracle | 1,392 | 80.14% | 129 | 0 |

The primary contrast, text router minus front router with the Qwen3.5-9B fallback, is +0.921 pp with
95% CI −0.114 to +1.882 pp over 1,540 premise groups. Weighting the three rounds by their official
shares gives +0.849 pp, a pre-specified sensitivity point estimate. The Qwen3.5-9B oracle rescued 136
inputs without harm, 7.83 pp above direct StartLux-4B, and its other 37 deferrals left correctness
unchanged.

### Fitting size

![Accuracy of the front-only and text routers at 1,800, 6,000 and 18,000 fitting labels on eligible dev, with the Qwen3.5-9B fallback on the left and the StartLux-9B fallback on the right; dashed and dotted lines mark direct StartLux-4B (72.71%) and direct StartLux-9B (74.55%)](learning_curve.png)

| Fallback | Router | 1,800 labels | 6,000 labels | 18,000 labels |
|---|---|---:|---:|---:|
| Qwen3.5-9B | front | 71.04% | 70.41% | 70.98% |
| Qwen3.5-9B | text | 71.96% | 71.62% | 71.91% |
| Qwen3.5-9B | text − front (pp) | +0.921 | +1.209 | +0.921 |
| StartLux-9B | front | 74.04% | 74.09% | 74.27% |
| StartLux-9B | text | 72.83% | 72.88% | 73.23% |
| StartLux-9B | text − front (pp) | −1.209 | −1.209 | −1.036 |

### Train-source holdout (1,800 inputs, 180 deferrals)

| Method | Correct | Accuracy |
|---|---:|---:|
| Direct StartLux-4B | 1,609 | 89.39% |
| Direct Qwen3.5-9B | 1,456 | 80.89% |
| Direct StartLux-9B | 1,643 | 91.28% |
| Qwen3.5-9B fallback, front router (18,000 labels) | 1,602 | 89.00% |
| Qwen3.5-9B fallback, text router (18,000 labels) | 1,591 | 88.39% |

With the Qwen3.5-9B fallback at 18,000 labels, text minus front was −0.611 pp (95% CI −1.212 to
+0.220 pp, 199 premise groups). [NODE_REPORT.md](NODE_REPORT.md) lists every configuration and
baseline for both populations.

### Deployment thresholds (18,000 labels)

| Configuration | Selection-set deferrals (of 900) | Eligible-dev deferrals | Eligible-dev accuracy | Offline-quota deferrals |
|---|---:|---:|---:|---:|
| Qwen3.5-9B, front | 0 | 0 (0.00%) | 72.71% | 173 |
| Qwen3.5-9B, text | 32 | 64 (3.68%) | 72.31% | 173 |
| StartLux-9B, front | 87 | 438 (25.22%) | 74.32% | 173 |
| StartLux-9B, text | 87 | 156 (8.98%) | 73.29% | 173 |

The StartLux-9B front threshold deferred 87 of 900 selection inputs and 438 of 1,737 eligible-dev
inputs, so its realized rate on the new population was 25.22%.

## Interpretation and limits

1. The primary interval includes zero, so the study does not establish a reliable gain from text
   features. Its upper end lies above the 1 pp practical reference, so a practically useful gain is
   not ruled out either.
2. The primary text router (71.91%) stayed below direct StartLux-4B (72.71%). Text features cut part
   of the front router's harm (28 harms and 14 rescues against 37 and 7), yet the router still fell
   short of the direct front model. The results do not support a claim that text routing beats the
   direct front model or that it has learned to use the fallback's complementary answers reliably.
3. With the secondary StartLux-9B fallback the front router scored above the text router (74.27%
   against 73.23%), so the direction seen with Qwen3.5-9B does not hold for every fallback.
4. Qwen3.5-9B text accuracy was 71.96%, 71.62% and 71.91% at 1,800, 6,000 and 18,000 labels, with no
   monotone gain, and the StartLux-9B front router moved from 74.04% to 74.27%. These secondary point
   estimates do not establish a sample-size effect and give no basis for expecting gains from more
   labels or repeated runs of the same recipe. They also do not show that the complementarity is
   unlearnable, because the evidence covers only frozen features, the specified linear heads, the
   candidate penalties and the retained evaluation subset.
5. The two evaluation sources point in different directions (+0.921 pp on eligible dev, −0.611 pp
   on the train-source holdout). Stable transfer was not shown, and the difference cannot be
   attributed to any isolated distribution factor.
6. The hindsight oracle (80.54%) shows that the observed answers contain exploitable
   complementarity. Because it relies on labels that a router cannot see at prediction time, its
   accuracy is not an achievable performance guarantee. The primary text router also stayed below the observed accuracy
   of lowest-confidence routing (72.25%); that comparison is descriptive, and no confirmatory test or
   post hoc change of the primary method was added.
7. A threshold limited to 10% deferral on the selection set gave 25.22% on eligible dev for the
   StartLux-9B front router at 18,000 labels. Study 4 measured no online limiter and no SLO under
   arrival load, and its serial collection latencies cannot stand in for a serving experiment. The
   [budget-serving follow-up](../budget-serving-2026-11-18/README.md) later served that cascade online.
8. Because the intervals condition on the fitted models, they leave out the uncertainty from
   resampling the training data, refitting and reselecting models.
9. The round-weighted value (+0.849 pp) cannot recover the excluded inputs or remove the exclusion
   bias within a round.
10. Eligible dev holds the 1,737 of 3,200 official dev inputs left after excluding known premise
    exposure, so results on it do not estimate the complete dev set without bias. The train holdout is
    also a retained subset shaped by the allocation rule and quotas. Selection (900 inputs) spans 93 premise
    groups and the train holdout (1,800 inputs) 199, far fewer independent groups than rows.
11. The local exposure audit matched exact normalized premises and inputs on the audited machine, its
    Git history and archives. Semantic near-duplicates, other machines and upstream pretraining were
    outside its scope. The MiniLM model card lists SNLI and MNLI among its training sources, which
    neither shows nor excludes overlap with ANLI. On 2026-11-15 the first author stated that, to his
    knowledge, the dev set had no further use beyond the audited repository, the earlier project
    directory and the returned bundles; the statement is scoped provenance and gives no independent
    proof for other machines, team members or upstream training.
    [NODE_REPORT.md](NODE_REPORT.md) keeps its original line "External usage is unconfirmed", and the
    [statement record](../../records/anli-learnability-full-2026-11-13/external-usage-statement-2026-11-15.json)
    dates the later answer.
12. The compact bundle left out the 176 embedding arrays, so the 2026-11-15 acceptance could not replay
    text-head training, scores or threshold search from the vectors; all reported text metrics were
    recomputed from the frozen scores. The [2026-11-18 refit](../learnability-refit-2026-11-18/README.md)
    later reproduced the text heads from the returned arrays.
13. Both evaluation populations have now been viewed, so a later choice of features or penalties made
    on them would not count as independent confirmation. Further work on encoder training or online
    budget control would need its own research question, selection procedure and unused confirmatory
    data.

## Files

| File | Content |
|---|---|
| `README.md` | This summary |
| [NODE_REPORT.md](NODE_REPORT.md) | English report written by the node pipeline, byte-identical to `REPORT.md` in the archive; accuracy and deferral tables for every configuration and baseline in both populations |
| [results.json](results.json) | Byte copy of `evaluation/results.json` from the archive: per-configuration counts, accuracy, deferrals, rescues, harms and deployment-threshold results, baselines, text − front comparisons, both intervals, the round-weighted sensitivity and the SHA-256 of each frozen score file |
| [learning_curve.png](learning_curve.png), [learning_curve.pdf](learning_curve.pdf) | Accuracy by fitting size (figure above) |
| [plot_results.py](plot_results.py) | Draws the figure from `results.json` and fits or selects nothing; the command is in [audit/README.md](audit/README.md) |
| [audit/README.md](audit/README.md) | Scope, inputs and commands of the acceptance audits |
| [audit/archive-check.json](audit/archive-check.json) | Archive SHA-256, size, 1,457 members, 1,455 verified manifest files, 176 omitted matrices bound to the freeze |
| [audit/official-audit.json](audit/official-audit.json) | Output of the official audit run from the pinned source, status `PASS_PACKAGED_EVIDENCE`, with every recomputed result |
| [audit/statistics.json](audit/statistics.json) | Independent statistics audit: raw-answer re-parsing, metric and bootstrap recomputation, per-round direct accuracies, two negative controls |
| [audit/fitting.json](audit/fitting.json) | Independent data and fitting audit: match against the official source, role and stratum counts, nested-set checks, front-head objective and gradient checks, candidate selections, thresholds, token coverage |
| [audit/lifecycle.json](audit/lifecycle.json) | Lifecycle audit of the recorded run: source identity, native process-ownership gate, preflight and collection timings, hardware, stop receipts, freeze chronology |
| [audit/source-proof.json](audit/source-proof.json) | Line-numbered excerpts, with file SHA-256, of the five pinned source files whose process-ownership, collection-acceptance and freeze-before-gold logic the lifecycle audit relies on |

The acceptance record pins the SHA-256 of every file above except the two English READMEs. Its
`report_artifacts_sha256` entries for `RESULTS_ZH.md` and `audit/README.md` refer to the original
Chinese report and audit description, which are preserved at tag `course-submission-2026-11-22`.

## Provenance

- The acceptance record [records/anli-learnability-2026-11-15-acceptance.json](../../records/anli-learnability-2026-11-15-acceptance.json)
  has status `PASS_PACKAGED_EVIDENCE_AND_INDEPENDENT_AUDITS`, and [audit/README.md](audit/README.md)
  describes the audits behind it.
- Data allocation and exposure are recorded in
  [data-allocation.json](../../records/anli-learnability-full-2026-11-13/data-allocation.json),
  [input-audit.json](../../records/anli-learnability-preparation-2026-11-12/input-audit.json) and
  [anli-exposure-inventory-2026-11-12.json](../../records/anli-exposure-inventory-2026-11-12.json).
- Software acceptance was recorded for [phase one](../../records/anli-learnability-preparation-2026-11-12/software-acceptance.json),
  for the [full pipeline](../../records/anli-learnability-full-2026-11-13/software-acceptance.json) and
  for the [RHEL 8 compatibility release](../../records/anli-learnability-rhel8-2026-11-15/software-acceptance.json),
  whose [release record](../../records/anli-learnability-rhel8-2026-11-15/node-release.json) names the
  run commit.
- The text-head refit is documented in [reports/learnability-refit-2026-11-18/README.md](../learnability-refit-2026-11-18/README.md)
  and accepted in [records/learnability-embeddings-refit-2026-11-18-acceptance.json](../../records/learnability-embeddings-refit-2026-11-18-acceptance.json).
- The original report, preserved at tag `course-submission-2026-11-22`, is at
  <https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/reports/learnability-2026-11-15/RESULTS_ZH.md>.
