# ANLI 可学习互补性：CPU 复算

11/18更新：176份embedding补充包已回传，全部text-head拟合、选择、阈值与指标的重放已通过。新增完整训练复现入口为 [scripts/reproduce_learnability_refit.py](../scripts/reproduce_learnability_refit.py)，归档ZIP运行命令及容差记录见[重拟合报告](../reports/learnability-refit-2026-11-18/RESULTS_ZH.md#复现与文件位置)。下方原有入口继续负责精简包中的预测、冻结分数和统计审计。

本入口重新运行已验收回传的固定源码审计。它不调用模型、不启动 GPU、不重新选择方法，也不改写旧结果。

## 一条命令

先按[复现指南](REPRODUCIBILITY.md)恢复外部源码历史包，再在仓库根目录运行：

```bash
bash scripts/reproduce_cpu.sh --strict --only audits-learnability
```

默认使用 `.venv-lab/bin/python`（或 `DECISION_PYTHON` 指定的 Python），需要 NumPy 和 Git。外部证据根不在默认位置时：

```bash
EVIDENCE_ROOT='/path/to/evidence root' \
  bash scripts/reproduce_cpu.sh --strict --only audits-learnability
```

证据根的相对布局见 [ARTIFACTS_ZH.md](ARTIFACTS_ZH.md)。必须包含：

```text
records/bundles/anli-learnability-complete-20261115-08d88006855a.zip
```

ZIP 为 76,459,118 字节，SHA-256 为
`08d88006855aef956bac8722293e24f333afd6cb4249f400dd9393cdf9649874`。
本地 Git 历史还必须含已发布提交 `41dfb7547698691634fa0e5a4b8f87824436fc8f`。
新公共仓库从新根提交开始，须用 `scripts/restore_audit_history.py` 导入该对象；普通clone本身不携带旧对象。
审计脚本会报告前提缺失，不自动联网获取源码。

可单独运行适配器，并指定一个尚不存在的输出目录：

```bash
.venv-lab/bin/python -I -B scripts/audit_learnability_return.py \
  --evidence-root '/path/to/evidence root' \
  --output '/path/to/new audit output'
```

返回码 0 表示通过，2 表示缺少前提，1 表示证据或审计失败。总复现脚本在非 strict 模式将缺少前提记为 SKIP；
`--strict` 将任何选中步骤的跳过记为失败。错误 ZIP、修改后的已验收摘要或失败审计在两种模式下都失败。

## 实际检查

1. 核对固定 ZIP 的大小与 SHA，安全解包并核对 1,455 个 manifest 文件；另处理清单自身和 omitted 清单。
2. 从 Git 导出固定提交的源码，在执行前与包内已绑定的 152 文件身份逐字节核对。
3. 用 `python -I -B` 和明确的源码路径运行审计，检查导入位置，避免当前 editable install 或 `PYTHONPATH` 抢先绑定。
4. 固定审计重解析原始回答，校验冻结／评价收据，并从保存的预测与冻结路由分数重新计算全部报告指标和两组 bootstrap。
5. 同时要求进程成功和 JSON 中 `PASS_PACKAGED_EVIDENCE`；结果必须与 SHA 固定的已验收官方收据及结果 JSON 一致。

临时源码与解压树在结束时清理。控制台给出本次输出目录，其中保留 `official-audit.json`、`official-audit.stderr` 和
`receipt.json`。回传 ZIP、仓库内报告和旧冻结文件保持不变。

## 范围限制

精简包省略了 **176 份 embedding 数组**。这个入口复算保存的预测、分数及统计，不是从文本向量重新求解全部 text-head 训练。
原始独立验收还做过官方 ANLI 输入／gold 核对、front 系数的目标／梯度检查和独立统计实现复算；这些已有检查的完整说明见
[结果报告](../reports/learnability-2026-11-15/RESULTS_ZH.md)与[原审计说明](../reports/learnability-2026-11-15/audit/README.md)。

仍应保留节点的 `results/aux-anli-learnability-v1-r2/collection/embeddings/`，完整文本分支重现需要原矩阵或按冻结实现和环境重建后核验。
本机审计不证明当前节点 GPU 状态，也不是在线负载／SLO 测量。

若只想看离线 demo，无需这个原始包；运行 `bash scripts/run_lab.sh`。`python -m decision_study.lab check` 检查便携展示证据，
与这里的原始包复算是不同范围。
