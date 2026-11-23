# 实验结果入口

V1–V3 共 44,450 条正式模型预测，11/6 的 StartLux9B 规模对照另有 3,200 条，11/11 的直接准确率矩阵补全
新增 20,400 条，11/15 的 ANLI 可学习互补性研究新增 67,311 条，合计 **135,361 条正式模型预测记录**。
记录跨模型及数据角色，不能作为独立评价样本量；预检另计。
CLINC 两批 CPU 分类器预测 7,400 条与 11/11 的 SQuAD/ANLI CPU 基线补齐新增的 36,800 条另计，合计 44,200 条。
服务测量的 469,804 次请求、9B 服务研究的 162,801 次 offered 请求以及本轮预算服务的 269,195 次 offered 请求也另计；服务请求重复已评分的输入，不增加独立
质量样本。下面是已验收的报告，保留原内容与
SHA 清单；原始预测、审计脚本和大包位于 [外部证据目录](../docs/ARTIFACTS_ZH.md)。

| 证据 | 范围 | 主要结论 |
|---|---|---|
| [在线预算服务研究](budget-serving-2026-11-18/RESULTS_ZH.md) | 5条件×4负载×3轮，60单元、269,195次offer；1,737条已见输入 | 10%硬预算始终受控；40/s时预算级联及时正确29.11/s，直接4B28.91/s、9B29.63/s；80/s时直接4B55.86/s，其余条件中位0.27–0.46/s（500ms） |
| [Study4完整text重拟合复现](learnability-refit-2026-11-18/RESULTS_ZH.md) | 176数组、22,437行；12配置、36候选对 | 所有选择、转交集合与评价指标重现，最大评分差9.2e-12；补齐训练数值复现，无新增模型预测 |
| [V1 质量](formal-2026-11-02/RESULTS_ZH.md) | 15,950 条预测；CLINC 与 SQuAD 可答性 | StartLux 主测试分别为 93.50% 和 91.25%；级联收益有限 |
| [V1 性能](benchmark-2026-11-02/BENCHMARK_ZH.md) | 60 个测量单元、60,200 次请求 | 含双模型驻留和并发 8 的实际测量 |
| [V2](v2-complete-2026-11-03/RESULTS_ZH.md) | 10,800 条预测；4,000 题 holdout；36 个性能单元 | gain−confidence −0.225pp，95% CI [−0.908,+0.478]pp |
| [V3](v3-complete-2026-11-03/RESULTS_ZH.md) | 17,700 条预测；3,200 题 ANLI holdout | positive_gain9B−confidence9B +0.594pp，95% CI [−0.528,+1.674]pp |
| [CLINC 轻量基线](light-baseline-2026-11-04/RESULTS_ZH.md) | 400 个训练标签；另计 1,850 条 CPU 分类器预测 | TF-IDF＋LR main 73.83%、banking 66.00%；回顾性对照，独立重放通过 |
| [CLINC 完整预算与 MiniLM](cheap-baselines-2026-11-04/RESULTS_ZH.md) | TF-IDF1600、MiniLM400/1600；另计 5,550 条 CPU 预测 | MiniLM1600 main93.17%，银行95.11%、OOS recall87.33%；主测试接近StartLux，mixed排名不同 |
| [CPU/GPU 服务测量](followups-2026-11-06/RESULTS_ZH.md) | 4 个直接服务 × 5/25/100 请求/秒 × 5 轮；60 单元、469,804 次请求 | 100 请求/秒时及时且正确输出 MiniLM1600 93.43/秒，StartLux4B 0.46/秒；StartLux4B 约每秒完成 65 个、Qwen4B 约 47 个 |
| [StartLux9B 规模对照](followups-2026-11-06/RESULTS_ZH.md#startlux9b-规模对照) | 3,200 题 ANLI test，回顾性 | 76.69%，比 StartLux4B +2.50pp，95% CI [1.34, 3.81]pp |
| [9B 服务研究](upgrade-9b-serving-2026-11-09/RESULTS_ZH.md) | StartLux4B（0.40）、StartLux9B（0.50）、4B→Qwen9B 级联（0.40 + 0.50）× 10/20/40/80 请求/秒 × 3 轮；36 单元、162,801 次 offers，ANLI test，回顾性 | 四档负载下直接 9B 的中位正确 goodput 都高于冻结级联；80 请求/秒时直接 4B 最高（500 ms 下 38.26/秒）。99% 及时规则在 500 ms 下的通过点：4B {10, 40}、9B {10, 20}、级联无 |
| [直接准确率矩阵补全](direct-matrix-2026-11-11/RESULTS_ZH.md) | 论文 Table 2 此前未测的 8 个 LLM 单元，20,400 条测试预测；复用 12 个历史单元的 28,600 条，20 格共 49,000 条；回顾性 | StartLux9B 在四个评价集上的观测准确率都最高，比 StartLux4B 高 0.900 到 2.500pp；40 个配对区间为描述性、未校正 |
| [SQuAD/ANLI CPU 基线补齐](cpu-matrix-2026-11-11/RESULTS_ZH.md) | 论文 Table 2 中 CPU 行的 12 个新格：4 个配方 × S1、S2、ANLI，每个任务 400 或 1,600 个标签，8 次拟合（SQuAD 同一分类器评价两个划分）、36,800 条测试预测；本机 Mac CPU，回顾性 | 两个 SQuAD 划分 52.10–59.05%，ANLI 34.25–36.00%，比 StartLux4B/9B 低 32.725 到 42.4375pp，24 个区间都不含 0；配方之间的 12 个区间中 3 个不含 0；36 个区间为描述性、未校正 |
| [ANLI 可学习互补性](learnability-2026-11-15/RESULTS_ZH.md) | 67,311条正式预测；1.8k/6k/18k拟合、两个后级、两类特征；1,737 eligible-dev与1,800 train holdout | 预定text−front +0.921pp，95% CI [−0.114,+1.882]pp；text71.91%仍低于直接4B72.71%。冻结阈值可转交25.22%，不等于离线10%配额 |

后续两项实验报告的几处表述以 [11/8 勘误](followups-2026-11-06/ERRATA_2026-11-08_ZH.md) 为准（低负载 SLO、CPU 用量、启动时间、显存单位、标签变化的原因）；原报告保持验收时的字节。

V2/V3 的两个主比较区间均跨零，未确认各自主方法改善。11/15新增研究的预定主区间也跨零；不能据此宣称等效或排除有实际意义的收益。V3 positive_gain 冻结为零转交，与直接
StartLux 一致；实验仍完整采集了后级预测。V3 本身只做了 Qwen9B 的顺序质量实验；11/9 的 9B 服务研究
另外测量了 StartLux4B 与 Qwen9B 同卡驻留的级联，结果见上表“9B 服务研究”行，V3 的原报告保持原样。

V1 的完整分析指标（含全部 selective-risk 区间）另存为
[formal-2026-11-02/analysis/metrics.json](formal-2026-11-02/analysis/metrics.json)，与 V1 原始结果包内的
`analysis/metrics.json` 逐字节一致（SHA-256 `a6922bee…`），是论文 Table 3 的数据来源。

## 仓库内可以直接浏览的图表

- [ANLI 可学习互补性学习曲线](learnability-2026-11-15/learning_curve.png)、[固定结果 JSON](learnability-2026-11-15/results.json)。
- [V1 质量图](formal-2026-11-02/figures/clinc_accuracy_complementarity.png)、
  [SQuAD 路由图](formal-2026-11-02/figures/squad_routing.png)。
- [V1 吞吐](benchmark-2026-11-02/figures/throughput.png)、
  [性能汇总 CSV](benchmark-2026-11-02/summary.csv)。
- [V2 主比较](v2-complete-2026-11-03/primary_difference.png)、
  [V2 SLO goodput](v2-complete-2026-11-03/slo_goodput.png)。
- [V3 准确率](v3-complete-2026-11-03/accuracy.png)、
  [V3 预算与主比较](v3-complete-2026-11-03/routing_budget_and_primary.png)。
- [服务测量](followups-2026-11-06/figures/service_correct_goodput.png)、
  [StartLux9B 规模对照](followups-2026-11-06/figures/size_control_accuracy.png)。
- [9B 服务研究的正确 goodput（500/1,000 ms）](upgrade-9b-serving-2026-11-09/figures/correct_goodput.png)、
  [36 单元 CSV](upgrade-9b-serving-2026-11-09/evidence/metrics/cells.csv)、
  [汇总 CSV](upgrade-9b-serving-2026-11-09/summary.csv)。
- [直接准确率矩阵 20 格 CSV](direct-matrix-2026-11-11/matrix.csv)、
  [40 个配对区间 CSV](direct-matrix-2026-11-11/comparisons.csv)。
- [预算服务的及时正确回答（500/1,000 ms）](budget-serving-2026-11-18/fig_goodput.png)、
  [容量图](budget-serving-2026-11-18/fig_capacity.png)、[60 单元 CSV](budget-serving-2026-11-18/cells.csv)、
  [汇总 CSV](budget-serving-2026-11-18/summary.csv)、[逐轮差 CSV](budget-serving-2026-11-18/paired.csv)。
- [CPU 基线补齐 12 格 CSV](cpu-matrix-2026-11-11/matrix.csv)、
  [36 个配对区间 CSV](cpu-matrix-2026-11-11/comparisons.csv)、
  [ANLI 分轮 CSV](cpu-matrix-2026-11-11/anli-per-round.csv)。

历史报告里指向 `results/`、`.validation/` 和原始 ZIP 的链接需要额外取得 artifact；
本入口没有把它们当作 clone 自带文件。原始报告的 SHA 清单保持不变，当前复制清单见
[仓库整合记录](../records/repo-adoption-2026-11-03.json)。

CPU Decision Lab 已整合 V1–V3、follow-up、ANLI learnability、Budget serving 和 Direct accuracy 页，启动见 [LAB_CURRENT_ZH.md](../docs/LAB_CURRENT_ZH.md)。
Direct accuracy 展示 11/11 两项矩阵补全的全部 36 个单元，保留各数据集原分母。
V2/V3 便携包保存在 `decision-lab-2026-11-04/`，follow-up 便携包在 `decision-lab-followups-2026-11-10/`，
原 V1 回放包保持不变。

11/15 的 ANLI 可学习互补性研究已进入论文 PDF 和 Lab；新增便携包为 `decision-lab-learnability-2026-11-15/`。
原报告、原始结果及科学验收记录保持原字节；新的整合验收见 [整合记录](../records/learnability-integration-2026-11-15-acceptance.json)。

11/18 的预算服务研究和 Study 4 完整重拟合状态已进入论文 PDF（Table 10、Figure 7）和 Lab：预算服务在 Budget serving 页，
重拟合状态卡在 ANLI learnability 页。新增便携包为
`decision-lab-budget-serving-2026-11-18/`，`python -m decision_study.lab check` 会从本目录已跟踪、由验收记录固定 SHA 的文件逐字节重建它。
两份新报告、原始结果及验收记录保持原字节。
