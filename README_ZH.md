# Decision Study（中文说明）

研究何时直接使用 decision model、何时转交给生成式模型值得其质量与服务成本。
V1、V2、V3 三轮共 44,450 条正式模型预测；后续的 StartLux9B 规模对照另有 3,200 条，直接准确率矩阵
补全新增 20,400 条；11/15 的 ANLI 可学习互补性研究再新增 67,311 条，LLM 正式预测记录合计 135,361 条。
这些记录不等于独立输入数。CLINC 轻量基线有 7,400 条 CPU 分类器预测，SQuAD/ANLI 的 CPU 基线补齐
新增 36,800 条，CPU 预测合计 44,200 条。CPU/GPU 服务测量有 469,804 次请求，9B 服务研究有 162,801 次 offered
请求，11/18 的预算服务研究有 269,195 次 offered 请求。服务请求重复使用已评分的输入，和预测条数分开计。以上均已验收。
English overview: [README.md](README.md)。

- 第一次打开先看[入门指南](docs/START_HERE_ZH.md)，里面有阅读顺序、演示启动命令和讲稿入口
- [复现指南](docs/REPRODUCIBILITY.md)（英文）：论文 Code and data availability 段指向的逐步说明，含固定模型版本、种子和全部已验收结果包；课程源码标识为 `course-submission-2026-11-22`
- [在线预算服务研究结果](reports/budget-serving-2026-11-18/RESULTS_ZH.md)与 [Study 4 完整 text 重拟合](reports/learnability-refit-2026-11-18/RESULTS_ZH.md)（11/18 验收）
- [当前进度与下一步](docs/CURRENT_STATE.md)、[实验与排障日志](docs/EXPERIMENT_LOG.md)
- [文档索引](docs/README.md)、[常见故障](docs/TROUBLESHOOTING.md)
- [结果与图表](reports/README.md)
- [数据、环境与结果包的取得方式](docs/ARTIFACTS_ZH.md)
- [源码仓库和服务器协作](docs/REPO_MANAGEMENT_ZH.md)、[node 首次配置与 Git 更新命令](docs/NODE_GIT_ZH.md)
- [CPU Decision Lab](docs/LAB_CURRENT_ZH.md)（V1–V3、follow-up、可学习互补性、预算服务与完整直接准确率表，运行 `bash scripts/run_lab.sh`）
- [直接准确率矩阵补全的结果](reports/direct-matrix-2026-11-11/RESULTS_ZH.md)（11/11 验收），以及[协议](docs/DIRECT_MATRIX_PROTOCOL_ZH.md)与[节点运行说明](docs/RUN_DIRECT_MATRIX_ZH.md)
- [SQuAD/ANLI CPU 基线补齐的结果](reports/cpu-matrix-2026-11-11/RESULTS_ZH.md)（11/11 验收），以及[协议](docs/CPU_MATRIX_PROTOCOL_ZH.md)与[本机运行说明](docs/RUN_CPU_MATRIX_ZH.md)

| 阶段 | 任务与内容 | 状态 |
|---|---|---|
| 在线预算服务 | Study 4 的 StartLux4B→StartLux9B 级联（看过结果后选定）；直接4B、直接9B、阈值、10%预算、随机共五个部署，10/20/40/80 请求/秒，各3轮；1,737 条已见 eligible-dev；60 单元、269,195 次 offer | 已验收（11/18），已整合论文与演示；回顾性服务对比，[报告](reports/budget-serving-2026-11-18/RESULTS_ZH.md) |
| Study 4 完整重拟合 | 用 11/18 补回的 176 份 embedding 重拟合全部 12 个配置 | 已验收（11/18）；全部选择、转交集合与指标重现，[报告](reports/learnability-refit-2026-11-18/RESULTS_ZH.md) |
| ANLI 可学习互补性 | 1.8k/6k/18k 拟合标签、两个后级、两类特征；1,737 eligible-dev 与 1,800 train-source holdout；67,311 条预测 | 已验收（11/15），已整合论文与演示；[报告](reports/learnability-2026-11-15/RESULTS_ZH.md) |
| V1 | CLINC / SQuAD 可答性，Kev4B / StartLux4B / Qwen4B，校准、级联与性能 | 已验收 |
| V2 | 新 SQuAD holdout，gain / confidence / class-conditional 与开放到达测量 | 已验收 |
| V3 | ANLI，StartLux4B 前级、Qwen4B / Qwen9B 后级 | 已验收；顺序质量实验 |
| CLINC 轻量基线 | TF-IDF / MiniLM 加 LR，400 与 1,600 个 CLINC 训练标签 | 已验收；回顾性对照 |
| 服务测量 | MiniLM400/1600（CPU）、StartLux4B、Qwen4B，5/25/100 请求/秒，500 ms SLO | 已验收 |
| 规模对照 | StartLux9B 在 V3 的 ANLI test 上直接预测 | 已验收；回顾性对照 |
| 9B 服务研究 | StartLux4B（0.40）、StartLux9B（0.50）、4B→Qwen9B 级联（0.40 + 0.50），ANLI，10/20/40/80 请求/秒，500/1,000 ms SLO | 已验收（11/10）；回顾性，[报告](reports/upgrade-9b-serving-2026-11-09/RESULTS_ZH.md) |
| 直接准确率矩阵补全 | 论文 Table 2 此前未测的 8 格：StartLux9B 与 Qwen9B × CLINC 和两个 SQuAD 划分，Kev4B × S2 holdout 与 ANLI；20,400 条测试预测，复用 12 个已验收单元 | 已验收（11/11）；回顾性，8/8 单元完成，LLM 行不再需要 GPU 运行；[报告](reports/direct-matrix-2026-11-11/RESULTS_ZH.md) |
| CPU 基线补齐 | 论文 Table 2 中 CPU 行在 SQuAD S1、S2 与 ANLI 上的 12 格：TF-IDF / 冻结 MiniLM 字段对特征加 LR，每个任务 400 与 1,600 个标签；8 次拟合（SQuAD 同一分类器评价两个划分）、36,800 条测试预测，本机 Mac CPU | 已验收（11/11）；回顾性，12/12 单元完成；[报告](reports/cpu-matrix-2026-11-11/RESULTS_ZH.md) |

V2/V3 的预定主比较均未显示统计上的改善。V3 positive_gain 选择零转交，与直接 StartLux
相同；实验仍采集了完整后级预测。9B 服务研究中，直接 9B 在四档已测负载下的中位正确 goodput 都高于
冻结级联，80 请求/秒时直接 4B 最高；三种部署的显存份额不同，结论限于这组固定部署。矩阵补全后，StartLux9B
在四个评价集上的观测准确率都最高，比 StartLux4B 高 0.90 到 2.50 个百分点；40 个配对区间只作描述，未做多重比较
校正。CPU 基线补齐后，四个固定配方在两个 SQuAD 划分上为 52.10% 到 59.05%，在 ANLI 上为 34.25% 到 36.00%，比
StartLux4B 与 StartLux9B 低 32.7 到 42.4 个百分点，24 个区间都不含 0；CLINC 上 MiniLM1600 接近 StartLux 的结果
没有延伸到这些固定探针，也不能推到微调编码器或专门的 QA/NLI 模型。各项结论及限制见原始结果报告和课程报告。

Study 4 的预定 text−front 比较为 +0.921pp，95% CI [−0.114,+1.882]pp；text 路由 71.91%，
仍低于直接 4B 的 72.71%。区间跨零，也未排除 1pp 改善。离线精确 10% 配额与冻结阈值分开：
另一个 StartLux-9B/front 配置在 eligible-dev 的阈值转交率达到 25.22%，不能称为在线 10% 上限。

11/18 的预算服务研究把这个配置放到实时服务里：在线账本让 StartLux9B 调用保持在每个 offer 0.099–0.100 次，
同一阈值不设上限时约四分之一的接纳请求会调用 9B。20–40 请求/秒时，预算级联每轮都比直接 4B 每秒多 0.11–0.29 个
500 ms 内的正确回答，仍低于直接 9B；80 请求/秒时直接 4B 为每秒 55.86 个，所有调用 9B 的部署都低于 0.5，客户端
16 个 worker 和 64 个在途上限也一起起作用。候选是在看过结果后选定的，三轮只报告中位数、范围和逐轮差，不构造区间。

## 本地环境与复现

课程源码版本为 `course-submission-2026-11-22`。本机活动仓库在
`/Users/zhanj289/Desktop/COMS6998/project/repo`；论文、PPT、课程材料与讨论记录位于相邻的
`materials/`，不纳入Git。技术说明、实验结果、制图源码和demo证据随repo发布。
目录划分见 [WORKSPACE_LAYOUT.md](docs/WORKSPACE_LAYOUT.md)。

```bash
git clone --branch course-submission-2026-11-22 https://github.com/jzdscience/e6998_decision_models.git
cd e6998_decision_models
python3 -m venv .venv-lab
.venv-lab/bin/python -m pip install -e '.[lab,test]'
.venv-lab/bin/python -m decision_study.lab check
bash scripts/run_lab.sh
```

Python 3.11–3.13，浏览器打开 http://127.0.0.1:7860。端口占用可加 `--port 7861`，Ctrl-C停止。
这些步骤无需GPU、模型权重或原始结果包；demo回放已验收结果，`model_calls`为0。

```bash
.venv-lab/bin/python -m pip install -r analysis/requirements-figures.txt
bash scripts/reproduce_cpu.sh --strict --only lab,report-9b,figures
```

默认 `bash scripts/reproduce_cpu.sh` 执行七个实验/分析检查。完整审计还需要原始证据、独立基线环境，以及固定历史源码的外部Git bundle，
详见 [复现指南](docs/REPRODUCIBILITY.md)。缺输入会显示SKIP；`--strict`遇到被选中步骤缺前提会失败。
pytest自身的平台/可选输入跳过另行显示。完整套件串行运行，`TMPDIR`放在仓库外。
本机证据根为 `../materials/artifacts/decision-study`，其他机器通过 `EVIDENCE_ROOT` 指定。

论文单独编译：`bash scripts/reproduce_cpu.sh --strict --only paper --paper-dir ../materials/paper`。
对完整命令加 `--paper-dir` 会再包含论文检查。制图代码在 `analysis/figures/make_figures.py`。
完整Study4重拟合与预算服务原始trace审计有各自入口；重新运行模型还需固定数据、权重、GPU环境和实际allocation。
