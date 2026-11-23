# 阅读与运行入口

2026-11-22。GitHub课程源码版本为 `course-submission-2026-11-22`。

## 1. 阅读顺序

1. [英文README](../README.md)：项目问题、主要结果、安装与实验入口。
2. [结果索引](../reports/README.md)：各项已验收研究及报告。
3. [论文图表来源](RESULTS_MAP.md)：逐项定位汇总表与独立审计。
4. [复现指南](REPRODUCIBILITY.md)：clone内可运行检查、外部证据和GPU重跑的边界。

本机论文位于 `../materials/paper/main.pdf`（从repo根目录计），讲稿位于
`../materials/presentation/PRESENTATION_ZH.md`，二者单独管理。课程规定的展示时长仍需核对；
讲稿15分钟安排是内部方案。目录说明见 [WORKSPACE_LAYOUT.md](WORKSPACE_LAYOUT.md)。

## 2. 运行CPU演示

本机已在新目录创建环境：

```bash
cd /Users/zhanj289/Desktop/COMS6998/project/repo
.venv-lab/bin/python -m decision_study.lab check
bash scripts/run_lab.sh
```

打开 http://127.0.0.1:7860。占用时加 `--port 7861`；Ctrl-C停止。`check`应报告`verified`与
`model_calls: 0`。它核验仓库内的便携证据；原始回传审计使用下节的外部证据入口。

另一台机器先从最终版本安装（Python 3.11–3.13）：

```bash
git clone --branch course-submission-2026-11-22 https://github.com/jzdscience/e6998_decision_models.git
cd e6998_decision_models
python3 -m venv .venv-lab
.venv-lab/bin/python -m pip install -e '.[lab,test]'
.venv-lab/bin/python -m decision_study.lab check
bash scripts/run_lab.sh
```

现场可选一个V3误伤案例，再在Budget serving把40/s切到80/s，保留其他页面用于问答。
演示读取真实历史结果，运行时没有模型推理。

## 3. 演示里能看到的已测数据

| 标签页 | 内容 | 建议操作 |
|---|---|---|
| Overview | V2、V3 两项预定主比较的配对区间；下方是 Studies 1–3 概况、Study 4 预定比较、四项 follow-up 要点与预算服务中位数表 | 指出两个区间都跨零 |
| V2 · SQuAD | 冻结路由的准确率、救回与误伤；10/25/40 请求/秒实测 goodput | 把速率切到 40，看级联降到 4.9/秒 |
| V3 · ANLI | positive_gain 零转交；confidence 预算从 10% 变成 23.2% | 打开一个 rescue 案例和一个 harm 案例 |
| Follow-ups | 9B 服务研究、CLINC CPU 与 GPU 服务、便宜分类器、四个 ANLI 案例 | 500 ms + 40/s，再切 80/s 和 1,000 ms |
| ANLI learnability | 1.8k/6k/18k 标签、两个后级、两类特征；两个评价来源与两种转交规则；11/18 重拟合状态 | 先看默认主配置，再选 StartLux-9B/front/冻结阈值，观察 25.22% 转交 |
| Budget serving | 五个部署在 4 档速率、2 个 SLO 下的中位数与三轮范围，逐轮差，10% 账本核算，适用范围 | 先看 40 请求/秒、500 ms，再切 80 请求/秒，最后切到 1,000 ms 对比 random 的 31.675/秒 |
| Direct accuracy | 五个 LLM 与四个 CPU 分类器在四个原评价集上的完整表格 | 切换 CLINC、SQuAD S1/S2 和 ANLI test |
| V1 replay | 原 V1 回放、阈值探索与性能页 | 说明滑块只是在已见数据上探索 |

Direct accuracy 的 ANLI 是原官方 test 3,200 题；ANLI learnability 的主评价是 1,737 题 eligible-dev，两个分母分开。
Budget serving 也只用这 1,737 题，269,195 次 offer 是重复的服务工作量，不增加独立质量样本。
Study 4 的区间跨零不能写成“有显著改善”，也不能写成“排除了 1pp 的有用收益”。

Follow-ups 页的 9B 部分只能选择已测的 10/20/40/80 请求/秒和 500/1,000 ms，不会在已测速率之间插值。
40 请求/秒、500 ms 时 StartLux-9B 的中位正确 goodput 最高（30.750/秒），但有一轮及时比例 98.87%，没有达到
99% 规则；切到 80 请求/秒后 StartLux-4B 最高（38.258/秒）。切到 1,000 ms 后，9B 在 40 请求/秒也满足规则。

## 4. 复现与核对

```bash
.venv-lab/bin/python -m pip install -r analysis/requirements-figures.txt
bash scripts/reproduce_cpu.sh --strict --only lab,report-9b,figures
```

上述选中检查只需要clone和依赖。完整七项检查还需独立基线环境、原始证据与外部源码历史包：

```bash
python3 scripts/restore_audit_history.py --bundle /path/to/audit-source-history-2026-11-22.bundle
EVIDENCE_ROOT=/path/to/restored-evidence bash scripts/reproduce_cpu.sh --strict
```

本机默认证据根为 `../materials/artifacts/decision-study`。取得原包、核验SHA和恢复prepared文件的方法
见 [ARTIFACTS_ZH.md](ARTIFACTS_ZH.md)。完整套件串行，`TMPDIR`放在repo之外；缺前提不计作完整通过。
如需编译外部论文，加 `--paper-dir ../materials/paper`；单独编译使用
`--strict --only paper --paper-dir ../materials/paper`。源码与图的对应关系见 [RESULTS_MAP.md](RESULTS_MAP.md)。

## 5. 常见情况

- 浏览器打不开页面：确认终端里仍在运行，地址用 `127.0.0.1`，端口与 `--port` 一致。
- 启动时报 `Decision Lab: ... hash/size mismatch` 或 `Accepted summary changed`：便携证据被改过。用
  `git status` 和 `git diff` 找出改动并恢复，不要重新生成去覆盖。
- 端口被占用：换 `--port 7861`。不要结束别人正在用的服务。
- 其他排障记录见 [TROUBLESHOOTING.md](TROUBLESHOOTING.md)。
