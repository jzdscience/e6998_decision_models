# CPU 矩阵独立复核

正式包 SHA-256 `89bf19f06b31545246650467ce65acd1c3428364ae6a6e7f440d89739ce17d9a`，
54,211,276 字节、113 个 ZIP 成员。所有脚本和数值收据的哈希见上级 `AUDIT_MANIFEST.json`，正式验收见
[验收记录](../../../records/cpu-matrix-2026-11-11-acceptance.json)。原始包、文本、训练标签、特征及模型留在 Git 外。

`recompute.py` 只用标准库和 NumPy，不导入项目实现。它核对冻结文件和源码快照、训练选择、12 格的准确率／
macro-F1／混淆矩阵／ANLI 分轮结果、6 个 StartLux 参照及36个配对区间。原始测试 gold 仍来自已验收的直接矩阵包。

在仓库根执行，输出必须使用不存在的新文件：

```bash
EVIDENCE_ROOT=/Users/zhanj289/Desktop/COMS6998/project/solo-experiments-2026-10-30/decision-study
.venv-cheap-baselines/bin/python -I -B reports/cpu-matrix-2026-11-11/audit/recompute.py \
  --bundle "$EVIDENCE_ROOT/records/bundles/cpu-matrix-formal-20261112-89bf19f06b31.zip" \
  --matrix-bundle "$EVIDENCE_ROOT/records/bundles/direct-matrix-formal-20261112-045015-689c0b68f5cb.zip" \
  --protocol configs/cpu_matrix_protocol.json \
  --expected-protocol-sha256 5cec1a95ab196356ce3f4f280a55d01a0a0ddcc675dd4cf83700c4b331a5fe04 \
  --approved-freeze-sha256 9259708f4b97718d443b5fa678428c1a855586217e7a2287f95b725d43f032db \
  --training-oracle "$EVIDENCE_ROOT/records/audits/cpu-matrix-2026-11-11/expected-training.json" \
  --out /tmp/cpu-matrix-independent-new.json
```

`replay_parameters.py` 另外使用 SciPy，但不使用 sklearn／项目实现，不拟合模型也不读测试 gold。它从每个预算的
训练文本独立重建 TF-IDF 词表、IDF 和字段向量，再从保存的参数重放全部36,800条概率和标签。它接受正式运行目录，
或经 ZIP 成员路径、哈希检查后解压得到的新目录。对本机现存运行目录的命令为：

```bash
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
.venv-cheap-baselines/bin/python -I -B reports/cpu-matrix-2026-11-11/audit/replay_parameters.py \
  --run-dir "$EVIDENCE_ROOT/results/aux-cpu-matrix-v1" \
  --expected-freeze-hash cc23a5f023afbeb08b66e84afcebe43a2822fd59873c158ad66be66c8b338bb5 \
  --expected-freeze-sha256 9259708f4b97718d443b5fa678428c1a855586217e7a2287f95b725d43f032db \
  --output /tmp/cpu-matrix-parameter-replay-new.json
```

实际复算全通过。参数重放最大概率差 `3.33e-16`；两项数值负向检查分别把正确数2362改为2363、
把一个区间下界增加0.01，均在对应数值比较处退出1。原始包未被修改。

这是固定分类器条件下的回顾性质量分析，不是服务性能测试。旧的40个LLM区间和本轮36个CPU区间分开解释，
均无多重比较校正。重跑训练的入口见 [运行说明](../../../docs/RUN_CPU_MATRIX_ZH.md)。
