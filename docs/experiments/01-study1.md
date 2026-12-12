# Study 1 (V1): three 4B models on CLINC150 and SQuAD 2.0 answerability

Study 1 asked whether a frozen 4B decision model, which scores a fixed set of labels in one
forward pass and returns a probability for each, can take classification calls that would otherwise
go to a generative LLM, and what a confidence cascade to a generative 4B model adds. The V1 runbook
framed three questions for the first results: how many requests the decision model can accept,
whether Qwen3.5-4B actually rescues its errors, and whether the deferral overhead offsets the gain;
it did not presume that the decision model or the cascade would win. Under the frozen `solo-v1`
protocol, the data splits, metric definitions, gate rule and runtime were fixed in the V1 code
package ([data_protocol.md](../data_protocol.md), [metrics.md](../metrics.md), [runtime.md](../runtime.md))
before any formal prediction, and temperatures and gates were frozen on calibration and validation
predictions before any test prediction was requested. The prediction bundle and the closed-loop
serving bundle were both accepted on 2026-11-02. The reweighted prevalence curve is descriptive by
protocol, and four recorded replays were chosen afterwards by known outcome to illustrate behaviour.

## Setup

| Item | Setting |
|---|---|
| Data | CLINC150, 15 banking intents plus out-of-scope (OOS): calibration 400, validation 400, main test 600 (30 per intent = 450 banking + 150 OOS), 850 extra stress OOS (stress workload = 450 banking + 850 OOS = 1,300), development 64. SQuAD 2.0 answerability (Study 1 test split, S1): calibration 1,000 and validation 1,000 (500 per class) from article-disjoint pools of training titles, test 1,000 per class from official dev-v2.0 (2,000 questions, 35 articles), development 64. 6,250 formal and 128 development inputs; sources pinned by SHA-256 in `decision_study/data.py`; splits by SHA-256 ranking with seed `6998-solo-v1` |
| Models | Kev-4B and StartLux-4B (StartLux-Decision-v1.1-4B-Instant) as front models with full label distributions; Qwen3.5-4B as fallback, returning one label through a JSON schema (temperature 0, seed 6998, 64 output tokens, thinking disabled). Revisions pinned in [runtime_defaults.json](../../configs/runtime_defaults.json) |
| Conditions | Direct prediction by each model; `released` probabilities and `refitted` probabilities (one extra scalar temperature fitted on calibration NLL); cascades Kev-4B → Qwen3.5-4B and StartLux-4B → Qwen3.5-4B, combined offline from saved predictions in the prediction study and called live in the benchmark; random routing and a hindsight oracle at the same deferral count |
| Metrics | Accuracy, macro-F1, coverage, selective risk (errors among accepted inputs), cascade accuracy, NLL, Brier (summed over classes) and ECE (15 equal-width top-label bins); for serving, P50 and P95 request latency, throughput, allocated GPU-seconds per 1,000 inputs and sampled GPU memory |
| Primary endpoint and decision rule | Test local coverage at the frozen gate. The gate is the largest validation-accepted set, taken over whole tied-score groups, with empirical error ≤ 5% and at least 50 accepted inputs; it is frozen and applied at test even if test risk exceeds 5% |
| Frozen before data was seen | Splits, prompts, model revisions and runtime before smoke (formal runs require the passed smoke's configuration hash); temperatures and gates fitted on calibration and validation predictions before test and stress inputs were sent (`run_model` in [runner.py](../../decision_study/runner.py)) and hash-checked before evaluation, replay and benchmark; benchmark inputs selected without reading predictions |
| Seeds and sampling | Data seed `6998-solo-v1`; bootstrap seed 6998 (6999 for the CLINC stress-change bootstrap); random routing 100 draws with seed 6998 plus the exact expectation |
| Intervals | 95% paired percentile bootstrap with 2,000 replicates; CLINC resampled within gold class, SQuAD by 35 article clusters; conditional on the frozen models, temperatures and gates; no multiplicity correction. The serving results have 3 rounds per configuration, reported as mean with min–max and without intervals |
| Hardware and runtime | A Slurm GPU node with one NVIDIA L40S (48 GB), host RAM raised to 100 GB on 2026-11-01; BF16; StartLux-4B and Qwen3.5-4B in vLLM 0.31.0 with a 0.40 GPU memory share, Kev-4B on its official PyTorch server; 8,192-token limit without truncation; predictions one model at a time, concurrency 1, 120 s timeout, at most 2 attempts; benchmark at client concurrency 1 and 8, rounds of at least 30 s |
| Protocol files | [data_protocol.md](../data_protocol.md), [metrics.md](../metrics.md), [runtime.md](../runtime.md), [runtime_defaults.json](../../configs/runtime_defaults.json) |
| Code | [decision_study/](../../decision_study/) (`cli.py`, `data.py`, `adapters.py`, `runner.py`, `analysis.py`, `benchmark.py`, `demo.py`); launchers [run_with_cuda_tools.sh](../../scripts/run_with_cuda_tools.sh) and [run_with_vllm_tools.sh](../../scripts/run_with_vllm_tools.sh) |

## How it was run

Commands ran on the GPU node from `<runtime-root>`, the unpacked V1 code with its controller
environment `.venv-controller` and the output directory `results/solo-v1` on persistent storage.

1. Check the machine and network, and export a first pilot bundle (marked partial):

   ```bash
   python -m decision_study doctor --check-network --output-dir ./results/solo-v1
   python -m decision_study export --kind pilot --output-dir ./results/solo-v1
   ```

2. Install, prepare the data and run smoke, then export the updated pilot bundle:

   ```bash
   python -m pip install -e . uv
   python -m decision_study prepare --output-dir ./results/solo-v1
   python -m decision_study run --job smoke --cost-mode provided --hourly-usd 0 \
     --session-hours-left 22 --gpu-memory-utilization 0.40 \
     --project-dir . --output-dir ./results/solo-v1
   python -m decision_study export --kind pilot --output-dir ./results/solo-v1
   ```

   `prepare` verifies the four source SHA-256 values and writes the inputs. Smoke installs the
   isolated model environments, checks every input's token length with each model's own tokenizer,
   compares the serving path with the official reference on the 64 development inputs per task
   (label agreement ≥ 0.98, mean maximum probability difference ≤ 0.01, P95 ≤ 0.05) and compares
   serial with client concurrency 8, then 4. `--cost-mode provided` records allocated GPU time
   without a dollar figure. `--session-hours-left` sets an absolute deadline, which is renewed only
   after a real new allocation:
   `python -m decision_study session --renew-session --session-hours-left <H> --output-dir ./results/solo-v1`.

3. Run the formal predictions one model at a time, Kev-4B first and then StartLux-4B and Qwen3.5-4B
   through the launcher that adds the isolated CUDA 13.0 toolchain and the recorded vLLM build tools:

   ```bash
   source .venv-controller/bin/activate
   python -m decision_study run --job kev_full --cost-mode provided --output-dir ./results/solo-v1
   bash scripts/run_with_cuda_tools.sh smoke
   bash scripts/run_with_cuda_tools.sh startlux_full
   bash scripts/run_with_cuda_tools.sh qwen_test
   ```

   `kev_full` and `startlux_full` predict the 2,800 calibration and validation inputs, fit and freeze
   the temperature and gates, then predict the 3,450 test and stress inputs; `qwen_test` predicts
   only the 3,450 test and stress inputs. The launcher's `smoke` job covers Qwen3.5-4B; StartLux-4B's
   smoke passed during the recovery in incident 3 below. Results persist every 25 predictions, and
   rerunning the same command resumes.

4. Evaluate on a CPU from the saved predictions and export the experiment bundle:

   ```bash
   .venv-controller/bin/python -m decision_study evaluate --output-dir results/solo-v1
   .venv-controller/bin/python -m decision_study export --kind experiment --output-dir results/solo-v1
   ```

   Evaluation runs 2,000 bootstrap replicates and 100 random-routing draws and writes
   `analysis/metrics.json`, `summary.csv`, `probability_metrics.csv`, `curves.json`,
   `error_cases.jsonl` and the figures. The bundle was archived as
   `formal-experiment-20261102-181054-be748917f2f2.zip`.

5. Run the closed-loop serving benchmark and export it:

   ```bash
   bash scripts/run_with_cuda_tools.sh benchmark
   ```

   It requires passed smokes and calibrations that match the runtime and GPU, selects the common
   concurrency on development inputs, warms each deployment and times 60 cells, skipping completed
   cells on resume. The bundle was archived as `benchmark-complete-20261102-210735-72138989815c.zip`.
   `notebooks/Run_Experiments.ipynb` wraps the same CLI, and `JOB=all COST_MODE=provided bash scripts/run_vm.sh`
   was the original batch entry.

6. Each returned bundle was archived by SHA-256, its manifest hashes were verified (768
   files for the predictions, 921 for the benchmark), and it was added to
   [BUNDLE_INDEX.json](../../records/BUNDLE_INDEX.json). For the predictions, an independent check covered
   the 768 manifest files, 638 prediction shards and the protected Kev-4B files, and a metric re-check
   recomputed the classification, probability, cascade and curve results, the paired bootstrap, the
   matched controls and 60 error cases from raw predictions with the archived temperatures and
   thresholds (51/51 checks passed). For the benchmark, an independent audit re-parsed every raw
   trace, recomputed routes with the frozen gate and recomputed P50, P95, accuracy, fallback rate and
   throughput; all 60 cells passed. The re-checks run from `<evidence-root>` with a controller Python
   that has NumPy:

   ```bash
   python .validation/formal-experiment-2026-11-02/check_independent_metrics.py \
     --archive records/bundles/formal-experiment-20261102-181054-be748917f2f2.zip \
     --result /tmp/formal-metrics-recheck.json
   python .validation/benchmark-2026-11-02/independent_metrics.py \
     --archive records/bundles/benchmark-complete-20261102-210735-72138989815c.zip \
     --result /tmp/benchmark-independent-recheck.json \
     --summary /tmp/benchmark-independent-summary.csv
   ```

## Deviations and incidents

1. On 2026-10-30 Kev-4B's Triton build failed with `fatal error: Python.h: No such file or directory`
   because the system Python 3.12 had no development headers. `bash scripts/recover_kev.sh` rebuilt
   the Kev-4B environment on uv-managed CPython 3.12.8 (`repair-python`), removed 33 untracked
   `build/lib/kev/*.py` copies after matching each against the pinned Git blob, and removed three
   unrelated cached models (about 14, 16 and 25 GB) to stay within the home-directory quota. Details
   are in the [V1 validation record](../../VALIDATION.md).
2. On 2026-10-30 the first Kev-4B pilot passed the serial reference check, but its concurrency 8 and 4
   attempts were rejected by a port preflight that misread TIME_WAIT sockets, so its
   `concurrency_check` was a serial self-comparison. The preflight was corrected, the code change
   invalidated the old smoke hash, and `kev_full` re-ran smoke before the Kev-4B formal predictions
   (bundle `kev-experiment-20261031-005733`).
3. On 2026-11-01 the StartLux-4B reference model failed to load because its `device_map` path needs
   Accelerate, which the pinned extra did not declare. `bash scripts/recover_startlux.sh` added
   `accelerate==1.15.0` and `psutil==7.2.2` with `--no-deps` to the reference environment only
   (receipt in [records/patches/](../../records/patches/README.md)); Kev-4B's 6,250 predictions and
   calibration stayed byte-identical.
4. On 2026-11-01 Slurm killed the job for host memory (`OUT_OF_MEMORY`) during the StartLux-4B
   recovery, and host RAM was raised to 100 GB ([TROUBLESHOOTING.md](../TROUBLESHOOTING.md)).
5. Between 2026-11-01 and 2026-11-02 Qwen3.5-4B's FlashInfer sampling JIT failed in turn on `ninja`
   missing from `PATH`, a missing `/usr/local/cuda-12.1/bin/nvcc`, a CUDA 13.4 compiler against CUDA
   13.0 headers, and a missing `curand.h`. `scripts/run_with_vllm_tools.sh` fixed `PATH`, and
   `scripts/run_with_cuda_tools.sh` prepared a hash-pinned, isolated CUDA 13.0 toolchain with cuRAND
   without changing the model environment (receipts in [records/patches/](../../records/patches/README.md)).
   An expired internal session deadline was renewed with `session --renew-session`. All three smokes
   passed on 2026-11-02 (bundle
   `all-smoke-pass-pilot-20261102-151104`). Qwen3.5-4B's smoke checks output labels and
   serial-versus-concurrent agreement and has no independent reference model.
6. None of these repairs changed the data, prompts, model revisions, thresholds or the frozen
   controller source, and all 15,950 formal predictions succeeded on the first request.

## Results and evidence

StartLux-4B reached 93.50% on CLINC and 91.25% on SQuAD (+5.50 pp, 95% CI +3.67 to +7.33, and +5.25 pp,
+3.59 to +6.82, over Qwen3.5-4B). Its test coverage at the frozen gate was 99.83% and 93.75%, with
accepted risk of 6.34% and 6.29% against the 5% validation target, and its SQuAD cascade to
Qwen3.5-4B added 0.25 pp (−0.293 to +0.825). At concurrency 8 direct StartLux-4B served 59.10 and
57.88 inputs/s against 32.71 and 30.76 for Qwen3.5-4B. Reports:
[predictions](../../reports/formal-2026-11-02/README.md) and
[serving](../../reports/benchmark-2026-11-02/README.md); data:
[metrics.json](../../reports/formal-2026-11-02/analysis/metrics.json) and
[summary.csv](../../reports/benchmark-2026-11-02/summary.csv); acceptance:
[BUNDLE_INDEX.json](../../records/BUNDLE_INDEX.json) and [VALIDATION.md](../../VALIDATION.md).

[All experiments](../EXPERIMENTS.md)
