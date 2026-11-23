# 运行 SQuAD/ANLI CPU 基线补齐

协议见 [CPU_MATRIX_PROTOCOL_ZH.md](CPU_MATRIX_PROTOCOL_ZH.md)。全部在本机 Mac CPU 上运行，不需要 GPU、公司
allocation 或网络下载，也不安装依赖。正式运行由 root 审阅并批准源码与协议身份后进行。

## 运行前

| 项目 | 位置 |
|---|---|
| 源码 | `/Users/zhanj289/Desktop/COMS6998/project/repo`，运行期间不切换分支、不改源码 |
| Python | 现有 `.venv-cheap-baselines`，24 个包的版本须与 `configs/cheap_baseline_requirements.txt` 一致 |
| MiniLM | 仓库内忽略目录 `.validation/cheap-baselines-2026-11-04/model`，8 个固定文件 |
| V2/V3 prepared | 外部证据根 `results/solo-v2-prepared`、`results/solo-v3-prepared`，只读 `data/` |
| 直接矩阵正式包 | 外部证据根 `records/bundles/direct-matrix-formal-20261112-045015-689c0b68f5cb.zip` |
| 输出 | 新目录，建议外部证据根 `results/aux-cpu-matrix-v1`；运行前不存在 |

输出目录不能位于源码、任一输入或模型目录之内，也不能包含它们；检查同时比较字面路径和解析符号链接后的
路径。请使用新建的空目录；代码不检查目录中原有的无关文件，它们会被一并导出。Desktop 顶层的
`direct_matrix_bundle (1).zip` 与归档包字节相同，正式运行仍用 `records/bundles/` 下的归档路径。

先在源码根确认协议哈希与测试：

```bash
cd /Users/zhanj289/Desktop/COMS6998/project/repo
shasum -a 256 configs/cpu_matrix_protocol.json
.venv-cheap-baselines/bin/python -m pytest -q tests/test_cpu_matrix_units.py \
  tests/test_cpu_matrix_lifecycle.py tests/test_cpu_matrix_real_smoke.py
```

协议哈希应等于 root 批准的值。若 root 要在运行前修改协议（例如 `status`），必须在 `prepare` 之前完成；
`prepare` 之后协议文件的任何字节变化都会使后续阶段停止。

## 第一段：到冻结为止

```bash
REPO=/Users/zhanj289/Desktop/COMS6998/project/repo
EVIDENCE=/Users/zhanj289/Desktop/COMS6998/project/materials/artifacts/decision-study
OUT="$EVIDENCE/results/aux-cpu-matrix-v1"
cd "$REPO"
caffeinate -i bash scripts/run_cpu_matrix.sh run --output-dir "$OUT" \
  --v2-dir "$EVIDENCE/results/solo-v2-prepared" \
  --v3-dir "$EVIDENCE/results/solo-v3-prepared" \
  --matrix-bundle "$EVIDENCE/records/bundles/direct-matrix-formal-20261112-045015-689c0b68f5cb.zip" \
  --model-dir "$REPO/.validation/cheap-baselines-2026-11-04/model" \
  --stop-after fit | tee .validation/cpu-matrix-2026-11-11/formal-run-to-freeze.json
```

入口脚本固定使用 `.venv-cheap-baselines` 的解释器，并把 OMP/BLAS/tokenizer 线程设为 1；`caffeinate -i`
防止 Mac 中途休眠。命令依次运行 `prepare`、`preflight`、`encode`、`fit`，完成后打印 JSON 摘要。

| 阶段 | 正常结果 | 本机耗时估计 |
|---|---|---|
| `prepare` | `COMPLETE`；四个入选指纹等于协议；四组泄漏交集全为 0 | 约 1 秒 |
| `preflight` | 唯一字段 20,736、块 21,083、多块字段 332、最长 789 token/4 块；手写烟测差异 ≤1e-5 | 数秒 |
| `encode` | 特征矩阵 `[20736, 384]`，块数 21,083 | 1–2 分钟 |
| `fit` | `FROZEN`；8 个分类器、36,800 条预测、重放差异 ≤1e-12 | 数分钟以内 |

编码时间按手写文本实测的每个模型 token 0.05–0.08 毫秒外推（共 1,154,376 个模型 token，含 CLS/SEP），
实测结果以 `features/run.json` 为准。这一段不读取任何测试标签。

## 审阅关口

第一段结束后把 `freeze.json` 的 SHA-256 交给 root：

```bash
shasum -a 256 "$OUT/freeze.json"
bash scripts/run_cpu_matrix.sh status --output-dir "$OUT"
```

root 可在此时独立核对训练集合、特征与冻结清单。`status` 只列出各阶段是否存在，不做核验。

## 第二段：评价、自审与导出

root 批准后执行：

```bash
bash scripts/run_cpu_matrix.sh evaluate --output-dir "$OUT"
bash scripts/run_cpu_matrix.sh audit --output-dir "$OUT"
bash scripts/run_cpu_matrix.sh bundle --output-dir "$OUT"
```

`evaluate` 先重算全部冻结产物的哈希，写 `evaluation-access.json`，再从正式包读取 gold，写
`evaluation/evaluation.json`（12 格、6 个 StartLux 参照格、36 个区间）。`audit` 用保存的系数和特征重放全部
概率，用独立分析器重建 TF-IDF，确定性地重新拟合 8 个分类器，重新编码 128 个字段抽检，再按 gold 重算评价
并逐项比较。`bundle` 写出 `$OUT/exports/cpu_matrix_bundle.zip`，其中有逐成员哈希清单和经哈希核验的冻结
源码 `code/`。gold 不进入该包，仍以固定 SHA 的直接矩阵包为准。

也可以用不带 `--stop-after` 的同一条 `run` 命令完成第二段；已完成的阶段只会被核验。

## 输出内容

| 路径 | 内容 |
|---|---|
| `prepared/` | 协议副本、训练行（含训练标签）、评价输入（无标签）、manifest、run.json |
| `preflight/` | token/块统计、烟测摘要 |
| `features/` | `minilm-fields.npy`（float32）与逐文本 token/块清单 |
| `fit/<任务>-<配方>/` | `model.json`、系数与截距 `.npy`、预测 JSONL、计时；TF-IDF 另有词表、IDF 和字段矩阵 |
| `freeze.json` | 四个阶段目录中每个文件的 SHA-256 与身份信息 |
| `evaluation-access.json`、`evaluation/` | 首次读取 gold 的收据与评价结果 |
| `audit/`、`exports/` | 自审报告与导出包 |

每个阶段目录内的 `manifest.json` 是确定性内容，`run.json` 与 `timing.json` 记录时间、Git 状态和 BLAS 信息。
整个输出目录不进入 Git。

## 出错时

- 某阶段失败时，暂存目录被改名为 `<阶段>.failed-<时间>-<pid>`，内含 `_FAILED.json`。保留它，查明原因后
  重跑同一命令；已完成阶段只核验，失败阶段在新的暂存目录中重做。拟合是确定性的，收敛失败会重复出现，
  这时需要修订协议并换新的输出目录。
- `evaluation-access.json` 已存在而 `evaluation/` 不存在时，命令会停止，因为本次运行可能已读过测试标签。
  保留整个目录并报告，不删除收据重跑。
- 报 `locked by another command` 表示另一条命令正在使用该目录，等待它结束。
- 报源码、协议、环境或编码器身份变化时，说明 `prepare` 之后有文件变动。恢复到记录中的同一字节后可以继续；
  需要保留新改动时，换新的输出目录重新运行。
- 冻结后不要在 Finder 中打开阶段目录。Finder 写入的 `.DS_Store` 会改变冻结清单，`evaluate` 会报告
  `Frozen evidence changed` 并列出该文件；确认差异只有这个 Finder 元数据文件后，记录情况并移除它。
- 不删除 `freeze.json`、访问收据、锁文件或 `*.failed-*` 目录来强行重跑。

## 复核已完成的运行

对已完成的输出目录重复任何阶段命令，都只做核验并返回 `VERIFIED_EXISTING`，不改写字节。自审细节在
`audit/audit.json`：重放与独立 TF-IDF 的最大差异、重拟合的系数差异、编码抽检差异和重算结果。root 的独立
审计脚本位于 `.validation/cpu-matrix-2026-11-11/independent/`，不导入本实现。

## 测试

```bash
.venv-cheap-baselines/bin/python -m pytest -q tests/test_cpu_matrix_units.py \
  tests/test_cpu_matrix_lifecycle.py tests/test_cpu_matrix_real_smoke.py
.venv-lab/bin/python -B -m pytest -q -p no:cacheprovider
```

第一条在含 scikit-learn/ONNX Runtime 的环境中运行全部新测试；生命周期测试用人工数据驱动真实 CLI，只替换
tokenizer、ONNX 会话和模型身份这一边界。缺少 `.validation/cheap-baselines-2026-11-04/model` 时真实模型烟测
会跳过。第二条是仓库常规测试，在没有机器学习依赖的 `.venv-lab` 中这些新测试会跳过。`-B` 沿用运行时恢复测试的
约定：`test_recover_node_runtime.py` 的演练会从临时 clone 中导入脚本，允许写字节码时 clone 里会多出被忽略的
`__pycache__`，该测试的 `git status --ignored` 检查随之失败。
