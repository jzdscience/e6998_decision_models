# Study 4 text 路由器完整重拟合复现（2026-11-18）

11/18 回传的 embedding 补充包含 176 份冻结 MiniLM 成对向量，共 22,437 行、每行 1,536 维 float32。11/15 验收的精简包省略了这些数组，当时只能独立复算 front 分支的目标函数和梯度。本次在本机 CPU 上，用这些原始向量重新执行了全部 12 个配置的拟合、候选选择、阈值搜索和两个评价集的评分，并用一套不导入项目代码的实现逐项核对。最终运行 run-05 的状态为 `PASS_FULL_TEXT_REFIT_REPRODUCED`，28 个门禁共 1,472 项检查全部通过；改用证据根中的归档 ZIP 重跑（run-06），数值收据与 run-05 相同。紧凑数值收据为同目录 [refit-summary.json](refit-summary.json)。

## 输入身份

| 对象 | 核验结果 |
|---|---|
| 精简包 | 76,459,118 字节，SHA-256 `08d88006…9874`，1,457 个成员，1,455 个清单文件逐个匹配 |
| 补充包 | 三个分片拼接为 130,758,157 字节，SHA-256 `b1db9960…87d5`；355 个成员与清单及冻结哈希逐个一致 |
| 冻结记录 | `freeze.json` SHA-256 `a1b4d4e2…a967`，补充包与精简包中的副本相同 |
| 发布 helper | 从 Git `cb817901` 导出（SHA-256 `e1c7cf46…2786`），对字节相同的副本执行 `--verify-only --strict`，返回 `PASS_ARCHIVED_ONLY`、176 份数组，副本目录未新增文件 |
| 叠加目录 | 179 个重叠成员与精简包逐字节相同，新增的 176 份数组恰好是 `OMITTED_FEATURES.json` 声明的文件 |
| 数组 | 全部为 `<f4`、C 顺序、形状 `(行数, 1536)`、有限值；行范数与 1 的最大偏差 6.1e-9；receipt 中的 ID 顺序与采集输入和 prepared 样例一致 |
| 历史源码 | Git `41dfb75` 导出的 152 个文件与研究记录的源码哈希逐字节一致 |

历史子进程以 `-I -B` 启动，只允许从导出的固定源码导入项目模块。它首先在叠加目录上运行不带省略许可的 `verify_freeze`，因此包括 176 份数组在内的完整冻结清单第一次得到了核验。

## 两条复现路径

历史数值重放调用固定源码中的 `fit_suite`、`score_suite` 和 `evaluate_suite`，L-BFGS、L2 网格 `[1, 0.1, 0.01]`、梯度容差 1e-6、选择规则和阈值规则都沿用原实现。它覆盖 12 个配置、36 个候选对和 72 条序列化 head；其中 54 个是互不相同的拟合问题，local head 在两个 fallback 单元中各序列化一次。重放共用 13 秒，其中拟合 3.0 秒。

独立核对使用另写的 NumPy 代码。它用 softplus 形式重写平均二元交叉熵加斜率 L2/2 惩罚（截距不惩罚），用 tanh 形式计算 sigmoid，并以精确 Hessian 的阻尼 Newton 法从截距 logit 起点求解每个问题的最优点。精确配额、阈值搜索、计数和评价指标也各自重新实现。七维 front 特征直接从原始 4B 回答构造，再接上 1,536 维向量；标准化只用嵌套的 1,800/6,000/18,000 拟合子集计算。

两条路径的数值容差在任何叠加或比较之前已写入 `.validation/budget-return-2026-11-18/claude/tolerance-preregistration.json`（2026-11-18 08:15:11 UTC，文件 SHA-256 `e83266f6…add7`，容差规范化 SHA-256 `db43c035…`）。同目录 [tolerance-preregistration.json](tolerance-preregistration.json) 是保留原时间戳的逐字节副本，脚本运行时核对其中的容差与代码一致。离散决策一律要求完全相等。

## 环境

本机两条路径均为 Python 3.13.3、NumPy 2.3.5、Apple Accelerate BLAS/LAPACK，macOS 26.6.2 arm64，BLAS 线程数固定为 1。节点拟合使用同一 NumPy 版本，运行在 RHEL8 x86_64 的 `.venv-cheap-baselines` 中；回传包没有记录节点 BLAS。下文的跨平台数值差异与浮点运算和平台差异相符，具体来源没有单独定位。

## 历史重放与冻结记录

重放生成的 `models.json`、两份评分文件和评价结果与冻结文件都不逐字节相同。54 个问题的 L-BFGS 迭代次数与冻结记录完全一致（8 到 71 次）。系数最大绝对差在 front 分支为 1.3e-15，在 text 分支为 1.1e-12；L2 距离最大 8.6e-12，相当于强凸半径界的 2.4e-9。目标函数值相差不超过 1.1e-16。

所有离散结果与冻结记录相同，包括 36 条候选选择计数、12 个被选候选、12 条阈值决策（是否为空、转交数、净正确数），以及 7 个非空阈值对应的选择集转交集合。非空阈值的数值差不超过 1.4e-12。24 条评分向量（12 个配置 × 2 个评价集）中 text 分支最大差 9.2e-12，front 分支 1.2e-15，24 条的排序全部相同。精确配额转交集合（eligible-dev 173/1,737，train-holdout 180/1,800）和冻结阈值的运行时转交集合也逐一相同。运行时规则不做 10% 截断，`startlux9b/n18000/front` 在 eligible-dev 上仍转交 438/1,737。

预注册的重放与冻结之间的连续界由收敛条件推出，覆盖任意两个满足 1e-6 停止规则的迭代点，因此偏宽：系数半径界最大 5.8e-3，text 评分的逐元素界最大 0.11。实测差值比这些界小八到九个数量级，这部分证据主要来自实测差值和全部离散决策的逐一相等。

用重放评分调用 `evaluate_suite`，所有报告指标和两组 bootstrap 区间都与已验收结果相同；只有 `frozen_scores_sha256` 不同，因为评分不是逐位相同。主要比较 eligible-dev、qwen9b、n=18,000 的 text 减 front 仍为 +0.921 个百分点，95% 区间 [−0.114, 1.882]。

| 配置 | 选中 L2 | 选择集正确数（L2=1 / 0.1 / 0.01） | 冻结阈值 | 选择集转交 / 净增 | eligible-dev 阈值转交 |
|---|---:|---|---:|---:|---:|
| qwen9b/n1800/front | 1 | 825 / 820 / 819 | 空 | 0 / 0 | 0 |
| qwen9b/n1800/text | 0.1 | 819 / 827 / 825 | 0.258033 | 11 / 1 | 11 |
| qwen9b/n6000/front | 1 | 825 / 812 / 811 | 空 | 0 / 0 | 0 |
| qwen9b/n6000/text | 0.1 | 821 / 823 / 821 | 空 | 0 / 0 | 0 |
| qwen9b/n18000/front | 1 | 823 / 822 / 815 | 空 | 0 / 0 | 0 |
| qwen9b/n18000/text | 0.01 | 821 / 822 / 825 | 0.100886 | 32 / 1 | 64 |
| startlux9b/n1800/front | 0.01 | 828 / 828 / 830 | 0.079454 | 14 / 2 | 38 |
| startlux9b/n1800/text | 0.1 | 824 / 827 / 826 | 空 | 0 / 0 | 0 |
| startlux9b/n6000/front | 0.01 | 828 / 829 / 831 | 0.036051 | 66 / 4 | 250 |
| startlux9b/n6000/text | 1 | 831 / 831 / 831 | 0.026571 | 87 / 3 | 107 |
| startlux9b/n18000/front | 0.01 | 828 / 829 / 833 | 0.027109 | 87 / 5 | 438 |
| startlux9b/n18000/text | 0.01 | 829 / 830 / 832 | 0.098801 | 87 / 4 | 156 |

`startlux9b/n6000/text` 的三个候选在选择集上都答对 831 题，按固定规则取较大的 L2=1。

## 独立核对

在冻结系数和重放系数处，独立代码重算的目标函数与记录值相差不超过 1.7e-16，标准化均值和尺度相差不超过 2.8e-17。54 个问题在冻结系数处的梯度无穷范数最大为 9.88e-7，低于协议容差 1e-6。72 条 head 记录的类型、样本数、正例数和 L2 与拟合子集一致，重复序列化的 local head 两份完全相同。

Newton 求解在全部 54 个问题上收敛，最多 9 次迭代，梯度无穷范数不超过 1e-10。各问题 Hessian 最小特征值在 0.0051 到 0.137 之间。强凸界的前提也在数据上检查。每个问题中，冻结系数和重放系数处的训练 logit 相对 Newton 点的最大位移为 0.0013，小于 log 2；p(1−p) 的对数对 logit 的导数绝对值不超过 1，所以两点之间线段上的 Hessian 不小于 Newton 点 Hessian 的一半，以 λ_min/2 为强凸常数的系数界和目标函数界因此严格成立。冻结系数到这一最优点的 L2 距离最大为 4.0e-4，最多占该半径界的 40%；这与 L-BFGS 按 1e-6 梯度容差提前停止的预期一致。Newton 最优点只用于认证系数，没有用来产生新的选择或评价结果。

用冻结 head 独立重算，36 条候选选择计数、12 个被选候选和 12 次阈值搜索全部复现。选择规则取选择集正确数最大者，平局取较大 L2。阈值只考虑正 gain，选择集转交不超过 90 题，严格改进才更新，因此平局保留较少转交。冻结系数重算的评价分数与保存分数相差不超过 1.2e-15。评价 gold 只在重放评分写出之后读取；用重放评分独立重数两个评价集全部 24 个单元的配额与阈值指标，以及 text 减 front 的差值，均与已验收结果相等。

## 突变检查

18 个相互隔离的内存突变全部被对应门禁拒绝：数组翻转一个字节、receipt 中交换两个行 ID、float64 数组、Fortran 顺序数组、不安全的成员路径、补充包覆盖不同字节、text 系数加 1e-3、一个拟合标签翻转、选择计数加 1、冻结阈值加 1e-6、改动被选候选、保存分数加 1e-8、删除重放半径条目、把半径条目放到错误键名下、重放阈值加 0.5、一个重放分数加 0.5、把最低的重放分数移入转交集合、报告的正确数加 1。后三个重放突变的幅度对应上文偏宽的收敛界，能改变转交决策的较小扰动由掩码门禁拒绝。`tests/test_reproduce_learnability_refit.py` 另用合成数据检查 NPY 解析、路径安全、叠加规则、配额平局、阈值搜索与暴力枚举一致、梯度有限差分、Newton 认证和缺少前提时的退出码 2，以及半径条目缺失和 logit 位移超过 log 2 时的拒绝，共 42 项通过。

## 运行记录

正式通过前的运行发现了脚本自身的问题，输出都保留在 `.validation/budget-return-2026-11-18/learnability-refit/`，修正过程没有改动任何预注册容差。

1. run-01 在写 JSON 时停止。重放与冻结系数之间的半径按错误的键名查找，回退成无穷大，严格的 JSON 写出拒绝了这个值。键名随后修正。
2. run-02 中有 4 个单元的选择集阈值掩码不一致。冻结阈值等于历史代码算出的某个 gain，独立代码对同一题的 gain 相差 1 到 2 个 ulp（不超过 2.2e-16），截断点上的这一题因此进出不定，两边的转交数和净增始终相同。门禁改为让每一方用自己的阈值规则从同一组 gain 选出的截断值做掩码，掩码仍要求完全相等；run-03 中该门禁 7 项检查全部通过。
3. run-02 和 run-03 中，独立 Newton 在 `text/n1800/L2=0.1/startlux9b` 上停在浮点下限。梯度已到 2.4e-10，但预期下降量 2.8e-18 低于目标值约 0.16 的分辨率，Armijo 只能接受几乎为零的步长。求解器改为在这种情况下仅当完整 Newton 步缩小梯度时才接受；该问题随后在 6 次迭代内收敛。
4. run-04 全部门禁通过。Root 复核指出，缺失的半径仍会退回只保留舍入下限，强凸界也缺少线段曲率检查，并要求在 Git 中保留预注册副本。
5. run-05 加入半径条目缺失或非有限即失败的门禁、log 2 位移检查和 5 个新突变，是最终结果，耗时 33 秒。run-06 用证据根中的归档补充 ZIP 和精简包重跑，数值收据与 run-05 相同，只有输入来源字段不同。

## 范围与限制

这项检查说明，用回传的原始向量和冻结配方可以重现 text 路由器的冻结拟合、选择、阈值、评分和全部报告指标，跨平台数值差异在 1e-12 量级且不改变任何决策。向量本身只按冻结哈希核验，从 MiniLM 权重重新生成 embedding 不在本次范围内。历史重放与独立核对共享输入和配方定义，独立代码不共享项目源码。评价结果此前都已看过，本次没有改变模型选择或研究协议，也不构成新的科学结论。这是离线 CPU 复算，不涉及服务、延迟或 SLO。论文、demo 和状态文档未改。

## 复现与文件位置

在仓库根目录运行（需要 Git 历史中的 `41dfb75` 与 `cb817901`，以及带 NumPy 的 Python）。`--supplement-dir` 可以是回传的分片目录（含 manifest 与 capture receipt，此时会重跑发布 helper），也可以是证据根中归档的拼接 ZIP：

```bash
.venv-cheap-baselines/bin/python -I -B scripts/reproduce_learnability_refit.py \
  --evidence-root /path/to/decision-study-evidence-root \
  --supplement-dir /path/to/decision-study-evidence-root/records/bundles/learnability-embeddings-20261118-b1db99604470.zip \
  --preregistration reports/learnability-refit-2026-11-18/tolerance-preregistration.json \
  --output /path/to/new-output-directory
```

精简包默认取 `EVIDENCE_ROOT/records/bundles/anli-learnability-complete-20261115-08d88006855a.zip`，也可用 `--bundle-zip` 指定。返回码 0 表示全部门禁通过，1 表示证据或复现失败，2 表示缺少前提。输出目录必须是新的；脚本只读取原始 ZIP 和补充包，下载的原件保持不变。

完整产物在 Git 之外。最终运行位于 `.validation/budget-return-2026-11-18/learnability-refit/run-05/`：`inputs/`（补充包字节副本与拼接 ZIP）、`released-helper/`（helper 输出）、`overlay/`（精简包加 176 份数组）、`historical-replay/`（重放的模型、评分、结果、环境与日志）、`per-head.json`、`per-score-vector.json`、`independent-newton-coefficients.npz`、`summary.json` 与 `receipt.json`。归档 ZIP 重跑在同级 `run-06-archived-zip/`，run-01 到 run-04 作为诊断保留。Root 已把补充 ZIP 归档到证据根的 `records/bundles/learnability-embeddings-20261118-b1db99604470.zip`。Git 中只保留本报告、[refit-summary.json](refit-summary.json)、[tolerance-preregistration.json](tolerance-preregistration.json)、脚本和测试。
