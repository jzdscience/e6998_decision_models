# Architecture

The code is one Python package, `decision_study`. The Study 1 (V1) pipeline sits at the package
root, and every later study is a subpackage with its own frozen protocol in `configs/`. All studies
follow the same lifecycle, and their accepted outputs feed two CPU-only consumers: the analysis
scripts in `analysis/` and the Decision Lab in `decision_study/lab/`.

```mermaid
flowchart LR
    data["Official datasets<br/>(SHA-256 pinned)"] --> prepare["prepare<br/>deterministic splits"]
    prepare --> preflight["preflight / smoke<br/>parser, token and runtime checks"]
    preflight --> collect["collect<br/>HTTP requests to model services"]
    collect --> store[("append-only journal<br/>+ checksummed shards")]
    store --> freeze["freeze<br/>policies and thresholds<br/>before holdout gold is read"]
    freeze --> evaluate["evaluate<br/>metrics and bootstrap intervals"]
    evaluate --> bundle["export<br/>result bundle ZIP"]
    bundle --> audit["independent audit<br/>re-scores the raw bundle"]
    audit --> accepted["reports/ and records/<br/>accepted summaries and receipts"]
    accepted --> analysis["analysis/<br/>tables, figures, notebook"]
    accepted --> labbundle["reports/decision-lab-*<br/>portable Lab bundles"]
    labbundle --> lab["Decision Lab<br/>CPU only, no model calls"]
```

Raw bundles, prepared data, weights and environments stay outside Git; the repository keeps the
code, the frozen protocols, the accepted summaries and the receipts that pin the raw bundles by
SHA-256 ([ARTIFACTS.md](ARTIFACTS.md)).

## Module map

| Path | Role |
|---|---|
| `decision_study/data.py` | Deterministic, source-verified data preparation for Study 1 (CLINC and SQuAD splits by hashed sample IDs, seed `6998-solo-v1`). |
| `decision_study/adapters.py` | HTTP model interfaces: the decision-model request and the constrained-JSON Qwen request, plus strict response parsing. |
| `decision_study/runtime.py` | Pinned, isolated GPU runtimes (vLLM and the Kev serving stack); importing it never imports Torch. |
| `decision_study/runner.py` | Protocol gates, smoke checks and resumable live prediction. |
| `decision_study/storage.py` | Append-only local journal and atomic, checksummed result shards. |
| `decision_study/analysis.py` | Frozen-prediction analysis: temperature scaling, the risk gate, routing controls, paired bootstrap. No model calls. |
| `decision_study/benchmark.py` | Live cascades and wall-clock serving measurements on one device. |
| `decision_study/artifacts.py` | Portable, checksummed result bundles (export and safe import). |
| `decision_study/budget.py` | Persistent session deadlines for allocations with a fixed end time. |
| `decision_study/cli.py` | The Study 1 command line (`python -m decision_study`, console script `decision-study`). |
| `decision_study/v2/`, `decision_study/v3/` | Study 2 (SQuAD routing on a fresh holdout, open-loop serving) and Study 3 (ANLI with 4B and 9B fallbacks). |
| `decision_study/baselines/`, `cheap_baselines/` | Retrospective CLINC CPU classifiers (TF-IDF and frozen MiniLM). |
| `decision_study/service_study/`, `size_control/` | CPU/GPU service study under a 500 ms SLO; StartLux-9B size control on ANLI. |
| `decision_study/upgrade_study/` | 9B serving study: upgrading the decision model versus adding a generative fallback. |
| `decision_study/direct_matrix/`, `cpu_matrix/` | Retrospective completion of the direct-accuracy matrix (LLM cells and CPU cells). |
| `decision_study/learnability/`, `learnability_profile/` | Study 4 (ANLI routing learnability) and its development-only runtime profile. |
| `decision_study/budget_serving/` | Online budget-serving follow-up with a causal cap on fallback calls. |
| `decision_study/lab/` | The Decision Lab: evidence loaders, page renderers and the Gradio app. |
| `analysis/` | `results_tables.py` (headline tables), `figures/make_figures.py` (six result figures), `check_figure_pins.py`. |
| `scripts/` | Entry points for every study, release verifiers, audits and `reproduce_cpu.sh` ([scripts/README.md](../scripts/README.md)). |
| `configs/` | Frozen protocols and runtime pins, one file per study. |

`SOURCE_SHA256.json` and the V2/V3 release manifests list the files whose bytes the release
verifiers check, and later studies pin their sources in acceptance records under `records/`. New
work goes into new files, and the bound files keep their bytes ([AGENTS.md](../AGENTS.md)).

## Error handling

When a check cannot prove that an input is the accepted one, the code stops with a message that
names the problem, without guessing or substituting a value.

1. `StudyError` (in `decision_study/common.py`) and data-specific errors such as `DataError` carry
   the reason for every stop. Command-line
   entry points turn them into a non-zero exit and one line of text; the Lab CLI, for example,
   exits with status 2 and `Decision Lab: <reason>`, and the node runners print
   `BLOCKED: <reason>` and stop.
2. Dataset archives are pinned by SHA-256 in each study's preparation code, every file a Lab page
   reads is checked against a SHA-256 pinned in its bundle manifest or acceptance record, and
   `runner.protocol_config` hashes the serialized requests and the controller sources
   (`adapters.py`, `runner.py`, `runtime.py`, `storage.py`, `common.py`) into the run's protocol.
3. `adapters.parse_response` validates each model answer before it is stored. It rejects decision
   answers whose probabilities are missing, non-finite, outside [0, 1] or off a total of one, or
   whose choice differs from the most probable label, and it rejects Qwen answers that did not
   finish normally or name a label outside the allowed set.
4. `runner.predict_examples` stops after 50 inputs if more than 1% ended in terminal runtime
   errors, completed sample IDs are skipped on restart, and session
   deadlines (`budget.py`) stop work before an allocation ends.
5. `artifacts.import_bundle` refuses bundles over 2 GB,
   extraction through symlinks and files whose hash differs from the bundle manifest; the
   notebooks' source extraction also rejects absolute paths and `..` entries.
6. The Lab's selectors offer only the measured rates and deadlines. Any other value raises an error
   in the page function, and nothing is interpolated (`decision_study/lab/serving_budget_view.py`);
   non-finite evidence values cannot be displayed.

The tests exercise these paths with tampered copies of evidence, corrupt payloads, missing inputs
and malformed answers ([TESTING.md](TESTING.md)).

## Performance design

The research question is about cost as much as accuracy, so the serving path and the measurement
setup were designed for comparable timings.

1. A decision model answers with a probability for every label of the fixed set in one HTTP
   request (`adapters.decision_request`). Qwen generates a JSON object constrained to the label
   enum, with temperature 0 and at most 64 new tokens (`adapters.qwen_request`).
2. GPU services run in vLLM in BF16 with prefix caching and chunked prefill disabled, an
   8,192-token limit and a fixed GPU memory share per engine (`runtime.py`, per-study values in
   [REPRODUCIBILITY.md](REPRODUCIBILITY.md#4-pinned-models-data-and-settings)), so deployments are
   compared under the same settings.
3. Client concurrency is chosen on development inputs. The benchmark tries 8, then 4, then 1 concurrent
   requests for every deployment and keeps the first level that all of them pass; each deployment is
   then measured both at that level and at concurrency 1, the serial control (`benchmark.py`). Later studies use open-loop arrivals with fixed deadlines and count
   on-time correct answers per second.
4. The CPU classifiers serve with one inference thread and batch size 1
   (`configs/service_study_protocol.json`), which makes them the low-cost reference that the GPU
   services are compared against.
5. Collection is resumable, so an interrupted allocation loses no finished work. Predictions are
   journaled with `fsync` and written in atomic shards of 25 rows (`storage.py`).
6. The Lab serves precomputed portable bundles and imports each subcommand's modules only when the
   subcommand runs; `python -m decision_study.lab check` verifies all bundles in under a second.

The measured outcomes of this design, such as StartLux-4B serving 1.8–1.9 times the throughput of
Qwen3.5-4B at concurrency 8 in Study 1, are in the [README](../README.md#results-at-a-glance) and
[reports/README.md](../reports/README.md).
