# SQuAD 与 ANLI 的 CPU 基线补齐结果（cpu-matrix-v1）

2026-11-11 验收（America/Los_Angeles；证据里的 UTC 时间为 11/12 07:30–07:45）。协议见
[CPU_MATRIX_PROTOCOL_ZH.md](../../docs/CPU_MATRIX_PROTOCOL_ZH.md)，机器可读版本是
[`configs/cpu_matrix_protocol.json`](../../configs/cpu_matrix_protocol.json)（revision 1，SHA-256 `5cec1a95…`），
运行步骤见 [RUN_CPU_MATRIX_ZH.md](../../docs/RUN_CPU_MATRIX_ZH.md)，正式验收记录为
[cpu-matrix-2026-11-11-acceptance.json](../../records/cpu-matrix-2026-11-11-acceptance.json)。

论文 Table 2 的四行 CPU 分类器原先只有 CLINC 一列有值，因为原基线协议只在 CLINC 上训练和评价它们（见
[TF-IDF400 报告](../light-baseline-2026-11-04/RESULTS_ZH.md)与
[TF-IDF1600、MiniLM 报告](../cheap-baselines-2026-11-04/RESULTS_ZH.md)）。这次按 Ju 的授权，在本机 Mac CPU 上补齐
SQuAD 2.0 S1 test、S2 holdout 和 ANLI test 三列的 12 格。四个配方在 SQuAD 和 ANLI 上各拟合一次，共 8 个分类器；
SQuAD 的同一个分类器同时评价 S1 和 S2；新测试预测共 36,800 条。4 个 CLINC CPU 格、20 个 LLM 格以及全部路由和
服务结果保持原值，Table 2 的 36 格现在都有验收结果。

## 1. 运行与验收

| 项目 | 记录 |
|---|---|
| 结果包 | `cpu-matrix-formal-20261112-89bf19f06b31.zip`，54,211,276 字节，SHA-256 `89bf19f06b31545246650467ce65acd1c3428364ae6a6e7f440d89739ce17d9a`；113 个 ZIP 成员，即 `bundle_manifest.json` 加上它列出的 112 个文件，其中 `code/` 下是经哈希核验的 22 个冻结源码文件 |
| 存放 | 外部证据根的 `records/bundles/`，登记在 [BUNDLE_INDEX.json](../../records/BUNDLE_INDEX.json)。包内的准备输入、训练标签、特征、8 个模型和全部预测留在 Git 外；测试 gold 只在固定 SHA 的直接矩阵包（`689c0b68…`）中，CPU 包不重复保存 |
| 源码 | 22 个身份文件在每个阶段的身份核对中都与 `prepare` 的记录一致（编码期间的短暂改动见下方“过程记录”）。新实现运行时尚未提交，运行记录的提交为 `5db9d56`（`experiment_files_committed: false`），可复现的源码字节以包内 `code/` 为准 |
| 运行环境 | 本机 Mac（Darwin arm64）CPU，CPython 3.13.3、scikit-learn 1.9.1、onnxruntime 1.31.1（CPUExecutionProvider），BLAS 与推理都是单线程；未使用 GPU |
| 协议 | revision 1 在 `prepare` 之前批准；相对审阅草稿只改了 `status` 字段，科学参数与数据固定值不变 |
| 顺序（UTC，11/12） | 冻结 07:36:37，gold 访问收据 07:38:50，评价 07:38:51，之后是自审与导出 |
| 批量耗时 | 一次共享的 MiniLM 编码约 67.8 秒（20,736 个唯一字段、21,083 个块），8 次拟合连同 36,800 条预测约 3.4 秒。这些是批量处理时间，没有测量服务延迟或吞吐 |
| 验收 | 独立数值复算、独立参数重放、拟合前输入验收（25,287 项检查）和实现自审均为 PASS，见第 8 节与[验收记录](../../records/cpu-matrix-2026-11-11-acceptance.json) |
| 过程记录 | 验收记录保留两件事。其一，记录器对状态字符串的断言失败后，shell 照原计划启动了拟合，root 的拟合批准记录因此在拟合启动后才写完；方法、预测和 gold 的读取顺序都没有变。其二，编码期间曾短暂加入一个空输出目录检查，拟合前已恢复为审阅过的原字节，编码进程加载的是原模块 |

## 2. 训练数据与特征

两个训练池只用此前研究里的拟合用数据。

- SQuAD：论文 Table 1 的 calibration 1,000 条与 validation 1,000 条，来自 347 篇官方 train 文章，各一半可答。本协议把原
  validation 改作纯拟合数据，因此没有保留验证集，也没有调参或选阈值。
- ANLI：V3 calibration 1,800 条（三轮 × 三个标签，每格 200 条）。V3 validation 900 条和 development 90 条不使用。

`prepare` 在拟合前核对训练池与评价集之间的样本 ID、文章或规范化 premise 组、规范化首字段文本（段落或 premise）和
规范化完整输入，S1 与 S2 之间也做同样的核对；全部交集为 0。

| 训练集 | 行数 | 文章 / premise 组 | 原角色 | 标签 |
|---|---:|---:|---|---|
| SQuAD 400 | 400 | 236 篇 | calibration 209，validation 191 | 可答 200，不可答 200 |
| SQuAD 1,600 | 1,600 | 341 篇 | calibration 801，validation 799 | 可答 800，不可答 800 |
| ANLI 400 | 400 | 376 组 | calibration 400 | entailment 134，neutral 133，contradiction 133 |
| ANLI 1,600 | 1,600 | 1,244 组 | calibration 1,600 | entailment 534，neutral 533，contradiction 533 |

选择按 `sha256("6998|cpu-matrix-v1|<task>|<sample_id>")` 排序，在各层内取前缀，所以 400 条嵌套在 1,600 条之中。
ANLI 按三轮 × 三标签共九层分配，余数按固定顺序给排在前面的层，标签只接近均衡。同一任务、同一预算的 TF-IDF 与
MiniLM 使用同一组有序训练行。四个集合的 ID 指纹与拟合前写好的独立 oracle 一致。

特征只读两个文本字段，SQuAD 为段落与问题，ANLI 为 premise 与 hypothesis。两族都把两个字段的向量 u、v 组合为
`L2([u, v, |u−v|, u∘v])`，没有拟合缩放或降维。

- TF-IDF 沿用 CLINC 配方的分词与加权选项。每个任务、每个预算只用该预算训练行的两个字段拟合词表和 IDF，TF-IDF400
  有自己的词表，不复用 1,600 的。词表大小为 SQuAD 45,162 与 137,705，ANLI 22,433 与 63,712。
- MiniLM 使用与 CLINC 基线相同的冻结 all-MiniLM-L6-v2（revision `1110a243…`）。每个字段的全部内容 token 依次切成
  至多 254 个的块；每块加 CLS/SEP 后，对有效 token（含 CLS/SEP）取未归一化均值，再按内容 token 数加权平均，
  最后仅对字段向量做一次 L2 归一化，不逐块归一化。没有截断，丢弃的 token
  为 0，块与块之间没有注意力连接。需要多块的 332 个唯一字段全部是 SQuAD 段落，最长 789 个内容 token、4 块；问题和
  hypothesis 都只需一块。只有一块的字段与发布者原 pooling 一致，烟测最大差异 1.17e-7。
- 逻辑回归固定为 `C=1`、L2、lbfgs、`tol=1e-4`、`max_iter=5000`、种子 6998、单线程。8 次拟合分别在 6 到 28 次迭代时
  收敛，没有触发收敛警告。

这些设置都在任何正式拟合之前写入协议。读到测试结果之后，特征、预算、正则和分块规则都没有改动。

## 3. 12 个新单元

准确率（%），括号内为正确数，标「新」的是本次补测的格。CLINC 列取自原 CLINC 基线报告，StartLux 两行取自
[直接矩阵报告](../direct-matrix-2026-11-11/RESULTS_ZH.md)，都保持原值。

| 配方 | CLINC main（600） | S1 test（2,000） | S2 holdout（4,000） | ANLI test（3,200） |
|---|---|---|---|---|
| TF-IDF + LR（400） | 73.83（443） | 52.90（1,058）新 | 54.15（2,166）新 | 34.25（1,096）新 |
| TF-IDF + LR（1,600） | 84.50（507） | 52.65（1,053）新 | 57.40（2,296）新 | 36.00（1,152）新 |
| MiniLM + LR（400） | 90.67（544） | 55.50（1,110）新 | 52.10（2,084）新 | 35.06（1,122）新 |
| MiniLM + LR（1,600） | 93.17（559） | 56.85（1,137）新 | 59.05（2,362）新 | 35.25（1,128）新 |
| StartLux-4B（参照） | 93.50（561） | 91.25（1,825） | 91.78（3,671） | 74.19（2,374） |
| StartLux-9B（参照） | 95.83（575） | 92.15（1,843） | 93.65（3,746） | 76.69（2,454） |

- 配方名里的 400 和 1,600 是各任务自己的标签预算。CLINC 列来自原 CLINC 分类器；SQuAD 与 ANLI 列来自本次另行拟合
  的字段对分类器，与 CLINC 分类器是不同的模型。
- S1 可答与不可答各 1,000 条，S2 各 2,000 条；ANLI 为 entailment 1,070、neutral 1,068、contradiction 1,062 条，
  最多的一类占 33.44%。
- S1 与 S2 用同一组 SQuAD 分类器。两个划分来源不同：S1 取自官方 dev 的 35 篇文章，S2 取自此前未用过的 57 篇 train
  文章，训练池同样来自 train 文章，但与两者都没有共享文章。
- 评价时按固定哈希读取 StartLux 的逐 ID 预测，重算的正确数为 S1 1,825 与 1,843、S2 3,671 与 3,746、ANLI 2,374 与
  2,454，与已验收值相同。12 个新单元的失败数都为 0。

macro-F1：

| 配方 | S1 | S2 | ANLI |
|---|---:|---:|---:|
| TF-IDF + LR（400） | 0.5230 | 0.5369 | 0.3397 |
| TF-IDF + LR（1,600） | 0.5265 | 0.5736 | 0.3599 |
| MiniLM + LR（400） | 0.5548 | 0.5191 | 0.3506 |
| MiniLM + LR（1,600） | 0.5684 | 0.5895 | 0.3525 |

TF-IDF400 在两个 SQuAD 划分上偏向预测可答（S1 为 1,224/2,000，S2 为 2,398/4,000），ANLI 上只预测了 814 次
contradiction。各标签的 precision、recall、F1 和混淆矩阵见
[evidence/independent-metrics.json](evidence/independent-metrics.json)。

## 4. 36 个预先列出的配对比较

配对准确率差（百分点）为前者减后者，方括号内是 95% 配对整群 bootstrap 区间：2,000 次重采样、种子 6998，S1 按
35 篇文章、S2 按 57 篇文章、ANLI 按 2,854 个规范化 premise 组抽样。点估计由正确数精确算出，写出全部小数位（三个
评价集的 n 为 2,000、4,000、3,200，差值都是有限小数）；区间端点取自 [comparisons.csv](comparisons.csv)，保留 2 位
小数。协议在拟合前列出这 36 个比较，配对 bootstrap 区间的家族没有扩展到其他配对。

### 4.1 CPU 减 StartLux（24 个）

| 比较 | S1 | S2 | ANLI |
|---|---|---|---|
| TF-IDF400 − StartLux-4B | −38.35 [−41.76, −34.57] | −37.625 [−40.86, −33.95] | −39.9375 [−42.06, −37.72] |
| TF-IDF1600 − StartLux-4B | −38.60 [−41.49, −35.51] | −34.375 [−37.91, −30.73] | −38.1875 [−40.23, −35.95] |
| MiniLM400 − StartLux-4B | −35.75 [−39.00, −32.01] | −39.675 [−44.24, −35.30] | −39.125 [−41.29, −36.81] |
| MiniLM1600 − StartLux-4B | −34.40 [−37.54, −30.79] | −32.725 [−36.78, −28.66] | −38.9375 [−41.08, −36.63] |
| TF-IDF400 − StartLux-9B | −39.25 [−42.94, −35.38] | −39.50 [−42.70, −35.78] | −42.4375 [−44.48, −40.23] |
| TF-IDF1600 − StartLux-9B | −39.50 [−42.51, −36.22] | −36.25 [−39.76, −32.60] | −40.6875 [−42.86, −38.59] |
| MiniLM400 − StartLux-9B | −36.65 [−40.09, −32.76] | −41.55 [−46.39, −37.05] | −41.625 [−43.84, −39.36] |
| MiniLM1600 − StartLux-9B | −35.30 [−38.51, −31.58] | −34.60 [−38.78, −30.46] | −41.4375 [−43.61, −39.15] |

24 个点估计在 −32.725 到 −42.4375 之间，区间全部低于 0；离 0 最近的上端是 S2 上 MiniLM1600 减 StartLux-4B 的
−28.66。

### 4.2 CPU 配方之间（12 个）

| 比较 | S1 | S2 | ANLI |
|---|---|---|---|
| MiniLM400 − TF-IDF400 | +2.60 [−0.76, 5.61] | −2.05 [−6.44, 1.83] | +0.8125 [−1.29, 2.88] |
| MiniLM1600 − TF-IDF1600 | +4.20 [1.32, 6.93] | +1.65 [−1.32, 4.53] | −0.75 [−2.86, 1.40] |
| TF-IDF1600 − TF-IDF400 | −0.25 [−2.27, 1.64] | +3.25 [0.47, 5.61] | +1.75 [−0.03, 3.45] |
| MiniLM1600 − MiniLM400 | +1.35 [−0.70, 3.18] | +6.95 [3.18, 10.70] | +0.1875 [−1.55, 1.82] |

前两行在同一预算下比较特征族，后两行在同一特征族内比较预算。

- S1 上 MiniLM1600 比 TF-IDF1600 高 4.20 个百分点，S2 上 1,600 标签比 400 标签高 3.25（TF-IDF）和 6.95（MiniLM），
  12 个区间中有这 3 个不含 0。
- ANLI 上 TF-IDF 的预算比较下端为 −0.03，包含 0。其余 8 个区间也包含 0。包含 0 的区间不表示两者相等，本研究没有做
  等效性检验。
- 同一组 SQuAD 分类器从 400 增加到 1,600 个标签后，S2 上的两个区间都高于 0，S1 上的两个区间都包含 0。本研究没有
  分离这一差别的原因。

## 5. ANLI 分轮准确率（诊断）

准确率（%），括号内为正确数。只作诊断，没有区间。

| 配方 | R1（1,000） | R2（1,000） | R3（1,200） |
|---|---|---|---|
| TF-IDF + LR（400） | 37.70（377） | 34.50（345） | 31.17（374） |
| TF-IDF + LR（1,600） | 37.60（376） | 36.30（363） | 34.42（413） |
| MiniLM + LR（400） | 34.20（342） | 36.10（361） | 34.92（419） |
| MiniLM + LR（1,600） | 35.70（357） | 35.20（352） | 34.92（419） |

## 6. 解读

- CLINC 上 MiniLM1600 答对 559/600，StartLux-4B 为 561/600。SQuAD 可答性与 ANLI 上，这四个固定配方比 StartLux-4B 和
  StartLux-9B 低 32.725 到 42.4375 个百分点，24 个区间都在 −28 以下。CLINC 上接近 StartLux 的结果没有延伸到这些用于
  可答性与推理判断的固定探针。
- 两个 SQuAD 划分类别均衡，四个配方为 52.10% 到 59.05%。ANLI 最多的一类占 33.44%，四个配方为 34.25% 到 36.00%，
  比总是预测这一类高 0.8125 到 2.5625 个百分点；这一差值不在 36 个比较之内，没有区间。
- 这里的探针是冻结 MiniLM 或 TF-IDF 字段对特征加逻辑回归，用 400 或 1,600 个任务标签训练，不调参，结论只覆盖这些
  配方。本研究没有评价微调编码器、cross-encoder、专门的 QA 或 NLI 模型，也没有做超参数搜索，这些结果不能用来推断
  其他 CPU 方法在可答性或推理任务上的表现。
- CPU 分类器用 400 或 1,600 个任务标签训练分类头，LLM 格是零样本推理，差距同时反映模型与训练条件。
- MiniLM 的分块池化让长段落的全部 token 进入特征，但块之间没有注意力连接。TF-IDF 字段对是面向任务改写的词汇基线，
  与 CLINC 的单句配方不逐字节相同。

## 7. 使用限制

- S1 已在 Study 1、S2 已在 Study 2、ANLI 已在 Study 3 和直接矩阵中评分。本次的隔离只覆盖这一次运行，全部分类器与
  预测在本次首次读取测试标签之前冻结。12 格是回顾性描述，不构成新的确认。
- 36 个区间以每个条件唯一的已拟合模型为条件，不含训练抽样或初始化的不确定性，也没有多重比较校正；即使所有条件
  之间没有差异，36 个中约 2 个也会因偶然排除 0。这些比较没有主终点地位。原 40 个 LLM 区间是另一个家族，保持不变。
- SQuAD 原 validation 在本协议中只用于拟合，本协议没有独立验证集。
- 这次只评价准确率，没有服务测量。批量耗时来自本机 Mac，不能与 L40S 上的服务延迟或 SLO goodput 相比；论文里的 CPU
  服务结论只适用于 CLINC。
- 比较对象是固定配方与发布的 LLM 检查点。三个数据集都公开，各模型的预训练暴露未知。

## 8. 证据与复算

| 文件 | 内容 |
|---|---|
| [matrix.csv](matrix.csv) | 12 格的配方、特征族、预算、评价集、所用拟合、n、正确数、准确率、macro-F1 与失败数 |
| [comparisons.csv](comparisons.csv) | 36 个配对区间，含整群单位与数量、两方各自独对和同对同错的题数 |
| [anli-per-round.csv](anli-per-round.csv) | 四个配方在 ANLI 三轮上的正确数 |
| [evidence/independent-metrics.json](evidence/independent-metrics.json) | 独立数值复算：只用标准库与 NumPy，不导入项目代码；核对训练集合、评价输入与 36,800 条概率和标签，重算 12 格指标与混淆矩阵、6 个 StartLux 参照和 36 个区间 |
| [evidence/metrics-execution.json](evidence/metrics-execution.json)、[evidence/metrics-negative-controls.json](evidence/metrics-negative-controls.json) | 复算的执行记录与两个负对照：在隔离副本中改动一个正确数或一个区间下界后，复算都在对应的数值比较处失败 |
| [evidence/parameter-replay.json](evidence/parameter-replay.json) | 独立参数重放：不导入项目代码或 sklearn，从训练文本重建 4 个训练专用 TF-IDF 词表、IDF 与字段向量（与保存值一致），再由保存的参数重算 8 个模型的全部 36,800 个概率向量，标签完全一致，最大差异 3.33e-16 |
| [evidence/input-acceptance.json](evidence/input-acceptance.json) | 拟合前的输入验收：25,287 项检查，训练选择与独立 oracle 一致，训练与评价之间的组和输入交集为 0，token 统计一致 |
| [evidence/internal-audit.json](evidence/internal-audit.json) | 实现自审：保存模型重放、独立 TF-IDF 分析器、8 个模型确定性重拟合（系数差异 0）、128 个字段的编码抽检（单块与多块各 64 个，最大差异 1.6e-7）与按 gold 重算 |
| [audit/recompute.py](audit/recompute.py)、[audit/replay_parameters.py](audit/replay_parameters.py)、[audit/README.md](audit/README.md) | 两个独立脚本及运行方法 |

Git 外的证据，路径相对外部证据根（见 [ARTIFACTS_ZH.md](../../docs/ARTIFACTS_ZH.md)）：

| 路径 | 内容 |
|---|---|
| `records/bundles/cpu-matrix-formal-20261112-89bf19f06b31.zip` | 正式结果包 |
| `records/bundles/direct-matrix-formal-20261112-045015-689c0b68f5cb.zip` | 评价输入、测试 gold 与 StartLux 参照预测的来源 |
| `records/audits/cpu-matrix-2026-11-11/expected-training.json` | 拟合前写好的独立训练选择 oracle（SHA-256 `f9da817a…`） |
| `results/aux-cpu-matrix-v1/` | 本机运行目录 |

复算不需要 GPU、模型或网络。数值复算读取 CPU 结果包、直接矩阵包、仓库内的协议和训练 oracle；参数重放读取运行目录
（或经哈希核验后解压的新目录），另需 SciPy。命令见 [audit/README.md](audit/README.md)，脚本与收据的哈希见
[AUDIT_MANIFEST.json](AUDIT_MANIFEST.json)。

## 9. 与论文和演示的关系

论文 Table 2 写入 12 个新值；CPU 组标题改为按任务的标签预算，标题上的 † 覆盖全部 16 个 CPU 格，图注写明 S1 与 S2
共用一个 SQuAD 分类器、未按本轮正式测试分数调节任何设置。20 个 LLM 值和 4 个 CLINC CPU 值不变。Methods 增加补齐协议一段，
RQ1 增加一段描述 12 格与 36 个区间，摘要与 findings 各加一句，Table 1 图注说明本次补齐对拟合数据的用法，Introduction
的 CPU 预测总数改为 44,200 条（7,400 + 36,800），Discussion、Limitations 与 Conclusion 把 CPU 服务结论限定在 CLINC，
附录 C 增加两个复算脚本的说明，结果包表增加本包一行。CPU Decision Lab 没有改动，也没有本次补齐的页面。
