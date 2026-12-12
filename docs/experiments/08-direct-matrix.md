# Direct-accuracy matrix completion

Paper Table 2 places five LLMs (Kev-4B, StartLux-4B, StartLux-9B, Qwen3.5-4B and Qwen3.5-9B) on four
evaluation sets: CLINC150 (15 banking intents plus out-of-scope, OOS), the SQuAD 2.0 answerability test
split of Study 1 (V1) (S1), the fresh SQuAD 2.0 holdout of Study 2 (V2) (S2) and the ANLI test of
Study 3 (V3). Twelve of the 20 cells had accepted values and eight had never been measured, which the table
marked as NM. This follow-up measured the eight missing cells with the original models, prompts and labels,
predicting each fixed test input serially, and scored them together with the 12 historical cells. Every
formal input belongs to a test split that an earlier study had already scored, so the extension is
retrospective and descriptive; it fits, tunes, calibrates, routes and selects nothing, measures no serving
capacity and adds no data. Protocol `direct-matrix-v1`, revision 1, was frozen before collection, and the
results were accepted on 2026-11-11.

## Setup

| Item | Setting |
|---|---|
| Data and splits | CLINC150 main test 600 (450 banking, 150 OOS) and S1 2,000 (35 official dev articles) from Study 1's prepared file (SHA-256 `a0b699e5…`); S2 4,000 (57 previously unused official train articles) from Study 2's file (`f29fac85…`); ANLI test R1–R3 3,200 (2,854 normalised premises) from Study 3's file (`a470ad01…`). The development inputs (Study 1 CLINC150 64, Study 1 SQuAD 64, Study 3 ANLI 90) are disjoint from every formal split |
| New cells | StartLux-9B and Qwen3.5-9B on CLINC150, S1 and S2; Kev-4B on S2 and ANLI; 20,400 predictions in three priority groups (9,200, 7,200 and 4,000) |
| Historical cells | Kev-4B, StartLux-4B and Qwen3.5-4B on CLINC150 and S1 (Study 1); StartLux-4B and Qwen3.5-4B on S2 (Study 2); StartLux-4B, Qwen3.5-4B and Qwen3.5-9B on ANLI (Study 3); StartLux-9B on ANLI (size control); 28,600 predictions, each cell read by its own study's verifier and checked against pinned whole-row and per-ID compact hashes and the accepted correct counts |
| Models | StartLux-9B (StartLux-Decision-v1.1-9B-Instant `18a17f73…`, native temperature 1.1014, `think_mode=never`); Qwen3.5-9B (`c2022362…`, temperature 0, seed 6998, thinking off, JSON schema with a label enum, at most 64 output tokens); Kev-4B (`139fdd94…`, base Qwen3.5-4B-Base `1001bb4d…`, native temperature 2.406050072164233) |
| Runtime | 9B models in fresh single-model vLLM 0.31.0 engines with GPU memory share 0.8 and `--max-num-seqs 64`; Kev-4B on Study 1's accepted PyTorch primary profile through the unchanged Study 1 launcher; 8,192-token context, output reserve Kev 0, StartLux 1, Qwen 64, no truncation; each role's effective configuration equal to the earlier accepted run of the same checkpoint apart from the GPU entry and the new engine flag |
| Collection | Concurrency 1, up to 2 attempts per input, 120 s timeout, 1 s retry delay; terminal errors counted wrong and never replaced; a cell stops above 1% terminal errors after 50 inputs; a smoke check of two serial passes over the development inputs per cell (argmax agreement at least 0.98; mean maximum-probability difference at most 0.01 and p95 at most 0.05 for probability models) without reading labels |
| Metric | Accuracy = correct / n over the fixed full denominator; a missing prediction stops the evaluation |
| Primary endpoint and decision rule | None. The 40 paired comparisons (10 model pairs × 4 sets) are descriptive, without multiplicity adjustment; about 2 of 40 would exclude zero by chance with no true differences. The new values enter Table 2 with a retrospective mark only after the bundle passes acceptance |
| Frozen before data | The protocol (status `frozen_before_collection`), the cell list and the collection order: StartLux-9B CLINC150 then S2, Qwen3.5-9B CLINC150 then S2, Kev-4B S2 then ANLI, StartLux-9B S1, Qwen3.5-9B S1. `freeze.json` binds the eight completion receipts and the 12 historical cells before `evaluation-access.json` is written and the gold is first read; predictions recorded after the freeze are rejected |
| Seeds and intervals | Paired percentile cluster bootstrap of the pooled question-weighted accuracy difference, 2,000 replicates, seed 6998, as in Studies 2 and 3. Clusters are CLINC150 inputs (600), SQuAD articles (35 and 57) and ANLI normalised premises (2,854); Study 1's CLINC intervals were stratified by class, so matrix intervals for the same pair can differ slightly |
| Hardware and runtime limits | One Slurm allocation (job 2667194) on a Slurm GPU node with one NVIDIA L40S (48 GB), at least 44,000 MiB required, one model resident at a time; no new deployment with less than 1,800 s of allocation left, no new request within 900 s of the deadline, and the watchdog ending a child process 600 s before the deadline |
| Protocol file | [configs/direct_matrix_protocol.json](../../configs/direct_matrix_protocol.json) (`direct-matrix-v1`, revision 1) |
| Code package | `decision_study/direct_matrix/` at commit `4b4e38a`; 9B launches through `decision_study.upgrade_study.launcher`; entry point `scripts/run_direct_matrix.sh`; tests in `tests/test_direct_matrix.py` |

## How it was run

1. The software was accepted on a CPU-only Mac on 2026-11-10. The full suite passed with 514 tests, 11
   skipped and 64 subtests (44 direct-matrix tests), 17 single-guard mutations failed for the intended
   reasons in isolated copies, and a CLI rehearsal on the real Study 1–3 and size-control evidence with fake
   model services ran prepare, init-runtime, preflight, a SIGKILL after formal row 53, a refused plain rerun,
   `--new-allocation`, `--resume`, all eight cells, freeze, evaluation, export and the offline audit. The
   rehearsal's labels came from fake services and are never results.
2. A clean source checkout on the GPU node, separate from the runtime directory, was pinned to release
   `4b4e38ab9c040fe7eb02ae5075e87c595399d980`. For a clone of the public repository, the runbook checks that
   `origin` is the project repository and that the working tree is clean, and then runs:

   ```bash
   RELEASE_SHA=4b4e38ab9c040fe7eb02ae5075e87c595399d980
   cd <source-checkout>
   git fetch origin main
   git checkout --detach refs/remotes/origin/main
   python3 scripts/restore_audit_history.py --bundle <audit-source-history-2026-11-22.bundle>
   git checkout --detach "$RELEASE_SHA"
   <runtime-root>/.venv-controller/bin/python scripts/prepare_node_checkout.py \
     --runtime-root <runtime-root> --expected-commit "$RELEASE_SHA"
   ```

   The checkout stayed unchanged for the whole study, because the run settings bind its commit and source
   hashes. Existing environments and weights were reused read-only (the StartLux-9B and Qwen3.5-9B snapshots
   of the size control and Study 3, and Kev-4B's environment, LoRA and offline Hugging Face cache from
   Study 1); only `<runtime-root>/results/aux-direct-matrix-v1` was written.
3. The preflight-only mode came first, so that the preflight could be reviewed before any formal
   collection:

   ```bash
   bash scripts/run_direct_matrix.sh <runtime-root> --preflight-only
   ```

   This runs `prepare` (exact inputs on the CPU and the 12 historical cells through their verifiers, no
   gold), `init-runtime` (the allocation deadline read from `squeue` minus a 5-minute margin) and
   `preflight`. Each role was deployed once for a tokenizer report over all its formal and development
   inputs, a health and identity check, one serial pass over each development set it serves, schema-only
   answers to the 3 longest formal inputs per cell by exact token count, a second health check and a
   verified stop. The run printed `PREFLIGHT BUNDLE` and `PREFLIGHT_COMPLETE`; the bundle exported at 01:52
   UTC on 2026-11-12 was accepted with all three roles PASS (434 requests).
4. The formal collection ran in the same Slurm job with the default command:

   ```bash
   bash scripts/run_direct_matrix.sh <runtime-root>
   ```

   It reuses the verified PASS receipts, collects the 8 cells in the fixed order over five deployments with
   a verified stop after each, exports a `COLLECTION BUNDLE`, writes the freeze, reads the gold for the first
   time, evaluates, and exports the `FINAL BUNDLE`, printing `DIRECT_MATRIX_COMPLETE` and
   `DIRECT_MATRIX_FINISHED`. The returned file is `exports/direct_matrix_bundle.zip`. Recovery flags
   (`--resume` for an interrupted attempt, `--new-allocation` for a different Slurm job, both together, and
   `--retry-preflight` for a transient preflight failure) were not needed, and
   `python -m decision_study.direct_matrix status|export --output-dir <output-dir>` inspects or exports an
   existing output.
5. The bundle was archived by SHA-256 under `records/bundles/` and indexed. The production audit
   `python -m decision_study.direct_matrix audit --bundle <zip> --output-dir <new-dir> --report <outside-report>.json`
   replayed the production calculations in a checkout at `4b4e38a`, an independent integrity audit made 64,518 assertions, and the independent script
   `reports/direct-matrix-2026-11-11/audit/recompute.py` (standard library and NumPy) re-parsed all 20,400
   raw responses and recomputed the 20 accuracies and 40 intervals within 1e-14. Two negative controls (a
   correct count raised by 1, an interval end moved by 0.01) failed at the intended comparison. The receipt
   is [records/direct-matrix-formal-2026-11-11-acceptance.json](../../records/direct-matrix-formal-2026-11-11-acceptance.json).

## Deviations and incidents

1. The protocol was not revised, all eight cells finished in their first accepted attempt, and the run had
   no terminal error and no recovery.
2. During local acceptance the first full test run ended with 505 passed, 11 skipped and 8 failed, because
   rehearsal outputs inside the main checkout tripped the production directory-overlap guard. The fixtures
   moved to a temporary directory and the rerun passed. Review findings on label-order checks, per-ID pins of
   historical cells, stop proofs for old Slurm jobs on another host, resume confirmation, preflight stage
   and input coverage, re-verification of raw token and preflight evidence, status reports for damaged
   receipts, and journal handling after a mid-cell SIGKILL were closed before delivery.
3. The Study 1 and Study 3 runtime directories that the study reuses had been removed from the node. An
   earlier attempt stopped at 08:13:40 UTC on 2026-11-11 because `results/solo-v1/runtime/lock.json` was
   missing, and its `last_error.json` stays in the bundle. A recovery tool restored only the dependencies the
   matrix needed ([records/runtime-recovery-2026-11-11-acceptance.json](../../records/runtime-recovery-2026-11-11-acceptance.json)).
   Its verifier first rejected the shared-blob layout of the Hugging Face cache and was corrected before the
   preflight ([records/runtime-cache-layout-2026-11-11-acceptance.json](../../records/runtime-cache-layout-2026-11-11-acceptance.json)).
4. The preflight 9B engines had 16.24 GiB of KV cache (434,607 tokens) each and the formal engines 17.54 GiB
   (469,099 tokens), so the two figures are kept apart. Kev-4B's first SQuAD development request took
   11,874 ms, and the serial preflight carries no SLO requirement.
5. `EngineDeadError` appears in the Qwen preflight log and in three formal vLLM logs during shutdown, after
   every request had been accepted; the stop checks that followed found an empty GPU. The StartLux frontend
   health endpoint reports `prefix_cache=true`, while the engine flags, logs and effective configuration are
   `false`, and the engine state is used.

## Results and evidence

StartLux-9B had the highest observed accuracy of the five LLMs on every set (95.83%, 92.15%, 93.65% and
76.69% on CLINC150, S1, S2 and ANLI), 0.900 to 2.500 points above StartLux-4B; Qwen3.5-9B scored 93.00%,
86.65% and 87.60% on CLINC150, S1 and S2, and Kev-4B 80.55% on S2 and 54.09% on ANLI. The report is
[reports/direct-matrix-2026-11-11/README.md](../../reports/direct-matrix-2026-11-11/README.md), the data are in
[matrix.csv](../../reports/direct-matrix-2026-11-11/matrix.csv) and
[comparisons.csv](../../reports/direct-matrix-2026-11-11/comparisons.csv), and the acceptance record is
[records/direct-matrix-formal-2026-11-11-acceptance.json](../../records/direct-matrix-formal-2026-11-11-acceptance.json).

[All experiments](../EXPERIMENTS.md)
