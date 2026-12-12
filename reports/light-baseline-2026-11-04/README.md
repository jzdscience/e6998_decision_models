# CLINC TF-IDF baseline with 400 training labels (accepted 2026-11-04)

Experiment `clinc-tfidf400-v1` trained one fixed TF-IDF and logistic-regression classifier on the 400
calibration labels of the Study 1 (V1) CLINC150 task (15 banking intents plus out-of-scope, OOS) and
used it to predict the 16-class task label directly. It produced 1,850 CPU classifier predictions
(validation 400, main test 600, OOS-only stress 850). No language model was trained or queried.

On the 600 main-test inputs the classifier was correct on 443 (73.83%, 16-class macro-F1 0.7493). On
the same inputs the three Study 1 LLMs scored higher, with Kev-4B at 77.50%, Qwen3.5-4B at 88.00% and
StartLux-4B (StartLux-Decision-v1.1-4B-Instant) at 93.50%. Most of the classifier's 157 errors were
banking requests predicted as OOS (136 of the 450 banking inputs). These are retrospective point
estimates on test data that earlier analyses had already viewed; no interval or significance test was
computed.

## Design

| Item | Setting |
|---|---|
| Experiment | `clinc-tfidf400-v1`, one fixed recipe, retrospective and descriptive; source commit `797aff1edfe17d7daaf93551e6cfc236035b6945`, package `decision_study/baselines/` |
| Task | CLINC150 banking subset with the Study 1 sample IDs and label order, 15 banking intents plus `oos` (16 classes) |
| Training data | Study 1 calibration split, 400 inputs (20 per banking intent and 100 OOS, a 25% OOS share). Labels come from the calibration rows of the Study 2 (V2) `data/fit_gold.json`, and the training and validation rows were checked one by one against the Study 2 `data/examples.jsonl`. Features use the `state` text only. |
| Evaluation pools | Validation 400 (15 × 20 banking + 100 OOS; diagnostic only); main test 600 (450 banking + 150 OOS); stored stress 850 OOS-only inputs (reported as OOS recall); historical mixed stress 1,300 (the 450 main-test banking inputs plus the 850 OOS inputs, overlapping the main test) |
| Features | Word unigrams and bigrams, lowercase, token pattern `(?u)\b\w\w+\b` (tokens of at least two characters), no stop words, `min_df` 1, `max_df` 1.0, no feature cap, raw term frequency, smoothed IDF, L2 row normalization. Vocabulary and IDF were fitted on the 400 training texts only. |
| Classifier | Multinomial logistic regression with L2 penalty (`l1_ratio=0` in scikit-learn 1.9.1), `C=1`, `lbfgs`, `tol=1e-4`, `max_iter=1000`, fitted intercept, no class weights, `random_state` 6998. A convergence warning counts as a failure. Probability columns are mapped explicitly to the Study 1 label order, and argmax ties go to the first label in that order. |
| Selection | None. Validation selected no hyperparameter, threshold or model. |
| Gold access | The model and all 1,850 predictions were frozen first. Evaluation then verified the frozen artifacts, wrote an evaluation-access receipt and only after that read the Study 1 `data/gold.json`. |
| Metrics | Accuracy, 16-class macro-F1, confusion matrix, banking accuracy, OOS precision, recall and F1; the OOS-only pool is reported as OOS recall |
| Comparators | Study 1 predictions of Kev-4B, Qwen3.5-4B and StartLux-4B, matched by sample ID from the Study 1 formal archive (3 config files and 638 shards). Study 1 collected no validation predictions for Qwen3.5-4B. |
| Primary endpoint | Main-test accuracy, reported descriptively; no confirmatory test |
| Hardware and environment | Linux x86_64 CPU (model not recorded), Python 3.11.5, one thread, no GPU. scikit-learn 1.9.1, NumPy 2.3.5, SciPy 1.16.3, joblib 1.6.0, threadpoolctl 3.7.0, narwhals 2.28.0, cloudpickle 3.1.2 ([configs/baseline_cpu_requirements.txt](../../configs/baseline_cpu_requirements.txt)) |
| Protocol | [configs/clinc_tfidf400_protocol.json](../../configs/clinc_tfidf400_protocol.json), which also pins the SHA-256 of the five input files |
| Result archive | `records/bundles/light-baseline-20261105-064105-7fcd28785a06.zip` under the evidence root, 531,979 bytes, 7 members, SHA-256 `7fcd28785a06bf235ee46ca829e4d839cf88743894c5b965cc3e04fcb215414f` |
| Evaluation access | 2026-11-05 06:41:05 UTC (2026-11-04 22:41:05 America/Los_Angeles) |

## Results

### Main test against the Study 1 models

| Model | Main-test correct | Accuracy | 16-class macro-F1 | Banking accuracy (n = 450) | Banking inputs predicted OOS |
|---|---:|---:|---:|---:|---:|
| TF-IDF-400 | 443 / 600 | 73.83% | 0.7493 | 66.00% | 136 |
| Kev-4B | 465 / 600 | 77.50% | 0.7651 | 70.44% | 117 |
| Qwen3.5-4B | 528 / 600 | 88.00% | 0.8714 | 84.44% | 36 |
| StartLux-4B | 561 / 600 | 93.50% | 0.9327 | 91.78% | 20 |

TF-IDF-400 answered 118 fewer main-test inputs correctly than StartLux-4B, 19.67 percentage points (pp)
lower. It was 14.17 pp below Qwen3.5-4B and 3.67 pp below Kev-4B. The Study 1 values were recomputed
from the original predictions matched by sample ID; repeated requests from the serving benchmark were
not counted as extra samples.

Paired outcomes on the main test, from [metrics-audit.json](metrics-audit.json):

| Comparator | Both correct | Both wrong | Only TF-IDF-400 correct | Only comparator correct |
|---|---:|---:|---:|---:|
| Kev-4B | 370 | 62 | 73 | 95 |
| Qwen3.5-4B | 408 | 37 | 35 | 120 |
| StartLux-4B | 424 | 20 | 19 | 137 |

The classifier was trained directly on the 400 calibration labels, whereas the LLMs predicted task
labels from a fixed prompt. Kev-4B and StartLux-4B used the calibration and validation splits for
temperature scaling and routing thresholds and trained no task head on these labels, and Study 1
collected Qwen3.5-4B predictions only for the test and stress inputs.

### Errors and stress pools

The 157 main-test errors consist of 136 banking requests predicted as OOS, 17 banking requests
predicted as another banking intent and 4 OOS inputs predicted as a banking intent. The banking
false-rejection rate was 136/450 = 30.22%. Main-test OOS recall was 146/150 = 97.33%, and OOS
precision was 146/282 = 51.77%.

| Pool | n | Accuracy or recall | 16-class macro-F1 |
|---|---:|---:|---:|
| Validation (diagnostic) | 400 | accuracy 70.75% | 0.7160 |
| Main test | 600 | accuracy 73.83% | 0.7493 |
| OOS-only stress | 850 | OOS recall 98.47% (837/850) | not reported for this pool |
| Historical mixed stress | 1,300 | accuracy 87.23% (1,134/1,300) | 0.7566 |

The mixed stress pool reuses the 450 main-test banking requests and adds the 850 OOS inputs. Banking
correct therefore stays at 297/450, while the OOS share rises from 25% to 65.38%. On the same mixed
pool Kev-4B scored 89.62%, Qwen3.5-4B 94.08% and StartLux-4B 96.62%.

### Model and timing

The vocabulary has 2,184 features, and the classifier recorded 18 iterations. The saved model JSON is
1,095,685 bytes. The Linux, Python 3.11.5 environment recorded in the bundle and all seven dependency
versions match the frozen protocol, and the thread limit was 1.

| Timed step | Duration |
|---|---:|
| Training: vocabulary and IDF fit plus logistic-regression fit on the 400 calibration inputs | 52.10 ms |
| One combined batch of 1,850 inputs: transform, `predict_proba` and class-column reordering | 18.46 ms |

Both durations were measured inside one CPU batch. They exclude process startup, imports, input
verification, JSON serialization and service queueing. The CPU model was not recorded, and neither
measurement was repeated.

## Interpretation and limits

1. Earlier result analyses had already viewed the test and stress inputs, so they cannot serve as a
   new unseen confirmatory set. The result is a retrospective supervised baseline with an explicit
   label budget, and the passing audit leaves that status unchanged.
2. The classifier learned from 400 labels while the LLMs answered from fixed prompts, with Kev-4B and
   StartLux-4B also using calibrated temperatures and thresholds. The supervision of each condition
   has to be listed separately, and the pipeline as a whole cannot be called a same-condition zero-shot
   comparison.
3. No significance test, interval, confirmatory claim or paired significance analysis against the
   LLMs was made, so every difference above is a point estimate.
4. The high main-test OOS recall (97.33%) came with weak banking recognition, since 30.22% of banking
   requests were rejected as OOS.
5. The mixed stress pool shares its 450 banking inputs with the main test. Its higher aggregate
   accuracy reflects the larger OOS share together with the different OOS sample composition, and it
   cannot be read as a stronger model or as a second independent test set.
6. The paired counts (19 inputs where only TF-IDF-400 was correct, 137 where only StartLux-4B was)
   describe local complementarity and do not amount to an achievable routing gain. No test label was
   used to choose a route, threshold or new parameter. The results cannot separate how much sample
   size, lexical features and class distribution each contributed to the banking false rejections.
7. The timings are classifier-only CPU batch durations. They cannot be read as per-request latency,
   and dividing them into the GPU HTTP or SLO goodput results would not give a measured speed ratio.
   The audit did not remeasure them.
8. Hash chains and recorded source paths support the declared fit, freeze and evaluation order as
   integrity evidence. They carry no signature and do not trace file access independently.
9. This experiment adds a lightweight baseline with an explicit supervised budget and covers only the
   400-label TF-IDF recipe. At acceptance the official 1,600-label TF-IDF baseline, a frozen-embedding
   classifier, the StartLux-9B size control and longer systems measurements were still open. The
   1,600-label pool has a 6.25% OOS share and contains 60 earlier engineering-development inputs, so
   differences from it cannot be attributed to the larger training set alone. The 1,600-label and
   MiniLM baselines ran the same day ([cheap-baselines-2026-11-04](../cheap-baselines-2026-11-04/README.md)),
   and the size control and a serving study followed on 2026-11-06
   ([followups-2026-11-06](../followups-2026-11-06/README.md)).

## Files

| File | Content |
|---|---|
| [summary.csv](summary.csv) | One row per model (`tfidf400`, `kev`, `qwen`, `startlux`): main-test correct, count, accuracy and macro-F1; banking correct, count and accuracy; banking inputs predicted OOS; main-test OOS recall; mixed-stress correct, count and accuracy |
| [identity-audit.json](identity-audit.json) | Archive identity receipt: hashes of the 7 members, freeze, access and evaluation links, released commit and source-file hashes, protocol identity, the five input hashes and the pinned packages |
| [metrics-audit.json](metrics-audit.json) | Independently recomputed metrics, confusion matrices, per-class tables and error counts for all four pools; the Study 1 comparator metrics; paired counts; hashes of the 641 verified Study 1 files |
| [replay-audit.json](replay-audit.json) | Saved-parameter replay: vocabulary and IDF checks, 1,850 label matches, probability errors, and the recorded timings with their scope |
| [audit/README.md](audit/README.md) | Inputs and commands for rerunning the audit |
| [audit/audit_identity.py](audit/audit_identity.py) | Standard-library archive and identity audit |
| [audit/audit_metrics.py](audit/audit_metrics.py) | Standard-library metric and comparator audit |
| [audit/replay.py](audit/replay.py) | NumPy replay of the TF-IDF transform, logits, softmax and class remapping from the saved parameters |

The original Chinese report, `RESULTS_ZH.md`, is preserved at tag `course-submission-2026-11-22`
(<https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/reports/light-baseline-2026-11-04/RESULTS_ZH.md>).
The `report_files_sha256` field of the acceptance record pins the bytes of that report and of the
original Chinese audit README, which this English audit README replaced.

## Provenance

The acceptance record is [records/light-baseline-acceptance-2026-11-04.json](../../records/light-baseline-acceptance-2026-11-04.json),
and the software tests and real-input preflight run before the node run are recorded in
[records/light-baseline-preparation-2026-11-04.json](../../records/light-baseline-preparation-2026-11-04.json).
The archive is indexed in [records/BUNDLE_INDEX.json](../../records/BUNDLE_INDEX.json) and in section 6
of [docs/REPRODUCIBILITY.md](../../docs/REPRODUCIBILITY.md). The independent acceptance on 2026-11-04
consisted of four checks, which [audit/README.md](audit/README.md) explains how to rerun:

1. All 7 ZIP members, safe paths and CRCs, the three self-hashes, the four frozen artifact hashes, the
   freeze, access and evaluation links, the source commit and its three source files, and the five
   historical input hashes were verified. The protocol saved in the bundle differs in bytes from the
   source config and parses to identical content.
2. The 400 training IDs are exactly the calibration split. The predictions cover validation 400, test
   600 and stress 850 (1,850 rows) with no overlap with training, the probabilities are valid, and the
   class order agrees with the argmax labels.
3. Independent counters recomputed every reported metric and the 16-class confusion matrices, and all
   matched. The 641 Study 1 comparator files (3 configs and 638 shards) matched the original ZIP, its
   manifest and the local copy.
4. Without calling the production fit or predict functions, the saved vocabulary, IDF, coefficients and
   intercepts were used to rebuild TF-IDF, logits, softmax and the class remapping. All 1,850 labels
   matched, the largest absolute probability difference was 4.44×10⁻¹⁶, the vocabulary matched the
   400 training texts exactly and the recomputed IDF had zero error.

The acceptance did not refit or tune the classifier, rerun any LLM or GPU job, or write a new
evaluation-access receipt.
