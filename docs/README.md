# Technical documentation

Start with [workspace layout](WORKSPACE_LAYOUT.md), [reproduction instructions](REPRODUCIBILITY.md),
[table/figure sources](RESULTS_MAP.md) and [current state](CURRENT_STATE.md).
The repository keeps technical protocols, runbooks and accepted evidence. Course materials, the
manuscript, presentation and planning notes are in the local sibling `materials/` directory.
The CPU driver has seven default checks; `--paper-dir` adds optional manuscript compilation.
Figure code and dependencies live in `analysis/`. Frozen release-bound documents retain their paths.


Most documents are in Chinese (`_ZH` suffix). Files marked **bound** are hashed by
`SOURCE_SHA256.json` or a V2/V3 release manifest and are checked by the release verifiers, so they
keep their path and bytes. Study 1, 2 and 3 in the report correspond to V1, V2 and V3 here.

## Start here


| Document | Content |
|---|---|
| [START_HERE_ZH.md](START_HERE_ZH.md) | Reading order, demo commands and the presentation entry (Chinese) |
| [CURRENT_STATE.md](CURRENT_STATE.md) | Current status, newest section first |
| [EXPERIMENT_LOG.md](EXPERIMENT_LOG.md) | Chronological log of every run, failure, repair and acceptance |
| [REPRODUCIBILITY.md](REPRODUCIBILITY.md) | Step-by-step reproduction guide that the paper's Code and data availability paragraph points to: CPU checks, pinned models and seeds, separate audits and every accepted result bundle; opens with the current release status (English) |
| [ARTIFACTS_ZH.md](ARTIFACTS_ZH.md) | What lives outside Git (bundles, prepared data, weights) and how to restore it |
| [TROUBLESHOOTING.md](TROUBLESHOOTING.md) | Failures met during the project and their fixes (English) |
| [ANLI_LEARNABILITY_PROTOCOL_ZH.md](ANLI_LEARNABILITY_PROTOCOL_ZH.md) | Historical exposure audit and draft; superseded by the complete frozen recipe below |

## Complete ANLI extension

| Document | Scope |
|---|---|
| [ANLI_LEARNABILITY_FULL_ZH.md](ANLI_LEARNABILITY_FULL_ZH.md) | Fixed complete recipe; node run and returned evidence accepted on 15 Nov (see CURRENT_STATE) |
| [RUN_ANLI_LEARNABILITY_FULL_ZH.md](RUN_ANLI_LEARNABILITY_FULL_ZH.md) | One command advances automatically; same command resumes a verified new allocation |

## StartLux 4B→9B budget-serving study

| Document | Scope |
|---|---|
| [BUDGET_SERVING_PROTOCOL_ZH.md](BUDGET_SERVING_PROTOCOL_ZH.md) | Fixed design: five deployments, causal 9B-call cap, 60 cells, gold read after the trace freeze |
| [RUN_BUDGET_SERVING_ZH.md](RUN_BUDGET_SERVING_ZH.md) | One command for preflights, 60 cells, freeze, evaluation and export; same command resumes a verified new allocation |
| [Results report](../reports/budget-serving-2026-11-18/RESULTS_ZH.md) | Accepted 18 Nov: 60 cells, 269,195 offers, independent audit PASS; integrated into the paper (Table 10, Figure 7) and the Lab's Budget serving page |

## Protocols, frozen before each run

| Document | Study |
|---|---|
| [data_protocol.md](data_protocol.md) **bound** | V1 data splits, hashing and deduplication |
| [metrics.md](metrics.md) **bound** | V1 metric definitions |
| [runtime.md](runtime.md) **bound** | V1 runtime profiles and environments |
| [V2_PROTOCOL_ZH.md](V2_PROTOCOL_ZH.md) **bound** | V2: routers on a fresh SQuAD holdout, open-loop serving |
| [V3_PROTOCOL_ZH.md](V3_PROTOCOL_ZH.md) **bound** | V3: ANLI with Qwen3.5 4B and 9B fallbacks |
| [LIGHT_BASELINE_PROTOCOL_ZH.md](LIGHT_BASELINE_PROTOCOL_ZH.md) | TF-IDF with 400 CLINC labels |
| [CHEAP_BASELINES_PROTOCOL_ZH.md](CHEAP_BASELINES_PROTOCOL_ZH.md) | TF-IDF-1600, MiniLM-400 and MiniLM-1600 |
| [SERVICE_STUDY_PROTOCOL_ZH.md](SERVICE_STUDY_PROTOCOL_ZH.md) | CPU/GPU service study, 500 ms SLO |
| [SIZE_CONTROL_PROTOCOL_ZH.md](SIZE_CONTROL_PROTOCOL_ZH.md) | StartLux-9B size control on ANLI |
| [UPGRADE_STUDY_PROTOCOL_ZH.md](UPGRADE_STUDY_PROTOCOL_ZH.md) | Serving cost of StartLux-9B versus a 4B to Qwen3.5-9B cascade on ANLI; revision 4, preflight and 36 formal cells accepted on 2026-11-10 ([report](../reports/upgrade-9b-serving-2026-11-09/RESULTS_ZH.md)) |
| [CPU_MATRIX_PROTOCOL_ZH.md](CPU_MATRIX_PROTOCOL_ZH.md) | Fixed SQuAD/ANLI CPU baseline completion; accepted 11 Nov |
| [DIRECT_MATRIX_PROTOCOL_ZH.md](DIRECT_MATRIX_PROTOCOL_ZH.md) | Retrospective completion of the five-LLM direct-accuracy matrix: 8 new cells, 20,400 test predictions, 12 accepted cells reused (`configs/direct_matrix_protocol.json`, revision 1). All eight new GPU cells accepted on 11 Nov; see the direct-matrix results report |

## Runbooks

| Document | Use |
|---|---|
| [QUICKSTART_ZH.md](QUICKSTART_ZH.md) **bound** | V1 setup and execution |
| [RECOVER_KEV_ZH.md](RECOVER_KEV_ZH.md) **bound** | V1 Kev recovery |
| [CONTINUE_V2_ZH.md](CONTINUE_V2_ZH.md) **bound** | Running V2 on the node |
| [RUN_V3_ZH.md](RUN_V3_ZH.md) **bound** | Running V3 on the node |
| [RUN_LIGHT_BASELINE_ZH.md](RUN_LIGHT_BASELINE_ZH.md) | Running the TF-IDF-400 baseline |
| [RUN_CHEAP_BASELINES_ZH.md](RUN_CHEAP_BASELINES_ZH.md) | Running the TF-IDF-1600 and MiniLM baselines |
| [RUN_FOLLOWUPS_ZH.md](RUN_FOLLOWUPS_ZH.md) | Running the service study and the size control together |
| [RUN_SIZE_CONTROL_ZH.md](RUN_SIZE_CONTROL_ZH.md) | Running the size control alone |
| [RUN_UPGRADE_STUDY_ZH.md](RUN_UPGRADE_STUDY_ZH.md) | Running the StartLux-9B serving-cost study: development preflight, then 36 formal cells |
| [RUN_DIRECT_MATRIX_ZH.md](RUN_DIRECT_MATRIX_ZH.md) | Running the direct-accuracy matrix completion on the node (one command with automatic preflight; `--preflight-only`, `--resume`, `--new-allocation`) and the offline audit of the returned bundle |
| [RUN_ANLI_LEARNABILITY_ZH.md](RUN_ANLI_LEARNABILITY_ZH.md) | Local input audit and a separate node profile on the 90 already-exposed V3 development inputs; no new holdout scoring |
| [RUN_CPU_MATRIX_ZH.md](RUN_CPU_MATRIX_ZH.md) | CPU completion entry point and evidence boundaries |
| [RUN_ANLI_LEARNABILITY_RHEL8_ZH.md](RUN_ANLI_LEARNABILITY_RHEL8_ZH.md) | Accepted RHEL8 release of Study 4; the completed run needs no continuation |
| [NODE_GIT_ZH.md](NODE_GIT_ZH.md) | Preparing the node from a pinned Git checkout |
| [REPO_MANAGEMENT_ZH.md](REPO_MANAGEMENT_ZH.md) | How this repository, the node and the evidence root relate |
| [LAB.md](LAB.md) **bound** | The V1 Decision Lab |
| [REPRODUCE_LEARNABILITY_ZH.md](REPRODUCE_LEARNABILITY_ZH.md) | Fixed-source Study 4 audit and the 18 Nov full text-head refit, evidence requirements and limits |
| [LAB_CURRENT_ZH.md](LAB_CURRENT_ZH.md) | The current Decision Lab (V1–V3, follow-ups, learnability, budget serving and direct accuracy) and demo order |

## Reviews

| Document | Content |
|---|---|
| [DIRECT_MATRIX_ACCEPTANCE_2026-11-10_ZH.md](DIRECT_MATRIX_ACCEPTANCE_2026-11-10_ZH.md) | Historical software acceptance before GPU execution; all eight cells were subsequently accepted on 11 Nov |
| [REVIEW_2026-11-08_ZH.md](REVIEW_2026-11-08_ZH.md) | Codex review of the analysis, paper draft and repository reorganization (R1–R5) |
| [UPGRADE_STUDY_REVIEW_2026-11-08_ZH.md](UPGRADE_STUDY_REVIEW_2026-11-08_ZH.md) | Codex review of the serving-cost study design (U1–U5) and its acceptance checklist |
| [UPGRADE_IMPLEMENTATION_REVIEW_2026-11-08_ZH.md](UPGRADE_IMPLEMENTATION_REVIEW_2026-11-08_ZH.md) | Codex cross-check of the serving-cost implementation (I1–I4) |
| [UPGRADE_FIX_ACCEPTANCE_2026-11-08_ZH.md](UPGRADE_FIX_ACCEPTANCE_2026-11-08_ZH.md) | Codex acceptance of the I1–I4 fixes; cleared for the node preflight |
| [UPGRADE_REVISION4_REVIEW_2026-11-08_ZH.md](UPGRADE_REVISION4_REVIEW_2026-11-08_ZH.md) | First node preflight audit and Codex review of revision 4 (engine sequence limit); cleared for a new preflight |
| [UPGRADE_RESULTS_REVIEW_2026-11-10_ZH.md](UPGRADE_RESULTS_REVIEW_2026-11-10_ZH.md) | Independent acceptance of the revision 4 preflight and the 36 formal 9B serving cells, with the interpretation corrections |

## History (`history/`)

Superseded runbooks and planning notes, moved here on 2026-11-07. Their content is unchanged
apart from relative links.

| Document | Content |
|---|---|
| [RECOVER_STARTLUX_ZH.md](history/RECOVER_STARTLUX_ZH.md), [RECOVER_QWEN_TOOLS_ZH.md](history/RECOVER_QWEN_TOOLS_ZH.md), [RECOVER_QWEN_CUDA_ZH.md](history/RECOVER_QWEN_CUDA_ZH.md), [RECOVER_QWEN_CUDA_V2_ZH.md](history/RECOVER_QWEN_CUDA_V2_ZH.md), [RECOVER_QWEN_CUDA_V3_ZH.md](history/RECOVER_QWEN_CUDA_V3_ZH.md) | Node repairs of 1–2 Nov; receipts in `records/patches/` |
| [LEGACY_V1_README.md](history/LEGACY_V1_README.md) | The original V1 README |
| [EXPERIMENT_LOG_PRE_REPO_ZH.md](history/EXPERIMENT_LOG_PRE_REPO_ZH.md) | Full log from 30 Oct to 4 Nov, before this repository took over |
| [CURRENT_STATE_PRE_REPO_ZH.md](history/CURRENT_STATE_PRE_REPO_ZH.md) | Last status page of the pre-repository project tree (4 Nov) |

The two `PRE_REPO` files were copied on 2026-11-07 byte for byte from the evidence root's `docs/`
(SHA-256 `39adf7bc…` and `38cac56a…`). Their relative links are written for that tree, as in the
historical reports, so links to `records/`, `results/` and `.validation/` resolve there.
