# CLINC TF-IDF-1600 and frozen MiniLM baselines (accepted 2026-11-04)

Experiment `clinc-cheap-v1` fitted three fixed supervised classifiers on the Study 1 (V1) CLINC150
task (15 banking intents plus out-of-scope, OOS): TF-IDF-1600 (word TF-IDF features, 1,600 training
labels), MiniLM-400 (frozen all-MiniLM-L6-v2 embeddings, the 400 calibration labels) and MiniLM-1600
(the same encoder, 1,600 labels). Each classifier predicted the same 1,850 inputs (validation 400, main
test 600, OOS-only stress 850), 5,550 prediction rows in all. The earlier TF-IDF-400 result
([light-baseline-2026-11-04](../light-baseline-2026-11-04/README.md)) serves as a historical reference
and was not refitted. No language model was run.

MiniLM-1600 was correct on 559 of the 600 main-test inputs (93.17%), two fewer than StartLux-4B
(StartLux-Decision-v1.1-4B-Instant) in Study 1 (561/600, 93.50%). MiniLM-1600 recognized more banking
requests than StartLux-4B (95.11% against 91.78%) and detected fewer OOS inputs (main-test OOS recall
87.33% against 98.67%). TF-IDF-1600 reached 84.50% and MiniLM-400 90.67%.
All comparisons are retrospective point estimates with paired counts; no interval, equivalence or
non-inferiority test was computed.

## Design

| Item | Setting |
|---|---|
| Experiment | `clinc-cheap-v1`, fixed on 2026-11-04 before the node run; retrospective and descriptive; source commit `1b70899bbcf15ee686df04b36e0c333a2fc21e5c`, package `decision_study/cheap_baselines/` |
| Conditions | `tfidf1600`: word unigram and bigram TF-IDF, 1,600 labels. `minilm400`: frozen all-MiniLM-L6-v2, 384 dimensions, the 400 calibration labels. `minilm1600`: the same frozen encoder, 1,600 labels. One fixed parameter set per condition. |
| Training pools | The full pool is the official CLINC banking training data (15 intents × 100) plus the official `oos_train` set (100), 1,600 inputs with a 6.25% OOS share. It contains the 60 banking texts of the earlier engineering-development set and none of the 4 authored OOS fixtures. The Study 1 calibration split (20 per intent plus 100 OOS, a 25% OOS share) is an exact subset. Neither pool shares a sample ID or an NFKC, casefold and whitespace-normalized text with validation 400, main test 600 or the OOS stress 850; this check does not rule out semantic near-duplicates. The 135 other CLINC intents were not relabeled as OOS. |
| Data source | CLINC `oos-eval` at revision `828f8093932c8fe6ca7936c3d2e52903b1c523de`, `data_full.json` and `domains.json` pinned by SHA-256; a separate `prepare` step extracted `train1600.jsonl` (SHA-256 `cec43d033880b75b77933bed0b03d345a36321a63f105f53e279851bd654f468`) and its manifest without reading the Study 1 gold |
| Evaluation pools | The same as for TF-IDF-400: validation 400 (diagnostic only), main test 600 (450 banking + 150 OOS), OOS-only stress 850 (reported as recall), historical mixed stress 1,300 (the 450 main-test banking inputs plus the 850 OOS inputs) |
| TF-IDF features | The TF-IDF-400 recipe: lowercase, token pattern `(?u)\b\w\w+\b`, no stop words, no feature cap, raw term frequency, smoothed IDF, L2 row normalization; fitted on the declared training texts only |
| Encoder | `sentence-transformers/all-MiniLM-L6-v2` at revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, official unquantized ONNX model; eight files pinned by SHA-256 and size (90,873,127 bytes). ONNX Runtime 1.31.1 on `CPUExecutionProvider` with one intra-op and one inter-op thread and tokenizer parallelism off; batch size 32, dynamic right padding with pad ID 0; attention-mask mean pooling followed by L2 normalization; float32 storage, cast to float64 for the classifier. Maximum length 256 tokens including special tokens (from `sentence_bert_config.json`); longer inputs are rejected and never truncated. One shared pass encoded 3,450 inputs (1,600 training and 1,850 evaluation). |
| Classifier | Multinomial logistic regression, L2, `C=1`, `lbfgs`, `tol=1e-4`, `max_iter=1000`, no class weights, seed 6998. A convergence warning stops the run. |
| Selection | None. Validation is diagnostic, and all three models and their predictions were frozen in one global freeze before scoring. |
| Gold access | Scoring verified the complete freeze and the three prediction sets, persisted an evaluation-access receipt and then read the Study 1 gold for the first time |
| Metrics | Accuracy, 16-class macro-F1, banking accuracy, OOS precision, recall and F1, confusion matrices; the OOS-only pool is reported as recall |
| Comparators | TF-IDF-400 and the Study 1 predictions of Kev-4B, Qwen3.5-4B and StartLux-4B, matched by sample ID from their original archives |
| Hardware and environment | Linux x86_64 CPU (only the architecture recorded), Python 3.11.5, one thread, no GPU; 24 pinned packages in [configs/cheap_baseline_requirements.txt](../../configs/cheap_baseline_requirements.txt) |
| Protocol | [configs/clinc_cheap_protocol.json](../../configs/clinc_cheap_protocol.json) |
| Result archive | `records/bundles/cheap-baselines-20261105-073350-7f00178c7bd1.zip` under the evidence root, 6,793,864 bytes, SHA-256 `7f00178c7bd1d86eeeb121929131447675d0053c10072f687f88d7e3ae77b2be`; 15 members (12 fitted artifacts plus freeze, access and evaluation). The encoder weights are excluded and can be restored from the pinned revision and hashes. |
| Evaluation access | 2026-11-05 07:33:50 UTC (2026-11-04 23:33:50 America/Los_Angeles) |

## Results

### Main test

The 600 main-test inputs are 450 banking requests and 150 OOS inputs. The historical rows were
recomputed from the original archives by sample ID; no repeated serving-benchmark request was counted
as an extra sample.

| Model | Main-test correct | Accuracy | Banking accuracy (n = 450) | Main-test OOS recall (n = 150) | 16-class macro-F1 |
|---|---:|---:|---:|---:|---:|
| TF-IDF-400 (historical) | 443 / 600 | 73.83% | 66.00% | 97.33% | 0.7493 |
| TF-IDF-1600 | 507 / 600 | 84.50% | 91.56% | 63.33% | 0.8668 |
| MiniLM-400 | 544 / 600 | 90.67% | 89.78% | 93.33% | 0.9077 |
| MiniLM-1600 | 559 / 600 | 93.17% | 95.11% | 87.33% | 0.9335 |
| Kev-4B (Study 1) | 465 / 600 | 77.50% | 70.44% | 98.67% | 0.7651 |
| Qwen3.5-4B (Study 1) | 528 / 600 | 88.00% | 84.44% | 98.67% | 0.8714 |
| StartLux-4B (Study 1) | 561 / 600 | 93.50% | 91.78% | 98.67% | 0.9327 |

With the same 400-label budget, MiniLM answered 101 more inputs correctly than TF-IDF (+16.83
percentage points, pp). With the same 1,600-label budget, it answered 52 more (+8.67 pp).

MiniLM-1600 and StartLux-4B are two correct answers apart in total. Only MiniLM-1600 was correct on 26
inputs, only StartLux-4B on 28, both on 533 and neither on 13. On the banking subset MiniLM-1600 was
correct on 15 more requests (428 against 413), and on the OOS subset on 17 fewer (131 against 148).

The supervised classifiers trained a task head on 400 or 1,600 labels, whereas the LLMs predicted from
a fixed prompt and received no weight updates from these labels. Kev-4B and StartLux-4B also used the
calibration and validation splits to fit a temperature and choose routing thresholds, and Qwen3.5-4B
predicted only the test and stress inputs. The public pretraining-data exposure of every model is
unknown.

### Validation and stress pools

| Model | Validation accuracy (n = 400) | OOS-only stress recall (n = 850) | Mixed stress accuracy (n = 1,300) |
|---|---:|---:|---:|
| TF-IDF-400 (historical) | 70.75% | 98.47% | 87.23% |
| TF-IDF-1600 | 93.00% | 68.35% | 76.38% |
| MiniLM-400 | 94.75% | 98.24% | 95.31% |
| MiniLM-1600 | 98.25% | 90.59% | 92.15% |
| StartLux-4B (Study 1) | 98.75% | 99.18% | 96.62% |

Moving MiniLM from 400 to 1,600 labels added 15 correct main-test answers (+2.50 pp), the net of 24
more banking and 9 fewer OOS answers. On mixed stress the same change lost 41 correct answers
(−3.15 pp), because banking still gained 24 while the 850 OOS inputs lost 65. Moving TF-IDF from 400 to
1,600 labels added 64 correct main-test answers (+10.67 pp), the net of 115 more banking and 51 fewer
OOS answers, and lost 141 correct answers on mixed stress (−10.85 pp). Full counts and paired
breakdowns are in [metrics-audit.json](metrics-audit.json).

### CPU timing

The frozen MiniLM encoder processed the 3,450 shared inputs (1,600 training and 1,850 evaluation) in
one CPU pass. The longest input had 25 tokens, the stored matrix is 3,450 × 384 float32, and nothing
was truncated. The eight encoder files total 90,873,127 bytes, and each classifier-head JSON of about
170 KB comes on top of them.

| Encoder component, 3,450 inputs | Seconds |
|---|---:|
| File verification | 0.067 |
| Tokenizer load | 0.023 |
| Tokenization | 0.088 |
| ONNX session load | 0.191 |
| Inference and pooling | 14.598 |
| Total | 14.968 |

| Component | TF-IDF-1600 | MiniLM-400 | MiniLM-1600 |
|---|---:|---:|---:|
| Training feature fit | 21.615 ms | shared encoder pass | shared encoder pass |
| Logistic-regression fit | 118.780 ms | 19.655 ms | 62.622 ms |
| Feature transform, 1,850 evaluation inputs | 17.303 ms | in the shared encoder pass | in the shared encoder pass |
| Logistic-regression prediction, 1,850 inputs | 0.986 ms | 1.686 ms | 1.709 ms |

These are single internal batch timings recorded on the original Linux machine. The roughly 1.7 ms for
the MiniLM conditions covers the classifier head only. The encoder total mixes training and evaluation
inputs, so the evaluation share cannot be derived from it, and the shared encoding cost cannot be
counted as zero for both MiniLM conditions. The clocks exclude process startup, installation,
downloads, serialization and HTTP queueing; nothing was repeated, and the processor is recorded only
as x86_64. The offline audit did not remeasure the Linux timings.

## Interpretation and limits

1. The original report concluded that the results support counting supervised CPU classifiers among
   the deployment candidates for this CLINC task and that they give no cost or latency comparison on
   the same basis as the GPU services.
2. The MiniLM-versus-TF-IDF differences compare features and encoders under fixed supervised
   conditions. They do not support a general claim that lightweight models outperform LLMs, and they
   do not extend to SQuAD or ANLI, where this baseline had not been run when the report was accepted.
   A later follow-up fitted separate classifiers on those tasks
   ([cpu-matrix-2026-11-11](../cpu-matrix-2026-11-11/README.md)).
3. The 559 against 561 result for MiniLM-1600 and StartLux-4B is a descriptive near-tie. No
   equivalence or non-inferiority test was run, and no new router was selected from these predictions
   or reported with a confirmatory gain.
4. Going from 400 to 1,600 labels changed the sample size (300 to 1,500 banking inputs) and the OOS
   share (25% to 6.25%) together and added 60 earlier engineering-development texts. The experiment
   did not separate these causes, so the changes cannot be attributed to more data alone or to the
   class prior alone.
5. The main test and mixed stress share the same 450 banking requests; mixed stress adds 850 OOS
   inputs, raising the OOS share from 25% to 65.38% with a different OOS composition. The two workloads
   are not independent. The 850-input OOS pool is reported only as recall, because its 16-class
   macro-F1 says nothing about multiclass recognition. Validation stayed diagnostic, and no parameter
   or threshold changed because of these results.
6. The test data had been viewed before, so the results remain a retrospective supervised baseline.
   The audits did not fit, tune, change the original evaluation or write a new evaluation-access
   receipt. The hash chains serve as integrity evidence, and they carry no signature and record no
   independent trace of file access.
7. The shared encoder pass took 14.968 s for 3,450 inputs and each MiniLM head about 1.7 ms for 1,850
   predictions, which shows that the CPU compute path runs. These figures cannot be divided into the
   GPU request latency or SLO goodput of the LLM studies to claim a measured speed ratio. A serving comparison with MiniLM
   as a CPU deployment condition under the same inputs, arrivals, concurrency and clock was left to a
   later systems measurement, which ran on 2026-11-06 together with the then still pending StartLux-9B
   size control ([followups-2026-11-06](../followups-2026-11-06/README.md)).
8. The two CLINC baseline experiments together produced 7,400 CPU classifier predictions (1,850 for
   TF-IDF-400 and 5,550 in this experiment), counted separately from the 44,450 formal LLM
   predictions of Studies 1–3 (V1–V3). The 7,400 predictions are not 7,400 independent evaluation
   inputs.

## Files

| File | Content |
|---|---|
| [summary.csv](summary.csv) | One row per model (`tfidf400`, `tfidf1600`, `minilm400`, `minilm1600`, `kev`, `qwen`, `startlux`): main-test correct, count, accuracy and macro-F1; banking correct, count and accuracy; banking inputs predicted OOS; main-test OOS correct, count and recall; OOS-only stress recall; mixed-stress accuracy |
| [identity-audit.json](identity-audit.json) | Identity receipt: the 15 member hashes, freeze, access and evaluation chain, released commit and its eight source, script and dependency files, the five project and two prepared inputs, the eight encoder files and the 24 package versions |
| [metrics-audit.json](metrics-audit.json) | Independently recomputed metrics and confusion matrices for all seven models and four pools, training label counts, paired comparisons, and the hashes of the verified TF-IDF-400 and Study 1 files |
| [replay-audit.json](replay-audit.json) | Saved-parameter replay of the three classifiers: label matches, probability errors, TF-IDF vocabulary and IDF checks, token-length checks |
| [encoder-audit.json](encoder-audit.json) | Independent ONNX replay of the 3,450 embeddings, the replayed features passed through both MiniLM heads, and the recorded encoder and classifier timings with their scope |
| [audit/README.md](audit/README.md) | Inputs and commands for rerunning the four audits |
| [audit/audit_identity.py](audit/audit_identity.py) | Standard-library archive, release and input identity audit |
| [audit/audit_metrics.py](audit/audit_metrics.py) | Standard-library metric and paired-comparison audit |
| [audit/replay.py](audit/replay.py) | NumPy replay of the three saved classifiers |
| [audit/audit_encoder.py](audit/audit_encoder.py) | ONNX Runtime replay of the frozen encoder and pooling |

The original Chinese report, `RESULTS_ZH.md`, is preserved at tag `course-submission-2026-11-22`
(<https://github.com/jzdscience/e6998_decision_models/blob/course-submission-2026-11-22/reports/cheap-baselines-2026-11-04/RESULTS_ZH.md>).
The `report_files_sha256` field of the acceptance record pins the bytes of that report and of the
original Chinese audit README, which this English audit README replaced.

## Provenance

The acceptance record [records/cheap-baselines-acceptance-2026-11-04.json](../../records/cheap-baselines-acceptance-2026-11-04.json)
lists the archive, the audit receipts and the validation counts. The software tests, a real encoder
smoke test on authored sentences and the real-input preflight that preceded the node run are recorded
in [records/cheap-baselines-preparation-2026-11-04.json](../../records/cheap-baselines-preparation-2026-11-04.json).
The archive is indexed in [records/BUNDLE_INDEX.json](../../records/BUNDLE_INDEX.json) and in section 6
of [docs/REPRODUCIBILITY.md](../../docs/REPRODUCIBILITY.md). Four independent audits accepted the
bundle; [audit/README.md](audit/README.md) explains how to rerun them.

1. The identity audit verified the 15 ZIP members, the 12 frozen artifacts, three self-hashes, the
   freeze, access and evaluation chain, the fixed commit with its eight source, script and dependency
   files, five project inputs, two prepared inputs and the eight actual encoder files. The original
   timestamps and bytes were preserved.
2. The metrics audit found 1,850 predictions per condition (5,550 in all) and recomputed the training
   membership for 400 and 1,600 labels, the feature IDs and text hashes, and every confusion matrix and
   metric, all matching. The TF-IDF-400 bundle and the 641 config and shard files of the Study 1
   archive were hash-verified and aligned by sample ID, and no historical model was retrained.
3. The saved-parameter replay rebuilt the TF-IDF transform and the logits, softmax and class remapping
   of the three classifiers without the production `fit` or `evaluate`. All 5,550 labels matched, with
   largest probability differences of 4.44e−16 (TF-IDF-1600), 1.55e−15 (MiniLM-400) and 1.33e−15
   (MiniLM-1600). The 4,717-feature TF-IDF vocabulary matched the 1,600 training texts exactly, and the
   IDF error was 0.
4. The encoder replay used an independent ONNX and pooling implementation on the fixed model and
   inputs to recompute the 3,450 rows. The largest absolute difference from the original matrix was
   2.98e−7, the smallest cosine similarity 0.9999999999986482, and all token lengths matched. Passing
   the replayed features through the two saved MiniLM heads left all 1,850 labels of each head
   unchanged. The original matrix was not replaced.

The small encoder differences may come from the platform and backend together with the reduction order
of the independent pooling, and they cannot be attributed to hardware alone. The replay confirms the
numerical stability of these saved predictions. Byte-identical results for other inputs and backends
are not guaranteed.
