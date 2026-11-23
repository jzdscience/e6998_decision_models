# 重跑直接准确率矩阵的独立复算

`recompute.py` 只用 Python 标准库和 NumPy。它直接读取原始结果包 ZIP，不导入 `decision_study`，不运行模型，不需要
GPU 或网络，只向 `--output-dir` 写文件。检查都是 `assert` 语句，用 `python -O` 运行会跳过这些检查，所以运行时
不要加 `-O`。原始 ZIP（内含密封的 gold 子集）留在 Git 外，取得方式见 [ARTIFACTS_ZH.md](../../../docs/ARTIFACTS_ZH.md)。

## 检查内容

1. ZIP 的 SHA-256 必须等于 `--expected-bundle-sha256`，默认值就是验收包
   `689c0b68f5cb4fa094568ece96aea064e32de58aa8b78eea469db17a7e6875a2`；`--protocol` 指向的协议文件，其字节
   SHA-256 必须是冻结值 `655aa727dba7650c52a1c77e23d5f611a37f2835ef50d672068fb3e1d7f08d98`。
2. ZIP 成员名不重复；每个评价集的正式输入 sample ID 唯一；包内 `sealed/<评价集>-gold.json` 的指纹等于协议固定值，
   并且恰好覆盖全部输入。
3. 逐个核对 8 个新单元的 816 个预测分片的行数和 SHA-256，再从原始回答独立解析 20,400 条预测（Qwen3.5-9B 检查
   受约束 JSON 的 label 与 `finish_reason`，Kev-4B 与 StartLux-9B 检查概率分布与 argmax），解析结果必须与记录的
   预测相同。
4. 包内 12 个历史单元的 28,600 条参考行，哈希必须等于协议固定值，重算的正确数必须等于协议中的已验收正确数。
5. 重算 20 格准确率和 40 个配对整群 bootstrap 区间（2,000 次，种子 6998，`numpy.random.default_rng`），与包内
   `evaluation.json` 比较。计数逐项相等，点估计和区间端点的绝对误差小于 1e-14。

任何一项失败，脚本以 `AssertionError` 退出，退出码非零。

## 运行

在源码仓库根执行，因为 `--protocol` 的默认值 `configs/direct_matrix_protocol.json` 是相对当前目录的路径。输出写入
一个新目录；脚本会创建它，目录已存在时直接覆盖其中的同名文件。

```bash
export EVIDENCE_ROOT=/path/to/decision-study-evidence-root   # 含 records/bundles/
OUT=$(mktemp -d)/direct-matrix-replay
.venv-lab/bin/python -I reports/direct-matrix-2026-11-11/audit/recompute.py \
  --bundle "$EVIDENCE_ROOT/records/bundles/direct-matrix-formal-20261112-045015-689c0b68f5cb.zip" \
  --output-dir "$OUT"
cmp "$OUT/matrix.csv" reports/direct-matrix-2026-11-11/matrix.csv
cmp "$OUT/comparisons.csv" reports/direct-matrix-2026-11-11/comparisons.csv
```

标准输出是一份不含矩阵、区间和混淆矩阵的摘要，第一项为 `"status": "PASS"`；两条 `cmp` 没有输出即表示一致。
输出目录中有 `independent-metrics.json`、`matrix.csv` 和 `comparisons.csv`。`independent-metrics.json` 记录运行
时间 `reviewed_at`，每次运行的字节都会不同，所以只逐字节比较两个 CSV。

2026-11-11 在 Ju 的 Mac 上用 `.venv-lab`（Python 3.13.3、NumPy 2.5.4）和上面的参数运行，脚本 SHA-256 为
`6b1e50c61d68c6eedb30b4bebff6c228954958daf3f6cebd4a10521d71001d28`（与验收时运行的副本相同），用时约 0.8 秒，
结果为 PASS，两个 CSV 与本目录的版本逐字节一致。其他装有 NumPy 的 Python 环境没有试过。区间端点依赖
`numpy.random.default_rng(6998)` 的抽样序列，换用其他 NumPy 版本后如果端点不符，先核对 NumPy 版本。

## 负对照

[../evidence/metrics-negative-controls.json](../evidence/metrics-negative-controls.json) 记录了验收时的两个负对照：
把 `evaluation.json` 中 `startlux9b-clinc` 的正确数加 1，或把 `clinc:kev4b-minus-startlux4b` 的区间下界改动
0.01，再用 `--expected-bundle-sha256` 指向改过的包运行。两次都在预期的比较处以退出码 1 失败，原包保持不变。

## 与生产审计的关系

协议第 11 节的 `python -m decision_study.direct_matrix audit` 调用生产代码自己的评分和统计函数，需要在与节点相同
commit（`4b4e38a`）的 checkout 中运行，结果见 [../evidence/frozen-code-audit.json](../evidence/frozen-code-audit.json)。
`recompute.py` 用另一套实现重算同样的 20 格和 40 个区间，两项都是 PASS。完整性审计的结果见
[../evidence/integrity-audit.json](../evidence/integrity-audit.json)。
