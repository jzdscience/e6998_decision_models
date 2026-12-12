# Study 4: ANLI routing learnability

Study 4 asked whether a router fitted on more labels learns which ANLI inputs a 9B fallback answers
better than StartLux-4B when frozen MiniLM text features are added to the front model's own output
information. A local audit on 2026-11-12 first removed every ANLI dev input with known earlier use.
The protocol `anli-learnability-full-v1` revision 1 was then fixed on 2026-11-13, before any formal
prediction; it names one primary comparison and treats every other contrast as secondary and
descriptive. The study ran on 2026-11-15 and was accepted the same day, and a complete CPU refit of
its text routers from the returned embedding arrays was accepted on 2026-11-18.

## Setup

| Item | Setting |
|---|---|
| Data | ANLI official release, ZIP SHA-256 `e5c058f2bb4e6190b0651badca2c590e45db95248f8b28cde674615ee40820bf`. Four premise-disjoint roles, 22,437 inputs in all: fitting 18,000 inputs (4,813 normalized premise groups), selection 900 (93), eligible dev 1,737 (1,540) and train-source holdout 1,800 (199) |
| Eligible dev | The 1,737 of 3,200 official dev inputs (R1 374, R2 484, R3 879) whose premise and input matched none of 5,990 historically used inputs after NFKC, casefolding and whitespace normalization. It is the primary population, with each input weighted equally |
| Fitting sizes | Nested 1,800, 6,000 and 18,000 inputs over nine round × class strata with equal quotas: 200 and 2,000 per stratum at the smallest and largest size; at 6,000 the first six strata in fixed order get 667 and the other three 666 |
| Allocation | Seed 20261112, SHA-ranked premise groups with a guard on future stratum capacity, filled in the order train holdout, selection, fitting; no group was preferred by size and no seed was picked by model results. Official-test premises (2,854 groups) never enter the new train-source roles, and the train holdout also excludes every historically used group |
| Models | StartLux-4B (StartLux-Decision-v1.1-4B-Instant) as front model; Qwen3.5-9B (primary) and StartLux-9B (secondary) as fallbacks; MiniLM (all-MiniLM-L6-v2, revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, ONNX) as text encoder. No model or encoder was fine-tuned |
| Arms | `front`: three class probabilities, three predicted-class indicators, log1p of the input character count. `text`: the same seven features plus a 1,536-dimensional MiniLM pair representation (L2-normalized concatenation of u, v, abs(u − v), u·v; fields chunked into 254 content tokens and pooled with content-count weights, no truncation). Both arms use the same learner, data and search budget |
| Learner and search | Two logistic correctness heads, gain = fallback probability − front probability, standardization fitted on fitting data only. Mean binary cross-entropy + L2/2 × squared slopes (intercept unpenalized), deterministic NumPy L-BFGS (history 10, at most 1,000 iterations, gradient tolerance 1e-6, Armijo 1e-4); a head with a constant target uses the Jeffreys estimate (Σy + 0.5)/(n + 1). L2 ∈ {1, 0.1, 0.01}, one value per head pair, chosen by the correct count on the selection set at an exact 10% quota with ties to the larger L2. 12 configurations, 36 candidate pairs, 72 stored heads |
| Metrics | Accuracy at an exact offline quota of floor(0.1·N) deferrals ranked over the whole batch, ties by ascending sample ID; rescues and harms; for the secondary deployment threshold (selected on the selection set with at most 10% deferral there, net correct maximized, ties to fewer deferrals, zero allowed), accuracy and the realized deferral rate |
| Primary endpoint and decision rule | Eligible dev, 18,000 fitting labels, Qwen3.5-9B fallback: accuracy(text) − accuracy(front). The protocol sets no pass threshold. The estimate is reported with its interval, 1 pp serves as a descriptive practical reference with no equivalence claim, and low power would leave the primary population unchanged |
| Secondary results | Other fitting sizes, the StartLux-9B fallback, the train-source holdout, deployment thresholds and official round weights (R1 0.3125, R2 0.3125, R3 0.375); descriptive, with no multiplicity correction |
| Baselines | Direct StartLux-4B, Qwen3.5-9B and StartLux-9B; lowest front confidence at 10%; fixed-seed random selection at 10%; hindsight oracle at 10% |
| Frozen before evaluation labels | Data files and nested IDs (SHA-256 pinned in the protocol), all predictions, MiniLM features, fitted heads and the routing scores of both evaluation populations. Dev labels were dropped during preparation; train labels served allocation, fitting and selection only. Evaluation reruns may not refit |
| Interval | Paired percentile bootstrap over normalized premise groups, 2,000 replicates, seed 20261113, quota re-ranked in each draw, 95% level, conditional on the fitted models |
| Collection settings | A Slurm GPU node with one NVIDIA L40S (48 GB) and 100 GB of host RAM; vLLM 0.31.0; one model resident at a time; GPU memory share 0.80, `max_num_seqs` 64, `max_model_len` 8,192, client concurrency 1; one attempt per request with a 120-second acceptance limit; immutable chunks of 128 requests (176 per model); 120 seconds reserved for cleanup in each allocation |
| Protocol files | [configs/anli_learnability_full_protocol.json](../../configs/anli_learnability_full_protocol.json) (fixed); [configs/anli_learnability_protocol.json](../../configs/anli_learnability_protocol.json) (2026-11-12 draft) |
| Code | `decision_study/learnability/` (data, collection, modeling, study), `decision_study/learnability_profile/` (90-input profile, process ownership, pidfd), `scripts/run_learnability.sh`; release commit `41dfb7547698691634fa0e5a4b8f87824436fc8f` |

The exposure screen changed the evaluation population. Historical use was excluded by hashing each
premise and input after NFKC normalisation, case folding and whitespace normalisation, which removed
1,463 of the 3,200 official dev inputs and kept 1,737 (54.28%) in 1,540 premise groups:

| Official dev round | Inputs | Retained | Share retained |
|---|---:|---:|---:|
| R1 | 1,000 | 374 | 37.4% |
| R2 | 1,000 | 484 | 48.4% |
| R3 | 1,200 | 879 | 73.25% |
| All | 3,200 | 1,737 | 54.28% |

R3's share of the pool rose from 37.5% to about 50.6%. The primary estimand is therefore the audited
subset with every question weighted equally, and a weighting by the official round shares
(31.25% / 31.25% / 37.5%) is a pre-specified sensitivity analysis that cannot restore the excluded
inputs.

## How it was run

1. On 2026-11-12 the exposure audit ran on the local machine with
   `python3 scripts/audit_anli_exposure.py --evidence-root <evidence-root> --output-dir <new-directory>`.
   It pins the ANLI source SHA-256, six historical input files and eight accepted bundles, scans local
   text files, ZIP members and reachable Git history, and records use by UID conservatively; earlier
   gold or sealed files are searched for input IDs only. The census covered 29,530 text files, 16,436
   ZIP members and 517 Git text blobs, and an independent ID-free check of normalized premise text over
   46,478 artifacts from the earlier inventory found no further match. The outputs list candidate dev
   inputs and training candidates by ID and input hash, without text, gold or model scores.
2. The phase-one release (commit `ced73ff`) also shipped a standalone profile of the 90 Study 3 (V3)
   train-source development inputs, `bash scripts/run_learnability_profile.sh <runtime-root>`, with
   `--retry-failed` after an investigated failure and `--new-allocation --retry-failed` on a different
   Slurm allocation, plus an offline audit,
   `python3 -B -m decision_study.learnability_profile audit --output-dir <extracted-profile>`. The
   2026-11-13 protocol folded the same profile into the automatic run, and the bundle index lists no
   standalone profile bundle.
3. On the GPU node a clean checkout was pinned to the release and started with one command:

   ```bash
   (
   set -euo pipefail
   cd <node-work-directory>
   git clone --branch main https://github.com/jzdscience/e6998_decision_models.git decision-study-learnability-rhel8
   cd decision-study-learnability-rhel8
   python3 scripts/restore_audit_history.py --bundle <path>/audit-source-history-2026-11-22.bundle
   git checkout --detach 41dfb7547698691634fa0e5a4b8f87824436fc8f
   bash scripts/run_learnability.sh <runtime-root>
   )
   ```

   The command prepares the data, runs the native Linux process-ownership self-test (a CPU-only check
   that orphaned descendants are reclaimed and an unrelated decoy process survives), the three-model
   preflight on the 90 development inputs, the 67,311 formal predictions, the frozen MiniLM features,
   fitting and selection, the freeze of all parameters and evaluation scores, the gold access receipt,
   evaluation, the report and the compact bundle. Each successful gate continues automatically. The GPU
   controller is `<runtime-root>/.venv-controller/bin/python`, the CPU stages reuse the pinned
   cheap-baseline environment, MiniLM files are checked one by one against their SHA-256, and the ANLI
   ZIP comes from a SHA-checked cache or the fixed official URL. Output goes to
   `<runtime-root>/results/aux-anli-learnability-v1-r2`.
4. The run ends with one of three markers. `STUDY_COMPLETE` means the whole study finished, with
   `REPORT.md`, `evaluation/results.json` and the last printed `learnability_bundle-*.zip` in the output
   root. `STUDY_CHECKPOINT` means the allocation had too little time left; the same command in a new
   allocation verifies the remaining Slurm time and that the old job has ended, and complete 128-request
   chunks are reused while partial ones stay as diagnostics. `BLOCKED` keeps the diagnostics, and after
   investigation `bash scripts/run_learnability.sh <runtime-root> --retry-failed` retries without
   relaxing any hash, input, gold-order or stop check. No process is signalled on the strength of a
   recorded PID; current ancestry and kernel pidfds decide which processes may be stopped.
5. The run completed in one Slurm job on 2026-11-16 between 01:37 and 04:38 UTC, about 3 h 1 min, with
   every formal request accepted on its first attempt. Formal collection took about 1,293 s for
   StartLux-4B, 6,326 s for Qwen3.5-9B and 1,250 s for StartLux-9B (median request latency 45.8 ms,
   243.4 ms and 46.9 ms), MiniLM features 1,292 s, fitting and score freeze 28 s and evaluation 19 s.
   Fitting ended at 04:37:26 UTC and evaluation gold was first read at 04:37:42 UTC.
6. The returned `learnability_bundle-1794803895338567821.zip` was archived as
   `records/bundles/anli-learnability-complete-20261115-08d88006855a.zip` (SHA-256
   `08d88006855aef956bac8722293e24f333afd6cb4249f400dd9393cdf9649874`, 76,459,118 bytes). To stay
   within the upload limit this compact bundle leaves out model weights, environments, the source ZIP
   and the bytes of the 176 feature matrices, and keeps feature hashes, all inputs, training and
   evaluation labels, raw answers, fitted parameters and frozen scores.
7. Acceptance combined the official audit,
   `python3 -B -m decision_study.learnability audit --output-dir <extracted-bundle>`, run from a checkout
   of the release (`PASS_PACKAGED_EVIDENCE`), with independent statistics, fitting and lifecycle audits
   that import no project evaluation or fitting code. The CPU replay from this repository is
   `EVIDENCE_ROOT=<evidence-root> bash scripts/reproduce_cpu.sh --strict --only audits-learnability`;
   inputs, receipts and pass conditions are in the
   [audit description](../../reports/learnability-2026-11-15/audit/README.md).
8. The budget-serving run on 2026-11-17 archived the 176 arrays with
   `scripts/archive_learnability_embeddings.py`, and the supplement was archived as
   `records/bundles/learnability-embeddings-20261118-b1db99604470.zip`. The full text-head refit then
   ran on a local CPU:

   ```bash
   .venv-cheap-baselines/bin/python -I -B scripts/reproduce_learnability_refit.py \
     --evidence-root <evidence-root> \
     --supplement-dir <evidence-root>/records/bundles/learnability-embeddings-20261118-b1db99604470.zip \
     --preregistration reports/learnability-refit-2026-11-18/tolerance-preregistration.json \
     --output <new-output-directory>
   ```

   It replays the pinned `fit_suite`, `score_suite` and `evaluate_suite` on the arrays, checks every
   result with an independent NumPy implementation and a damped Newton solver, and compares continuous
   values against tolerances written before the comparison; exit code 0 means every gate passed.
   Prerequisites and outputs are in the [refit report](../../reports/learnability-refit-2026-11-18/README.md).
9. The learning-curve figure comes from
   `python reports/learnability-2026-11-15/plot_results.py --results reports/learnability-2026-11-15/results.json --output reports/learnability-2026-11-15`.

## Deviations and incidents

1. The 2026-11-12 draft proposed nested sizes of 1,800, 8,000 and 24,000. After excluding official-test
   premises and the new dev candidates, the smallest stratum (R1 contradiction) had 2,447 rows, fewer
   than the 2,666 per stratum that 24,000 equal-stratum rows require, so the protocol moved to 1,800,
   6,000 and 18,000 before allocation.
2. A design review in phase one proposed eight acceptance conditions. The protocol adopted its point
   that the screen changes the evaluated population and fixed the retained subset as the estimand,
   with official round weights as a sensitivity analysis. It did not adopt excluding all historical use
   from fitting as well, voiding a pool when a program had parsed its labels, switching the primary
   endpoint by expected standard error, a mandatory encoder change for unknown upstream exposure,
   matching old test percentages in the preflight, or an unvalidated Jaccard 0.8 near-duplicate
   threshold. The isolation guarantee covers exact normalized premise and input matches only.
3. On 2026-11-13 the full protocol replaced the planned manual hand-off of the profile bundle with one
   automatic command. Software acceptance of that release (commit `c3c8b65`) recorded 124 passed tests,
   2 Linux-native skips and 40 caught source mutants.
4. On 2026-11-15 the first node start of `c3c8b65` stopped because the node's model cache lacked the
   pinned StartLux-4B snapshot; an earlier recovery for the direct-accuracy matrix had deliberately left
   those weights out. A targeted restoration with the frozen downloader verified 13 files and left the
   lock and installation records unchanged. The failure came before allocation setup, the native
   self-test and any GPU start.
5. The same release then blocked at the development preflight. Neither the controller Python 3.11.5
   nor the vLLM Python 3.12.8 exposed the pidfd API, and the node's RHEL 8 kernel (4.18) returned
   ENOSYS for `pidfd_open`, while `pidfd_send_signal` with signal 0 on a `/proc/self` directory
   descriptor succeeded. No GPU work had started.
6. The compatibility release `41dfb75` calls the kernel interface directly on Linux x86_64 when Python
   lacks the wrapper, opens a `/proc/PID` descriptor only after `pidfd_open` returns ENOSYS and verifies
   it with signal 0, and never falls back to signalling a numeric PID. The scientific protocol, model
   revisions, data allocation and the fitting, selection and evaluation rules did not change. The run
   wrote to the new root `results/aux-anli-learnability-v1-r2` and kept the failed
   `results/aux-anli-learnability-v1` output. Its validation gave 160 passed and 6 skipped tests on
   macOS, 164 passed and 2 skipped in a Linux aarch64 container, 2 of 2 with the `/proc` path forced,
   and 17 detected mutants.
7. Two review requests for the complete-pipeline revision ended with HTTP 504 and one for the
   compatibility fix timed out. No approval was claimed from them, and acceptance rested on independent
   code review and tests.
8. After the node report was written on 2026-11-15, the first author answered the open question about
   other use of the dev set with a qualified statement that he knew of none. The node report keeps its
   original line "External usage is unconfirmed", and
   [the statement record](../../records/anli-learnability-full-2026-11-13/external-usage-statement-2026-11-15.json)
   documents the answer and its limits.
9. Before the accepted refit run, four diagnostic runs found problems in the refit script (a radius
   looked up under a wrong key, cut-point ties of 1 to 2 ulp in threshold masks, a Newton stall at the
   floating-point floor, and missing strictness checks raised in review). The fixes changed no
   pre-registered tolerance, and all runs are kept outside Git.

## Results and evidence

The primary contrast at 18,000 labels with the Qwen3.5-9B fallback was +0.921 pp (95% CI −0.114 to
+1.882 pp); the text router reached 71.91% against 72.71% for direct StartLux-4B, the hindsight oracle
80.54%, and the train-source holdout gave −0.611 pp (95% CI −1.212 to +0.220 pp). The StartLux-9B
front threshold deferred 438 of 1,737 eligible-dev inputs (25.22%) after 87 of 900 on the selection
set. The refit reproduced every selection, deferral set, metric and interval with coefficient
differences of at most 1.1e-12. Details are in
[reports/learnability-2026-11-15/README.md](../../reports/learnability-2026-11-15/README.md),
[results.json](../../reports/learnability-2026-11-15/results.json) and
[reports/learnability-refit-2026-11-18/README.md](../../reports/learnability-refit-2026-11-18/README.md);
the acceptance records are
[records/anli-learnability-2026-11-15-acceptance.json](../../records/anli-learnability-2026-11-15-acceptance.json)
and [records/learnability-embeddings-refit-2026-11-18-acceptance.json](../../records/learnability-embeddings-refit-2026-11-18-acceptance.json).
The original protocol, preserved at tag `course-submission-2026-11-22`, is at
<https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/docs/ANLI_LEARNABILITY_FULL_ZH.md>.

[All experiments](../EXPERIMENTS.md)
