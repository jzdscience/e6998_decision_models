# Experiments

The project ran four studies and seven follow-ups between 2026-10-30 and 2026-11-18. Each has its
own page with the research question, the setup, the commands that ran it, the deviations and the
headline results. Study 1, 2 and 3 are V1, V2 and V3 in the code.

| # | Study | Question | Design | Scale | Accepted |
|---|---|---|---|---|---|
| 1 | [Study 1 (V1)](experiments/01-study1.md) | Can a frozen 4B decision model take classification calls from a generative LLM, and what does a confidence cascade to Qwen3.5-4B add? | Pre-specified (`solo-v1`) | 15,950 predictions; 60 serving cells | 2026-11-02 |
| 2 | [Study 2 (V2)](experiments/02-study2.md) | Does a deferral policy frozen on Study 1's calibration and validation data improve accuracy on a fresh 4,000-question SQuAD holdout, and what does serving it cost? | Pre-specified | 10,800 predictions; 36 serving cells | 2026-11-03 |
| 3 | [Study 3 (V3)](experiments/03-study3.md) | On ANLI, does deferring only when the predicted gain is positive beat confidence routing under a 10% budget, and does a 9B fallback help more than a 4B one? | Pre-specified | 17,700 predictions | 2026-11-03 |
| 4 | [CLINC CPU baselines](experiments/04-clinc-cpu-baselines.md) | What accuracy do TF-IDF and frozen-MiniLM classifiers reach on CLINC with 400 or 1,600 labels, and at what CPU cost? | Recipes fixed before the run; test set already scored (retrospective) | 7,400 CPU predictions | 2026-11-04 |
| 5 | [CPU/GPU service study](experiments/05-service-study.md) | Which direct deployment returns the most correct answers within 500 ms under open-loop load? | Protocol fixed before measurement; quality retrospective | 60 cells, 469,804 requests | 2026-11-07 |
| 6 | [StartLux-9B size control](experiments/06-size-control.md) | How much does StartLux-9B add over StartLux-4B on the ANLI test? | Retrospective fixed-recipe control | 3,200 predictions | 2026-11-07 |
| 7 | [9B serving follow-up](experiments/07-9b-serving.md) | Should a StartLux-4B service move to StartLux-9B or add a Qwen3.5-9B fallback? | Retrospective serving comparison | 36 cells, 162,801 offers | 2026-11-10 |
| 8 | [Direct-accuracy matrix completion](experiments/08-direct-matrix.md) | What are the eight LLM cells of paper Table 2 that had never been measured? | Retrospective | 20,400 predictions | 2026-11-11 |
| 9 | [SQuAD/ANLI CPU completion](experiments/09-cpu-matrix.md) | How do the CPU classifiers do on SQuAD and ANLI, the twelve empty CPU cells of Table 2? | Retrospective | 36,800 CPU predictions | 2026-11-11 |
| 10 | [Study 4: ANLI routing learnability](experiments/10-study4-learnability.md) | Does a router fitted on more labels, with frozen MiniLM text features, learn which ANLI inputs a 9B fallback answers better? | Pre-specified primary comparison | 67,311 predictions | 2026-11-15 (refit 2026-11-18) |
| 11 | [Budget-serving follow-up](experiments/11-budget-serving.md) | Can a causal 10% cap on StartLux-9B calls hold under load, and what does the capped cascade deliver? | Retrospective; the router was chosen after Study 4's results | 60 cells, 269,195 offers | 2026-11-18 |

## Setup shared by every study

| Item | Setting |
|---|---|
| Tasks | CLINC150 (15 banking intents plus out-of-scope), SQuAD 2.0 answerability (S1 is Study 1's test split, S2 Study 2's fresh holdout) and ANLI three-way inference |
| Models | Kev-4B v1.0, StartLux-Decision-v1.1 4B and 9B Instant, Qwen3.5-4B and 9B with thinking disabled and constrained JSON, all frozen at pinned revisions; TF-IDF and all-MiniLM-L6-v2 for the CPU classifiers ([REPRODUCIBILITY.md](REPRODUCIBILITY.md#4-pinned-models-data-and-settings)) |
| Hardware | One NVIDIA L40S (48 GB) in a Slurm allocation, with 100 GB of host RAM from 2026-11-01 after an out-of-memory kill; the SQuAD/ANLI CPU completion ran on a local CPU |
| Serving stack | vLLM 0.31.0 in BF16 with an 8,192-token limit and prefix caching disabled; Kev-4B on its official PyTorch stack; per-study GPU memory shares are listed in REPRODUCIBILITY.md |
| Data | Official releases pinned by SHA-256; splits drawn by hashing sample IDs or normalised premises with fixed seeds |
| Statistics | Paired bootstrap intervals (2,000 replicates; seed 6998 in Studies 1–3 and the follow-ups, 20261113 in Study 4) resampling articles or premise groups where inputs share them. Only the pre-specified primary comparisons are confirmatory; other intervals are descriptive and uncorrected for multiplicity |

Every study followed the same lifecycle ([ARCHITECTURE.md](ARCHITECTURE.md)). Its protocol was
frozen in `configs/` before the data it governs were read, a preflight checked the runtime and
parsers, collection ran resumably, policies and thresholds were frozen before holdout gold was
opened, and the exported result bundle was re-scored by an independent audit before an acceptance
record was written to `records/`. Results are reported only after that acceptance.

## Where the numbers are

Each study page links to its report folder in [reports/](../reports/README.md), whose `README.md`
holds the result tables. [RESULTS_MAP.md](RESULTS_MAP.md) traces every number in the paper to a
tracked file, and [REPRODUCIBILITY.md](REPRODUCIBILITY.md) lists the result bundles with their
SHA-256 values.
