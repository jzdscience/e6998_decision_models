# Experiment log

This log condenses the project history from 2026-10-30 to the course release on 2026-11-22. Study 1 (V1), Study 2 (V2)
and Study 3 (V3) carry their paper numbers; S1 is the Study 1 SQuAD 2.0 test split and S2 the Study 2 holdout. Headings
follow the original log's dates, with UTC times marked Z and other times Pacific. Archives are listed in
[records/BUNDLE_INDEX.json](../records/BUNDLE_INDEX.json) and kept outside Git ([ARTIFACTS.md](ARTIFACTS.md)). The
original Chinese logs are preserved at tag `course-submission-2026-11-22`:
[from 2026-11-03](https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/docs/EXPERIMENT_LOG.md) and
[from 2026-10-30](https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/docs/history/EXPERIMENT_LOG_PRE_REPO_ZH.md).

## 2026-10-30

1. Node checks reported Linux, one L40S, driver 580.126.09 and compute capability 8.9. Kev-4B's build failed on a
   missing `Python.h` and moved to a uv-managed CPython 3.12.8.
2. The serial Kev-4B pilot (`kev-pilot-20261030-202110-642dfc0e0a55.zip`) answered 128 development requests; TIME_WAIT
   sockets made the port preflight reject concurrency 8 and 4, so the probe became a bounded listen test.

## 2026-10-31

1. Kev-4B formal predictions finished at 00:57Z with all 6,250 IDs and no failures
   (`kev-experiment-20261031-005733-dc82af44824e.zip`); gates were fitted on calibration and validation data before the
   test inputs ran, and main-test accuracy was 77.50% on CLINC150 and 81.35% on SQuAD 2.0.

## 2026-11-01

1. A recount put the refitted Kev-4B gate's CLINC main-test error at 7.53%, above the 5% target, and the gates stayed
   unchanged. StartLux and Qwen share one vLLM environment, so both had to pass smoke tests before any formal run.
2. The StartLux reference failed at 08:33Z because its extra omits Accelerate
   (`startlux-blocked-pilot-20261101-083346-2d60d23ae26e.zip`); `accelerate==1.15.0` and `psutil==7.2.2` were added
   ([receipts](../records/patches/README.md)).
3. During the repair Slurm job 65470621 ended as `OUT_OF_MEMORY`. With 100 GB of host RAM the StartLux smokes passed
   128/128 at 17:07 (`startlux-pass-qwen-blocked-pilot-20261102-010718-7e7b7009d25d.zip`).
4. Qwen3.5-4B then failed with `FileNotFoundError: 'ninja'` (fixed by `scripts/run_with_vllm_tools.sh`), the controller
   hit its recorded deadline at 22:40 (renewed with `--session-hours-left 16`), and at 22:53 the JIT failed with
   `/usr/local/cuda-12.1/bin/nvcc: No such file or directory` (handled by `scripts/run_with_cuda_tools.sh`).
5. At 23:28 CCCL rejected the nvcc 13.4.92 compiler against CUDA 13.0.96 headers, so `scripts/prepare_cuda_toolkit.py`
   installs a hash-pinned CUDA 13.0.3 toolchain; at 23:56 a missing `curand.h` required `nvidia-curand` 10.4.0.35. The
   pilots are indexed as `session-expired-…`, `nvcc-missing-…`, `cuda-mismatch-…` and `curand-missing-…`.

## 2026-11-02

1. At 07:11 every smoke passed (`all-smoke-pass-pilot-20261102-151104-2b70a8090b75.zip`), and Qwen3.5-4B's 8-client
   acceptance scored CLINC 64/64 and SQuAD 63/64 against a 98% threshold.
2. Study 1 formal predictions (`formal-experiment-20261102-181054-be748917f2f2.zip`) held 15,950 records (Kev-4B 6,250,
   StartLux-4B 6,250, Qwen3.5-4B 3,450) without failures. On CLINC and SQuAD the main test gave 93.50% and 91.25% for
   StartLux-4B, 88.00% and 86.00% for Qwen3.5-4B, and 77.50% and 81.35% for Kev-4B. The StartLux-4B to Qwen3.5-4B
   cascade gained nothing on CLINC and +0.25 pp on SQuAD (paired 95% CI −0.293 to 0.825), and the test point estimate
   exceeded the 5% validation risk target for three of four model-task pairs ([report](../reports/formal-2026-11-02/)).
3. The Study 1 benchmark (`benchmark-complete-20261102-210735-72138989815c.zip`) ran 60 cells with 60,200 timed inputs,
   all successful. At concurrency 8 StartLux-4B served 59.10 and 57.88 inputs/s on CLINC and SQuAD, 1.81× and 1.88×
   Qwen3.5-4B ([report](../reports/benchmark-2026-11-02/)).
4. Study 2 was specified in `configs/v2_protocol.json` with a fresh SQuAD holdout of 4,000 questions from 57 unused
   articles. The node's release check stopped at `File differs from release: decision_study/artifacts.py`, and the
   verifier now accepts two audited historical SHAs of that file ([backup](../records/release-repairs/v2-release-r1/)).
5. The first Study 2 return (`v2-predictions-20261103-022657-846dc48d2aba.zip`) held 10,800 predictions; the policy
   freeze (02:11:33Z) preceded holdout collection, and validation picked the gain policy at the 10% budget.
6. A second snapshot (`v2-openloop-partial-20261103-072800-d1638668d6f8.zip`) held 3 of 36 open-loop cells. The next
   Qwen start left an empty log with the cause unknown, and the run resumed in Slurm job 65577162.

## 2026-11-03

1. The final Study 2 return (`v2-complete-20261103-082852-f340f4b159cb.zip`) completed 36 of 36 cells and the holdout
   evaluation. The pre-specified gain minus confidence difference was −0.225 pp (95% CI −0.908 to +0.478); gain scored
   91.600%, confidence 91.825% and direct StartLux-4B 91.775%. At 40 requests/s the selected cascade kept 4.889 timely
   answers/s against 40.433 for local-only serving; its three r0 cells ran on a different L40S, so the report adds an
   r1/r2 sensitivity analysis ([report](../reports/v2-complete-2026-11-03/)).
2. All 477 SQuAD 2.0 articles of the pinned source had been used, so Study 3 moved to ANLI (3,200 test questions, 2,854
   premise groups) with StartLux-4B in front and Qwen3.5-4B or Qwen3.5-9B behind; positive_gain minus confidence for the
   9B fallback at a 10% cap was the primary comparison ([release record](../records/releases/v3-anli-2026-11-03.json)).
3. The Study 3 return (`v3-return-20261103-232529-a8d0dc672d83.zip`) held 17,700 predictions. The primary difference was
   +0.59375 pp (95% CI −0.528 to +1.674), and both positive_gain policies froze to no deferral. Direct accuracy was
   74.1875% for StartLux-4B, 55.40625% for Qwen3.5-4B and 66.21875% for Qwen3.5-9B, and 9B confidence routing deferred
   23.21875% on test against a 10% validation target ([report](../reports/v3-complete-2026-11-03/)).
4. A source Git repository was adopted (base `fa113e5`, 112 tracked files); with the eight prepared files in a temporary
   tree the Study 2 and Study 3 verifiers passed ([record](../records/repo-adoption-2026-11-03.json)).

## 2026-11-04

1. The Decision Lab added Study 2 and 3 views replaying all tabled policies ([record](../records/lab-2026-11-04.json)).
2. `scripts/prepare_node_checkout.py` links a pinned clone to the runtime root; the node printed READY at `3dc18faa…`
   with 8 prepared files copied ([record](../records/node-git-acceptance-2026-11-04.json)).
3. The retrospective TF-IDF-400 CLINC baseline (commit `797aff1`, `light-baseline-20261105-064105-7fcd28785a06.zip`)
   scored 443/600 = 73.83% on the main test ([report](../reports/light-baseline-2026-11-04/),
   [acceptance](../records/light-baseline-acceptance-2026-11-04.json)).
4. TF-IDF-1600, MiniLM-400 and MiniLM-1600 (commit `1b70899`, `cheap-baselines-20261105-073350-7f00178c7bd1.zip`) scored
   507, 544 and 559 of 600 against StartLux-4B's 561; MiniLM-1600 alone was right on 26 questions and StartLux-4B alone
   on 28 ([report](../reports/cheap-baselines-2026-11-04/),
   [acceptance](../records/cheap-baselines-acceptance-2026-11-04.json)).

## 2026-11-05

1. The service study (four direct deployments on 600 CLINC inputs at 5, 25 and 100 requests/s, 60 cells, 469,804 planned
   requests) and the StartLux-9B size control on the 3,200 ANLI test questions were frozen
   ([record](../records/followups-preparation-2026-11-05.json)).
2. The first start at `81e390c` stopped because StartLux-4B's `pip freeze` lacked `decision-study==0.1.0`
   (`service-startup-20261105-171322-cbdfea79daee.zip`); a `runtime_compat` context now exposes the old egg-info without
   editing the expected hash ([record](../records/followups-runtime-repair-2026-11-05.json)).
3. At `8b5370d` the node printed completion lines for 20 cells and then stopped with
   `Could not verify that port 18120 is unused: timed out`
   ([record](../records/service-port-interruption-2026-11-05.json)).

## 2026-11-06

1. No process held the port, and the suite resumed in a new session with `--new-allocation`; for the 150 MB service
   archive a chunked transfer tool was prepared ([record](../records/service-chunk-transfer-2026-11-06.json)).
2. The final archives `service-complete-20261106-d212c130c707.zip` and `size-control-complete-20261106-f427f7762bac.zip`
   passed every audit. An 80 MB intermediate archive had not been archived by SHA and was overwritten through iCloud
   ([record](../records/service-local-transfer-2026-11-06.json)).

## 2026-11-07

1. The service study was accepted with 469,804 offered requests, 390,571 successes, 79,233 client rejections and no
   failures. At 100 requests/s MiniLM-1600 returned 93.43 timely correct answers/s and StartLux-4B 0.46/s, while the GPU
   services completed 64.71 and 47.48 requests/s, almost all late
   ([acceptance](../records/followups-acceptance-2026-11-06.json), [report](../reports/followups-2026-11-06/)).
2. The retrospective size control gave StartLux-9B 76.69% on ANLI, +2.50 pp over StartLux-4B (95% CI 1.34 to 3.81). The
   cause of label changes under repeated GPU serving (2 StartLux-4B and 8 Qwen3.5-4B inputs) was not isolated.

## 2026-11-08

1. An independent review of `8b5370d..c938300` raised R1–R5; Qwen3.5-4B's r0 cell at 25 requests/s, for example, had 12
   rejections and 245 late answers where the draft said every low-load cell met the SLO. The paper, an errata file and a
   `--strict` mode for `scripts/reproduce_cpu.sh` followed.
2. The 9B serving study was designed with three deployments, four rates, three repeats and correct goodput at 500 ms as
   primary endpoint, with class_conditional marked as chosen after test; revision 3 fixed four cross-check findings.
3. The first node preflight (`fe7f9d2`) passed StartLux-4B, but StartLux-9B at share 0.50 stopped with
   `max_num_seqs (256) exceeds available Mamba cache blocks (151)` (`upgrade-preflight-r3-20261109-c9392e10dfad.zip`);
   revision 4 added `--max-num-seqs 64` to all three engines.

## 2026-11-09

1. The revision 4 preflight at `7c81947` passed all three deployments, including co-resident StartLux-4B and Qwen3.5-9B
   (`upgrade-preflight-r4-20261109-8adafb29ff45.zip`).
2. The 36 formal cells ran in Slurm job 1224376 (`upgrade-formal-20261109-9baeca3eb7f8.zip`). Median correct goodput at
   500 ms for 10/20/40/80 requests/s was 7.26/14.85/29.96/38.26 for StartLux-4B, 7.47/15.33/30.75/0.29 for StartLux-9B
   and 6.95/12.76/0.37/0.15 for the cascade, which deferred 23.3–24.7% live.

## 2026-11-10

1. The 9B serving archives were accepted after 2,097 integrity checks and a metric recount (162,801 offers = 131,935
   successes + 30,866 client rejections). The 99% timely rule gives pass sets, at 500 ms StartLux-4B {10, 40},
   StartLux-9B {10, 20} and the cascade none, which do not describe a continuous capacity
   ([acceptance](../records/upgrade-service-acceptance-2026-11-10.json)).
2. The results entered a report ([upgrade-9b-serving-2026-11-09](../reports/upgrade-9b-serving-2026-11-09/)), paper
   Figure 5, the Lab and a seven-step `scripts/reproduce_cpu.sh`, whose strict stages, run in two parts, passed 470
   tests ([acceptance](../records/integration-acceptance-2026-11-10.json)).
3. Completion of the eight unmeasured LLM cells of Table 2 was authorised as a retrospective study
   ([record](../records/direct-matrix-acceptance-2026-11-10.json)).

## 2026-11-11

1. The runtime recovery tool (`d1633be`) completed seven phases on the node, but verify flagged 16 snapshot files with
   `does not resolve to a blob of its repository` because of huggingface_hub's shared Xet blob layout; the fix at
   `5db9d56` accepts that layout ([acceptance](../records/runtime-cache-layout-2026-11-11-acceptance.json)).
2. The matrix preflight (`direct-matrix-preflight-20261112-015242-88e7392ab96f.zip`) passed 434 requests in job 2667194
   with 9B engines at share 0.8 ([acceptance](../records/direct-matrix-preflight-2026-11-11-acceptance.json)).
3. The formal run collected 20,400 predictions in 8 cells (`direct-matrix-formal-20261112-045015-689c0b68f5cb.zip`).
   StartLux-9B scored 575/600, 1,843/2,000 and 3,746/4,000 on CLINC, S1 and S2; Qwen3.5-9B 558/600, 1,733/2,000 and
   3,504/4,000; Kev-4B 3,222/4,000 on S2 and 1,731/3,200 on ANLI. StartLux-9B had the highest observed accuracy in all
   four columns, and the 40 paired intervals are descriptive and uncorrected for multiplicity
   ([report](../reports/direct-matrix-2026-11-11/),
   [acceptance](../records/direct-matrix-formal-2026-11-11-acceptance.json)).
4. The twelve SQuAD and ANLI CPU cells ran retrospectively on a local CPU, 8 fits and 36,800 predictions frozen before
   gold access. MiniLM-1600 scored 56.85%, 59.05% and 35.25% on S1, S2 and ANLI
   (`cpu-matrix-formal-20261112-89bf19f06b31.zip`; [report](../reports/cpu-matrix-2026-11-11/),
   [acceptance](../records/cpu-matrix-2026-11-11-acceptance.json)).

## 2026-11-12

1. Table 2 reached 36 values with 36 descriptive intervals, uncorrected for multiplicity
   ([acceptance](../records/cpu-matrix-integration-2026-11-12-acceptance.json)).
2. The remaining weeks went to one main line, learnable ANLI routing from text information. The ANLI dev audit kept
   1,737 items in 1,540 premise groups after excluding 1,463 of 3,200 sharing premises with earlier use, and the
   preflight profile was published at `ced73ff`
   ([input audit](../records/anli-learnability-preparation-2026-11-12/input-audit.json)).

## 2026-11-13

1. Study 4 became one gated command, with 18,000 fitting, 900 selection, 1,800 train-source holdout and 1,737 eligible
   dev items ([allocation](../records/anli-learnability-full-2026-11-13/data-allocation.json)).

## 2026-11-15

1. The pipeline was published at `c3c8b65`, and a statement that the ANLI dev set had no additional external use,
   limited to its author's knowledge, was recorded
   ([statement](../records/anli-learnability-full-2026-11-13/external-usage-statement-2026-11-15.json)).
2. The first start stopped because the StartLux-4B snapshot was missing; the restored cache verified 13 files
   ([repair](../records/anli-learnability-full-2026-11-13/startlux4b-cache-repair-2026-11-15.json)).
3. The next stop required pidfd support (`os.pidfd_open`), which neither Python offered on kernel
   `4.18.0-553.8.1.el8_10.x86_64`; the RHEL8 release `41dfb75` uses a `/proc/self` handle
   ([release](../records/anli-learnability-rhel8-2026-11-15/node-release.json)).
4. Study 4 returned 67,311 formal predictions from Slurm job 3467005
   (`anli-learnability-complete-20261115-08d88006855a.zip`) and passed its audits; the 176 embedding matrices were
   omitted by design, so the text-head fits were not replayed at acceptance.
5. The pre-specified eligible-dev contrast (text minus front features, Qwen3.5-9B fallback, 18,000 labels) was +0.921 pp
   (95% CI −0.114 to +1.882), and the text router's 71.91% stayed below direct StartLux-4B's 72.71%; the train-source
   holdout gave −0.611 pp (95% CI −1.212 to +0.220). A StartLux-9B threshold deferred 25.22%, reported apart from the
   offline 10% quota ([report](../reports/learnability-2026-11-15/),
   [acceptance](../records/anli-learnability-2026-11-15-acceptance.json)).

## 2026-11-16

1. A scope discussion added one retrospective systems study, capped serving of the StartLux-4B to StartLux-9B cascade
   chosen after Study 4, released as `cb81790` ([release](../records/budget-serving-2026-11-16/node-release.json)).

## 2026-11-18

1. The budget-serving return passed with 60 cells and 269,195 offers on the 1,737 already-seen inputs
   (`budget-serving-complete-20261118-a7ea868624ab.zip`). Median timely-correct answers within 500 ms at 40 requests/s
   were 28.91/s for StartLux-4B, 29.63/s for StartLux-9B and 29.11/s for the 10% budget cascade, and 55.86, 0.27 and
   0.31/s at 80 requests/s, where all 36,559 client rejections occurred with the 64 in-flight slots full
   ([report](../reports/budget-serving-2026-11-18/),
   [acceptance](../records/budget-serving-return-2026-11-18-acceptance.json)).
2. The 176 embedding matrices returned (`learnability-embeddings-20261118-b1db99604470.zip`), and refitting all 12
   Study 4 configurations reproduced all selections and metrics ([report](../reports/learnability-refit-2026-11-18/),
   [acceptance](../records/learnability-embeddings-refit-2026-11-18-acceptance.json)).
3. Both entered the paper and the Lab, and the strict run gave 1,038 passed
   ([acceptance](../records/budget-integration-2026-11-18-acceptance.json)).

## 2026-11-22

1. The course source was published to `jzdscience/e6998_decision_models` from one new root commit, with ten historical
   commits in `audit-source-history-2026-11-22.bundle`. A fresh clone passed the seven strict CPU checks (1,050 passed,
   22 skipped), and no GPU experiment ran ([acceptance](../records/course-release-2026-11-22-acceptance.json)).

## 2026-12-07

1. Pull request #1 added the Decision Lab's Serving animation tab (`decision_study/lab/serving_animation.py`,
   `serving_animation.html` and `tests/test_lab_serving_animation.py`). It reads eight tracked report files and calls no
   model. No experiment ran.

## 2026-12-11

1. The documentation became English-only. The Chinese protocols, runbooks, reviews and reports were removed from the
   branch and remain at tag `course-submission-2026-11-22`; their content moved into `docs/EXPERIMENTS.md`,
   `docs/experiments/`, the report `README.md` files, `docs/ARTIFACTS.md` and `docs/GPU_NODE.md`.
2. A fresh clone's `pytest` had failed five node-recovery rehearsals on a machine with 10 GiB free, because the rehearsals
   read the host's free disk space; the rehearsal runner now reports a fixed value, and `tests/conftest.py` disables
   bytecode files as `scripts/reproduce_cpu.sh` does. Two test files were rewritten for Python 3.11, and every test module
   was marked `unit` or `integration`.
3. With fonttools 4.69.1 all six regenerated figure PDFs differed from the tracked files; fonttools 4.68.0 reproduced
   them byte for byte, so `analysis/requirements-figures.txt` now pins fonttools and Pillow, and `reproduce_cpu.sh`
   names any mismatching plotting package (`analysis/check_figure_pins.py`).
4. `analysis/results_tables.py`, the executed `notebooks/results_walkthrough.ipynb`, a GitHub Actions workflow and the
   tutorial documents were added. No experiment ran and no accepted number changed.
