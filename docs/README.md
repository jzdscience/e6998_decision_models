# Documentation

Study 1, 2 and 3 in the paper are V1, V2 and V3 in the code. Files marked **bound** are hashed by
`SOURCE_SHA256.json` or a V2/V3 release manifest, so they keep their path and bytes.

## Step-by-step tutorial

| Document | Content |
|---|---|
| [SETUP.md](SETUP.md) | Requirements, the Lab/test environment, pinned plotting versions, the CPU-baseline environment, environment variables and how to verify an installation |
| [DEMO.md](DEMO.md) | A ten-minute walkthrough of the Decision Lab with screenshots, the results notebook and command-line examples |
| [REPRODUCIBILITY.md](REPRODUCIBILITY.md) | The CPU reproduction checks, pinned models, data and settings, the independent audits and every accepted result bundle |
| [TESTING.md](TESTING.md) | How to run the unit and integration tests, what they cover and why some skip |
| [TROUBLESHOOTING.md](TROUBLESHOOTING.md) | Failures met during installation, on the GPU node and on macOS, with their fixes |

## Experiments and results

| Document | Content |
|---|---|
| [EXPERIMENTS.md](EXPERIMENTS.md) | Setup of every study: question, data, models, frozen rules, commands, deviations |
| [../reports/README.md](../reports/README.md) | Index of the accepted reports, one folder per study |
| [RESULTS_MAP.md](RESULTS_MAP.md) | The source file behind every table, figure and number in the paper |
| [PROPOSAL_TRACEABILITY.md](PROPOSAL_TRACEABILITY.md) | Each item of the 2026-10-26 proposal, where it is implemented and where its result is |
| [../notebooks/results_walkthrough.ipynb](../notebooks/results_walkthrough.ipynb) | Headline tables and figures rebuilt from tracked files, saved with outputs |

## Code and operations

| Document | Content |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | Package layout, the shared study lifecycle, error handling and performance design |
| [ARTIFACTS.md](ARTIFACTS.md) | What stays outside Git, how to obtain and verify it, and which checks need it |
| [GPU_NODE.md](GPU_NODE.md) | Preparing a GPU node from a pinned checkout, runtime recovery and allocation handling |
| [WORKSPACE_LAYOUT.md](WORKSPACE_LAYOUT.md) | What the Git repository holds and what lives in the separate materials folder |
| [../scripts/README.md](../scripts/README.md) | Every script and its purpose |
| [../AGENTS.md](../AGENTS.md) | Working rules for changing the repository |

## Frozen Study 1 protocol documents

| Document | Content |
|---|---|
| [data_protocol.md](data_protocol.md) **bound** | Study 1 data sources, splits, hashing and deduplication |
| [metrics.md](metrics.md) **bound** | Study 1 metric definitions |
| [runtime.md](runtime.md) **bound** | Study 1 runtime profiles and environments |

The protocols of the later studies are frozen as JSON in `configs/` and summarised in
[EXPERIMENTS.md](EXPERIMENTS.md).

## Status and history

| Document | Content |
|---|---|
| [CURRENT_STATE.md](CURRENT_STATE.md) | Current project status |
| [EXPERIMENT_LOG.md](EXPERIMENT_LOG.md) | Dated log of runs, failures, repairs, protocol freezes and acceptances |

The original Chinese protocols, runbooks, reviews and reports are preserved at tag
[`course-submission-2026-11-22`](https://github.com/jzdscience/e6998_decision_models/tree/course-submission-2026-11-22),
and the SHA-256 manifests inside `reports/` still list those original report files.
