# Validation record (2026-10-30)

This is the pre-release validation record of the Study 1 (V1) pipeline, translated from the Chinese
original, which is preserved at tag `course-submission-2026-11-22`
([VALIDATION.md](https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/VALIDATION.md)).

Local software validation ran on macOS (Apple Silicon), with a CPU analysis environment on Python
3.12.14. Acceptance on the L40S GPU node is evidenced by the bundles returned from that node and is
recorded separately below; local tests do not replace GPU acceptance.

## Completed

- 90 CPU tests and 2 subtests passed. They cover data deduplication and label conflicts, split
  isolation, label and probability mapping, temperature and tied-score gates, forced deferral, the
  negative-gain oracle, paired statistics, resume and checksums, configuration locks, session
  deadlines, service configuration and result-completeness checks. Newly added tests cover Python
  environment repair, preservation of pinned dependencies, recovery from interruption, cleanup of
  named caches with symlink protection, checks of build copies against the pinned source, real TCP
  restart and listener protection, and the semantics of concurrency reporting.
- The official CLINC and SQuAD data were downloaded, and the SHA-256 of all 4 source files matched
  the pinned versions. Preparation produced 6,250 formal inputs and 128 separate development inputs.
  The prediction quotas are Kev 6,250, StartLux 6,250 and Qwen 3,450.
- After cleaning, SQuAD keeps 130,183 train and 11,852 dev questions. Deduplication on the
  model-visible input quarantined 86 conflicting records and removed 71 same-label duplicates; the
  project test set covers 35 articles.
- A full-scale CPU integration run used these real inputs with explicitly labelled artificial
  predictions: writing and resuming 15,950 predictions → temperature and gate → 2,000 bootstrap
  repetitions and 100 random-routing seeds → 18 PNG/PDF figure files → export, verification and
  import of 674 result files. These are software tests only and cannot be used as model accuracy,
  calibration or speed results.
- The 6 full revisions of the three models, the Kev base model and the two official code
  repositories were verified online. Startup still verifies the locked information and never falls
  back silently to main/latest.
- The CPU paths of both notebooks were executed; the GPU, installation and live-demo branches were
  switched off by parameters.
- Python source files were compiled, and the notebook format and the Bash launcher syntax were
  checked.
- `doctor` and a partial pilot-bundle export were run from the source directory with a system Python
  without NumPy, confirming that the network preflight for the GPU node does not depend on installing
  the analysis libraries first.

Data fingerprint:

```text
839927242dd73b0e399e4a87c99ea81bca0965ccd3a71258f4e89886aa03ae57
```

Test fixtures and their generated outputs are not included in the delivered code ZIP. The code
package carries a per-file `SOURCE_SHA256.json`, and every result bundle from a real run also has its
own checksum manifest.

## Still to be completed on the GPU node

1. The Kev concurrency check after the port-preflight fix; the serial check that passed cannot
   replace concurrency validation.
2. Dependency installation and small GPU tests for the remaining models; reachable metadata does not
   guarantee that every wheel is reachable.
3. Acceptance of real tokenizer lengths for StartLux and Qwen, checks of their reference and serving
   paths and outputs, bidirectional prompt attention in every StartLux worker, and checks that
   concurrent responses are attributed to the right requests.
4. GPU memory needs of the longest inputs, two models resident on one GPU, formal inference, and
   measured throughput and latency.

An early return from the GPU node confirmed the L40S, the four metadata endpoints and a successful
Kev dependency installation and check. That run exited in the Triton GCC compilation step of Kev
reference inference, and the compiler stderr showed that the system Python 3.12 lacked `Python.h`. A
new repair entry point rebuilds the selected environment with uv-managed CPython 3.12.8. This Python
was downloaded locally, its headers were found, and a C extension was compiled and loaded; this is
macOS CPU validation and cannot replace Triton/GPU acceptance of the repair on the L40S node.
There are no formal model predictions. New regression tests cover normalisation of Kev's
four-decimal transport values, preservation of the raw response, selection under rounding ties,
rejection of invalid vectors, location of subprocess logs and the Triton check call.
How much a single session completes and what a run costs have not been measured, and completing all
experiments within one 24-hour session is not promised. The `provided` mode records allocated time
only and does not treat the provided compute as having zero economic cost.

If smoke fails, return `pilot_bundle.zip` so that the repair can follow the actual logs. Do not
change the test set, loosen numeric thresholds or remove model version locks to make it pass.

The command order of the recovery script was verified by simulation: cleanup of the named legacy
caches → pinned Python repair → Kev-only smoke. No deletion, environment replacement or GPU inference
was executed on the GPU node at this point; those operations are carried out by running the recovery
script on the node.

## Pilot bundles received from the GPU node

All 34 manifest files of the bundle returned on 2026-10-30 passed SHA-256 verification, and the data
fingerprint matched. All 6,378 Kev inputs passed the token preflight; the longest input is 1,081
tokens, with no truncation and no limit exceeded. The old flow's small BF16 CUDA test passed, but it
does not cover Triton compilation. The repaired Linux managed Python 3.12.8 was checked and has
`Python.h`, with an empty missing list. The repair stopped at a false positive in the source check,
caused by `build/lib/kev/*.py` files left by the old installation. A local wheel build of the pinned
Kev commit reproduced the same 33 untracked build copies. The updated check verifies, one by one,
that each copy equals the original Git blob at the pinned HEAD before removing these copies; in the
reproduction the re-check was clean and `git diff --exit-code HEAD` passed. Regression tests cover
repeated builds, file names with spaces, modified copies, unknown files, real source changes,
symbolic links on files or parent directories, and a wrong HEAD; on refusal the files are kept, and
no whole-directory cleanup is used. This early pilot had not yet passed full model acceptance and
contains no formal predictions.

### Later return: 2026-10-30 13:21 PDT

All 39 manifest files of this bundle passed SHA-256 verification; the ZIP SHA-256 is
`642dfc0e0a550250624c60379a4784a4fdd1a0054fcf30e7fe92c5b17194b139`. `repair-kev.json` is complete,
and BF16 arithmetic and initialisation of the Triton CUDA driver helper both passed on the L40S. All
128 development inputs returned successfully.

| Reference implementation vs serving interface | CLINC (64 inputs) | SQuAD (64 inputs) |
| --- | ---: | ---: |
| Predicted-label agreement | 63/64 (98.4375%) | 64/64 (100%) |
| Mean maximum probability difference | 0.003123 | 0.002760 |
| p95 maximum probability difference | 0.008396 | 0.008767 |

These comparisons meet the diagnostic thresholds set in advance. They measure neither task accuracy
nor serving performance.
The service log records a normal shutdown, but the concurrency 8 and 4 attempts were both rejected
by the port preflight, and the run fell back to serial. The original report's concurrency_check was
a serial self-comparison and cannot be used as evidence of concurrency validation.
A local TCP reproduction confirmed that a TIME_WAIT connection left after shutdown makes a bind probe
without SO_REUSEADDR report the port as occupied. The new preflight allows this normal rebinding and
still rejects ports with an active listener; SO_REUSEPORT is not enabled, and unknown processes are
never terminated. The TCP state on the node at that time was not captured directly.

The new report distinguishes `serial_only` from `verified`, and client concurrency capability is not
reported as server batching. The code update invalidates the old smoke configuration hash, and
kev_full re-runs acceptance automatically before formal predictions start. The old last_error.json in
the bundle records the earlier failure; the current stage follows the latest status and smoke. There
are still no formal predictions, and StartLux and Qwen have not passed acceptance.
