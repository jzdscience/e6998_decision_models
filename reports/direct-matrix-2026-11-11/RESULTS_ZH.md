# 直接准确率矩阵补全结果（direct-matrix-v1）

2026-11-11 验收。节点导出时间为 UTC 2026-11-12 04:50:15（本地 11/11）。协议见
[DIRECT_MATRIX_PROTOCOL_ZH.md](../../docs/DIRECT_MATRIX_PROTOCOL_ZH.md)，机器可读版本是
`configs/direct_matrix_protocol.json`（revision 1）。

论文 Table 2 把五个 LLM 放在四个评价集上，共 20 格。此前 12 格已有验收结果，这次在节点上补测其余 8 格，新采集
20,400 条测试预测；12 个历史单元的 28,600 条预测原样复用，矩阵合计 49,000 条。现在 Table 2 的 20 个 LLM 单元
都有验收结果，补齐这张表不再需要任何 GPU 运行。

## 1. 运行与验收

| 项目 | 记录 |
|---|---|
| 结果包 | `direct-matrix-formal-20261112-045015-689c0b68f5cb.zip`，11,144,379 字节，SHA-256 `689c0b68f5cb4fa094568ece96aea064e32de58aa8b78eea469db17a7e6875a2`；1,061 个 ZIP 成员，即 `bundle_manifest.json` 加上它列出的 1,060 个文件 |
| 存放 | 外部证据根的 `records/bundles/`，登记在 [BUNDLE_INDEX.json](../../records/BUNDLE_INDEX.json)；原始 ZIP 与 gold 留在 Git 外 |
| 节点源码 | commit `4b4e38ab9c040fe7eb02ae5075e87c595399d980`，运行前后保持不变 |
| 运行 | Slurm job 2667194，一张 L40S；5 次正式部署，每次都有停止记录 |
| 采集 | 8 个单元各用一次采集完成，20,400 条输入都在第一次请求时成功，终止错误 0 |
| 顺序（UTC） | 冻结 04:49:55，gold access 收据 04:50:12，评价 04:50:15，导出 04:50:15 |
| 验收 | 独立复算、完整性审计和冻结代码重放均为 PASS，验收记录为 [direct-matrix-formal-2026-11-11-acceptance.json](../../records/direct-matrix-formal-2026-11-11-acceptance.json) |

## 2. 20 格矩阵

准确率（%），括号内为正确数。标「新」的 8 格是这次补测的单元。

| 评价集（n） | Kev-4B | StartLux-4B | StartLux-9B | Qwen3.5-4B | Qwen3.5-9B |
|---|---|---|---|---|---|
| CLINC main test（600） | 77.50（465） | 93.50（561） | 95.83（575）新 | 88.00（528） | 93.00（558）新 |
| SQuAD 2.0 S1 test（2,000） | 81.35（1,627） | 91.25（1,825） | 92.15（1,843）新 | 86.00（1,720） | 86.65（1,733）新 |
| SQuAD 2.0 S2 holdout（4,000） | 80.55（3,222）新 | 91.78（3,671） | 93.65（3,746）新 | 85.95（3,438） | 87.60（3,504）新 |
| ANLI test（3,200） | 54.09（1,731）新 | 74.19（2,374） | 76.69（2,454） | 55.41（1,773） | 66.22（2,119） |

- 两个 SQuAD 行都是 SQuAD 2.0 可答性二分类。S1 是 Study 1 的测试集，取自官方 dev 的 35 篇文章；S2 是 Study 2 的
  holdout，取自此前未用过的 57 篇 train 文章。S1、S2 指研究划分，与 SQuAD 的版本号无关。
- 12 个历史单元来自 V1（三个 4B 模型的 CLINC 与 S1）、V2（StartLux-4B 与 Qwen3.5-4B 的 S2）、V3（StartLux-4B、
  Qwen3.5-4B 与 Qwen3.5-9B 的 ANLI）和 11/6 的规模对照（StartLux-9B × ANLI）。评价时由各研究自己的核验函数读取，
  正确数与协议固定的已验收值逐格相等，论文中的 12 个历史值不变。
- 论文 Table 2 用 † 标出 9 个回顾性 LLM 单元，即这 8 个新单元加上规模对照；它们采集之前，早先的研究已经评分过
  同一测试集。
- CLINC CPU 分类器（TF-IDF、MiniLM 加 LR）只在 CLINC 协议内训练和评价，SQuAD 与 ANLI 对它们不适用，Table 2 中
  记为 `--`。这些格在本矩阵范围之外，也没有补测计划。

## 3. 选取的描述性比较

配对准确率差（百分点）为前者减后者，方括号内是 95% 配对整群 bootstrap 区间：2,000 次重采样，种子 6998，CLINC
按单条输入、SQuAD 按文章、ANLI 按规范化 premise 抽样。点估计由正确数精确计算后保留 3 位小数，恰好落在进位中点的
两项（+10.8125、−1.3125）写出精确值。区间端点取自 [comparisons.csv](comparisons.csv)；比较方向与 CSV 相反时，
符号和上下界一起反转。全部 40 个区间都在该文件中。

| 比较 | CLINC | S1 | S2 | ANLI |
|---|---|---|---|---|
| StartLux-9B − StartLux-4B | +2.333 [1.000, 3.667] | +0.900 [0.051, 1.753] | +1.875 [1.204, 2.517] | +2.500 [1.336, 3.813] |
| Qwen3.5-9B − Qwen3.5-4B | +5.000 [2.833, 7.333] | +0.650 [−0.918, 2.217] | +1.650 [0.232, 2.950] | +10.8125 [9.099, 12.531] |
| StartLux-4B − Qwen3.5-9B | +0.500 [−1.333, 2.333] | +4.600 [2.840, 6.268] | +4.175 [3.086, 5.370] | +7.969 [6.204, 9.787] |
| StartLux-9B − Qwen3.5-9B | +2.833 [1.333, 4.500] | +5.500 [3.799, 7.133] | +6.050 [4.945, 7.224] | +10.469 [8.775, 12.291] |
| Kev-4B − Qwen3.5-4B | −10.500 [−13.667, −7.500] | −4.650 [−6.794, −2.625] | −5.400 [−7.766, −2.907] | −1.3125 [−2.947, 0.312] |
| Kev-4B − StartLux-4B | −16.000 [−19.000, −13.000] | −9.900 [−11.918, −7.855] | −11.225 [−13.310, −9.060] | −20.094 [−21.845, −18.397] |

- StartLux-9B 减 StartLux-4B 的四个差值为 +2.333、+0.900、+1.875、+2.500，S1 的区间下界 0.051 离 0 最近；
  四个评价集上，StartLux-9B 都是五个 LLM 中观测准确率最高的。ANLI 的差值和区间与 11/6 规模对照相同（论文写作
  2.50，1.34–3.81）。
- CLINC 的 450 条银行意图中，StartLux-9B 答对 429 条（95.33%），Qwen3.5-9B 答对 411 条（91.33%），对应的 4B
  模型为 413 条（91.78%）和 380 条（84.44%）。150 条 OOS 的召回，StartLux-9B 为 146 条，Qwen3.5-9B 为 147 条，
  三个 4B 模型都是 148 条。这些数取自 `evidence/independent-metrics.json` 的混淆矩阵。
- Qwen3.5-9B 在四个集上的点估计都高于 Qwen3.5-4B，S1 的区间包含 0。它在四个集上都低于 StartLux-4B；CLINC 上
  相差 0.500 个百分点，区间包含 0，本研究没有做等效性检验。
- Kev-4B 的四个准确率（77.50、81.35、80.55、54.09）都是五个 LLM 中最低的；ANLI 上它与 Qwen3.5-4B 的区间
  [−2.947, 0.312] 包含 0。

## 4. 使用限制

- 全部正式输入都属于早先研究已评分的测试集。8 个新单元只作描述，不能用来确认模型选择、路由收益或一般优越性。
- 40 个区间未做多重比较校正。即使模型之间没有差异，也预计约有 2 个区间会因偶然排除 0。矩阵没有主比较。
- 这次只测直接准确率，没有拟合、调参、校准、路由或服务测量。Study 1–3 的主比较、全部路由数字和服务数字都不变；
  串行采集的耗时不代表吞吐或 SLO 表现。
- 矩阵的 CLINC 区间按单条输入重采样，Study 1 在类别内分层重采样。论文 §5.1 引用的两个 Study 1 区间保留原值，
  矩阵对同一对比较给出的区间略有差别：CLINC 为 [3.500, 7.667]，Study 1 为 [3.67, 7.33]；S1 为 [3.561, 6.724]，
  Study 1 为 [3.59, 6.82]。
- 比较对象是发布的检查点、固定提示和接口，差异同时包含架构、训练数据和接口的影响；三个数据集都公开，预训练暴露
  未知。这些结果不支持架构或训练数据的因果解释，也不支持等效性结论。
- 完整性审计另记录三条限定：支持冻结早于评价这一顺序的是收据和记录时间，审计没有操作系统层面的文件访问记录；
  三份正式 vLLM 日志在全部请求被接受后的关闭阶段出现 `EngineDeadError`，之后的停止收据显示 GPU 已空；StartLux
  前端 health 报告 `prefix_cache=true`，引擎参数、日志和有效运行配置都是 false，以引擎配置为准。

## 5. 证据与复算

| 文件 | 内容 |
|---|---|
| [matrix.csv](matrix.csv) | 20 格的 n、正确数、准确率、失败数和来源（`historical_reference` 或 `new_retrospective`） |
| [comparisons.csv](comparisons.csv) | 40 个配对区间，含整群单位与数量、两模型各自独对的题数 |
| [evidence/independent-metrics.json](evidence/independent-metrics.json) | 独立复算收据：只用标准库和 NumPy，不导入 `decision_study`；重新解析 20,400 条原始回答，核对 816 个分片和 28,600 条历史行，含 20 个混淆矩阵 |
| [evidence/integrity-audit.json](evidence/integrity-audit.json) | 完整性审计：64,518 项断言，覆盖 ZIP 成员、8 个单元的行与时间、5 次部署的停止记录、allocation 与冻结顺序 |
| [evidence/frozen-code-audit.json](evidence/frozen-code-audit.json) | 生产审计 `decision_study.direct_matrix audit` 的重放结果；settings 绑定的协议哈希与源码哈希都与运行审计的 checkout 相同（commit `4b4e38a`） |
| [evidence/metrics-negative-controls.json](evidence/metrics-negative-controls.json) | 复算脚本的两个负对照 |
| [audit/recompute.py](audit/recompute.py)、[audit/README.md](audit/README.md) | CPU 复算脚本及运行方法 |

在本仓库中，复算只需另备原始 ZIP 和 NumPy；脚本同时读取仓库内的冻结协议 JSON，不需要 GPU、模型或网络。2026-11-11 在本机用 `.venv-lab`（Python 3.13.3、
NumPy 2.5.4）运行验收时的同一脚本，约 1 秒完成，输出的 `matrix.csv` 与 `comparisons.csv` 与本目录的版本逐字节
一致。

## 6. 与论文和演示的关系

论文 Table 2 写入了 8 个新值并加 † 标记，12 个历史 LLM 值和 4 行 CPU 值不变。RQ1 增加一段描述性比较，Methods
增加补全协议，Introduction 的预测总数改为 68,050 条 LLM 预测（47,650 + 20,400），Limitations 同步更新，附录的
结果包表增加本包一行。CPU Decision Lab 的页面仍覆盖 Study 1–3 与此前四项 follow-up，本矩阵只在论文和本报告中
呈现。
