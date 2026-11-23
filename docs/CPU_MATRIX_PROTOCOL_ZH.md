# SQuAD 与 ANLI 的 CPU 基线补齐协议

2026-11-11，实验 ID `cpu-matrix-v1`，revision 1。机器可读协议为
[cpu_matrix_protocol.json](../configs/cpu_matrix_protocol.json)，审阅状态以其中的 `status` 字段为准；
实现位于 `decision_study/cpu_matrix/`，运行步骤见 [RUN_CPU_MATRIX_ZH.md](RUN_CPU_MATRIX_ZH.md)。

Ju 于 11/11 授权补齐论文 Table 2 中 CPU 行在 SQuAD 2.0 S1 test、S2 holdout 和 ANLI test 上的 12 个空格。
原 CLINC-only 协议没有评价这些格，本协议另行定义训练池、特征与评分，属于回顾性扩展。已有 4 个 CLINC
CPU 格、20 个 LLM 格以及全部路由和服务结果保持原值。

## 范围

| 配方 | 特征 | 训练标签 | S1 test | S2 holdout | ANLI test |
|---|---|---:|---:|---:|---:|
| `tfidf400` | word unigram/bigram TF-IDF 字段对 | 400 | 2,000 | 4,000 | 3,200 |
| `tfidf1600` | 同上 | 1,600 | 2,000 | 4,000 | 3,200 |
| `minilm400` | 冻结 all-MiniLM-L6-v2 字段对 | 400 | 2,000 | 4,000 | 3,200 |
| `minilm1600` | 同上 | 1,600 | 2,000 | 4,000 | 3,200 |

每个配方在 SQuAD 上拟合一次，同一个分类器同时给 S1 和 S2 打分；在 ANLI 上另拟合一次。合计 8 次拟合、
12 个格、36,800 条新预测。不拟合 CLINC，不新增路由政策、服务负载或 SLO 测量。

## 训练池与预算

SQuAD 训练池取 V2 prepared 中原 calibration 1,000 条和原 validation 1,000 条（各为 500 可答、500 不可答），
共 2,000 条，来自 347 篇官方 train 文章。本协议把原 validation 改作纯拟合数据，不再承担验证、调参或阈值
选择，也不宣称存在独立验证集。

ANLI 训练池只取 V3 prepared 的 calibration 1,800 条（R1/R2/R3 × 三个标签，每格 200 条，1,352 个归一化
premise 组）。V3 准备时已排除与任一官方 test 共享归一化 premise 或输入的训练行，并按原规则处理重复和
标签冲突；本池继承这些规则。V3 validation 900 条和 development 90 条不使用。

两个池的标签都来自固定 SHA 的 `data/fit_gold.json`。选择规则如下。

- 每行排序键为 `sha256("6998|cpu-matrix-v1|<task>|<sample_id>")` 的十六进制摘要，并以 `sample_id` 打破平局。
- 分层顺序：SQuAD 为 answerable、unanswerable；ANLI 为 R1、R2、R3 依次乘 entailment、neutral、contradiction。
- 配额：`base, remainder = divmod(预算, 层数)`，排在前面的 `remainder` 层各多取 1 条。
- 每层取排序后的前缀，所以 400 条精确包含于 1,600 条之中；最终训练顺序按 `sample_id` 升序。
- 同一任务、同一预算的 TF-IDF 与 MiniLM 使用完全相同的有序训练行。

| 任务 | 预算 400 每层 | 预算 1,600 每层 |
|---|---|---|
| SQuAD | 200, 200 | 800, 800 |
| ANLI | 45, 45, 45, 45, 44, 44, 44, 44, 44 | 178, 178, 178, 178, 178, 178, 178, 177, 177 |

四个入选集合的 sorted-ID 指纹写入协议，并与独立审计 oracle 的结果一致。11/11 用真实数据运行 `prepare`
（只读训练标签）得到：SQuAD 1,600 条中来自原 calibration 801 条、原 validation 799 条；ANLI 400 条按标签为
134/133/133、按轮次为 135/133/132，层间配额仍为上表。ANLI 的轻微不平衡需在结果中说明。

## 评价输入、gold 与 LLM 参照

评价输入取已验收直接矩阵正式包（SHA-256 `689c0b68f5cb…`，11,144,379 字节，归档于外部证据根
`records/bundles/direct-matrix-formal-20261112-045015-689c0b68f5cb.zip`）中的 `data/formal/squad1.jsonl`、
`squad2.jsonl`、`anli.jsonl`。协议固定每个成员的 SHA、行数、组数（35 篇、57 篇、2,854 个 premise 组）和
直接矩阵协议中的 ID/整行指纹。S2 与 ANLI 两份输入还与 V2/V3 prepared 中的 holdout 行逐字典比较。

`prepare` 在拟合前核验训练池与评价集之间的样本 ID、文章或 premise 组、归一化首字段文本、归一化完整输入
四项交集，S1 与 S2 之间也核验文章和段落。任何一项非零都停止运行，不删行补救。归一化为 NFKC、casefold、
空白折叠。11/11 真实数据的四组交集全部为 0。

gold 只在 `evaluate` 阶段读取，来源为同一 ZIP 中的 `sealed/squad1-gold.json`、`sealed/squad2-gold.json`、
`sealed/anli-gold.json`，其逐 ID 子集指纹沿用直接矩阵协议的固定值。StartLux-4B 与 StartLux-9B 在三个集上的
逐 ID 预测（4 个历史参照格加 2 个 11/11 新采集格）按协议固定的 compact 哈希读取，评价时重算的正确数必须
等于已验收值：S1 为 1,825 与 1,843，S2 为 3,671 与 3,746，ANLI 为 2,374 与 2,454。

## 两个文本字段

SQuAD 状态的格式为 `Passage:\n` + 段落 + `\n\nQuestion:\n` + 问题，ANLI 为 `Premise:\n` + premise +
`\n\nHypothesis:\n` + hypothesis。解析要求前缀完全匹配、分隔符恰好出现一次、两个字段去空白后非空、拼回
后与原状态逐字相同，并用解析出的字段重算 `context_hash` 或 `premise_hash` 与 `input_hash`。字段 A 为段落
或 premise，字段 B 为问题或 hypothesis。特征只接收这两个字段，instructions、criteria、标签、ID、文章、
轮次和来源字段都不进入特征。

## 特征

TF-IDF 沿用 CLINC 配方的选项（word、unigram/bigram、小写、`(?u)\b\w\w+\b`、min_df 1、无上限、平滑 IDF、
L2 行归一化）。每个任务和预算各拟合一次词表与 IDF，文档为该预算训练行的字段 A 与字段 B，共 2N 篇；
TF-IDF400 只用自己的 400 行，不复用 1,600 的词表或 IDF。两个字段分别用同一词表变换，矩阵保持稀疏。
字段内没有词表词时向量为零，计数后保留。

MiniLM 使用 CLINC 基线固定的 all-MiniLM-L6-v2（revision `1110a243…`，8 个文件的 SHA 与大小沿用
`clinc-cheap-v1`），ONNX CPU、单线程、batch 32。每个唯一字段文本按以下方式编码一次。

1. 关闭截断和 padding，用 `add_special_tokens=false` 取全部内容 token；同时核对带特殊 token 的编码恰为
   `[CLS](101) + 内容 + [SEP](102)`，PAD 为 0。空文本或零内容 token 直接失败。
2. 把内容 token 切成连续、不重叠、每段至多 254 个的块，每块输入 `[CLS] + 块 + [SEP]`，最长 256。不限块数，
   不截断，不做解码再分词，并断言各块拼接等于原序列。
3. 每块取含 CLS/SEP 的 attention-mask 均值，块均值不归一化；按各块内容 token 数加权平均，再做一次 L2 归一化，
   以 float32 保存。
4. 只有一块的字段与原发布者 pooling（mask 均值后 L2）一致，差异仅来自浮点误差。

这一聚合规则和 `max_iter=5000` 由 root 在任何正式拟合前确定，取代任务说明中的临时写法（先归一化块向量、
`max_iter=1000`）。11/11 真实 preflight 覆盖 20,736 个唯一字段、1,112,210 个内容 token、21,083 个块；
332 个唯一字段需要多块，全部来自 SQuAD，最长 789 个内容 token、4 块；ANLI 最长 212 个内容 token，只需
一块；丢弃 token 数为 0。这些数字与独立 token 审计一致，并作为 preflight 期望值写入协议。

两族特征都用同一个字段对描述子：设字段 A 向量为 u、字段 B 向量为 v，描述子为
`L2([u, v, |u−v|, u∘v])`。TF-IDF 版本保持稀疏，全零行保持为零并计数；MiniLM 版本为 1,536 维。描述子在
float64 中计算，不拟合任何缩放或降维。冻结编码只算一次，由全部 MiniLM 配方、预算和任务共享，成本单独记录。

## 分类器

逻辑回归固定为 `C=1`、L2（`l1_ratio=0`）、`lbfgs`、`tol=1e-4`、`max_iter=5000`、有截距、无类权重、
`random_state=6998`，单线程。出现 `ConvergenceWarning` 或迭代数达到上限即阻断，保留产物，不在任何评分后
调整迭代或正则。

SQuAD 为二分类，sklearn 只保存一行系数，`classes_[1]` 的概率为 sigmoid，`classes_[0]` 为其补数。ANLI 为
三类 softmax，sklearn 类顺序为 contradiction、entailment、neutral。保存的概率一律转换为协议标签顺序
（SQuAD：answerable、unanswerable；ANLI：entailment、neutral、contradiction），并检查有限、位于 [0, 1]、
和与 1 相差不超过 1e-9；平局取协议顺序中靠前的标签。系数、截距、词表、IDF 和特征矩阵均以 JSON 或
`allow_pickle=False` 的 `.npy` 保存，可不经 sklearn 重放全部概率。

## 评分与 36 个比较

12 个格各报告 accuracy（正确数除以固定分母）、macro-F1、各标签 precision/recall/F1（无定义时记 0）与混淆
矩阵；ANLI 另报 R1/R2/R3 的 accuracy，只作诊断。

区间沿用 `direct_matrix/stats.py` 的配对 cluster bootstrap：2,000 次、seed 6998、按排序后的组键重采样、
每次计算合并后的逐题加权差值，取 2.5% 与 97.5% 分位。组为 S1 的 35 篇文章、S2 的 57 篇文章、ANLI 的
2,854 个归一化 premise。协议预先列出 36 个比较，不扩展到其他配对。

| 家族 | 个数 | 内容 |
|---|---:|---|
| CPU 减 LLM | 24 | 4 个 CPU 配方分别减 StartLux-4B 与 StartLux-9B，三个评价集 |
| 同预算特征 | 6 | MiniLM400 减 TF-IDF400、MiniLM1600 减 TF-IDF1600，三个评价集 |
| 同特征预算 | 6 | TF-IDF1600 减 TF-IDF400、MiniLM1600 减 MiniLM400，三个评价集 |

这些区间以每个条件唯一的已拟合模型为条件，不含训练抽样或初始化的不确定性，也不做多重比较校正；36 个中
约 2 个会因偶然排除 0。它们都没有主终点地位，不支持等价性或显著性胜者结论；原 40 个 LLM 区间是另一个
家族，保持不变。

## 生命周期与证据

| 阶段 | 内容 | 读取 gold |
|---|---|---|
| `prepare` | 固定 SHA 的输入、字段解析、选择、泄漏审计、写 `prepared/` | 否 |
| `preflight` | 模型与 tokenizer 身份、全部唯一字段的 token/块统计、手写文本编码烟测 | 否 |
| `encode` | 一次共享 MiniLM 编码，写 `features/` | 否 |
| `fit` | 8 个分类器、36,800 条预测、保存产物重放核对，写 `fit/` 后写 `freeze.json` | 否 |
| `evaluate` | 核验 freeze 与全部产物哈希，写 `evaluation-access.json`，读取 gold，评分 | 是 |
| `audit` | 产物重放、独立 TF-IDF 分析器、确定性重拟合、编码抽检、按 gold 重算并与评价逐项比较 | 是 |
| `bundle` | 导出 ZIP，含逐成员哈希清单与经哈希核验的冻结源码 `code/` | 否 |

每个阶段先写入私有暂存目录，成功后再改名为正式目录；失败时暂存目录改名为 `<阶段>.failed-<时间>-<pid>`
并附 `_FAILED.json`。完成的阶段再次运行只做核验，不改写任何字节。输出目录持有 OS 级独占锁。各阶段开始时
核对协议文件、源码文件哈希、Python/平台/包版本和模型身份，与 `prepare` 记录不同即停止。

`freeze.json` 记录 `prepared/`、`preflight/`、`features/`、`fit/` 中每个文件的 SHA-256。`evaluate` 先重算这些
哈希，再写访问收据，然后才首次读取 gold。访问收据已存在而评价未完成时，命令停止并保留现场，因为本次运行
可能已经读过测试标签。

## 解释边界

三个评价集都已在先前研究中评分（S1 于 Study 1，S2 于 Study 2，ANLI 于 Study 3 和直接矩阵）。本协议的隔离
只覆盖这一次运行：全部分类器和预测在本次首次读取测试标签之前冻结。CPU 分类器使用 400 或 1,600 条任务标签
训练，LLM 格为零样本推理，二者的训练条件不同。MiniLM 的分块之间没有注意力连接，是按内容长度加权的块
池化。TF-IDF 字段对是面向任务改写的词汇基线，与 CLINC 单句配方不逐字节相同。计时只是批量 CPU 预处理、
编码、拟合与预测时间，不涉及 HTTP 延迟、SLO 或服务容量。若这一固定探针表现较弱，结论仅适用于该配方，
对其他 CPU 方法的推理或可答性能力没有推论。

## 依据

本机审计材料位于 Git 忽略的 `.validation/cpu-matrix-2026-11-11/`：`data-audit/DESIGN.md` 与
`data-inventory.json`（数据源、交集与解析检查），`method-review/MethodReview.md`（方法审阅与 root 决定），
`method-review/token-inventory.json`（独立 token 统计），`independent/expected-training.json`（独立选择
oracle），以及 `claude/`（实现交接、真实 prepare/preflight 收据和突变检查日志）。
