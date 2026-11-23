# 当前状态

2026-11-22，America/Los_Angeles。课程源码整合和发布前验证已完成。

## 研究与证据

Study 1–4、直接准确率矩阵、CPU 基线矩阵、9B 服务、在线预算服务和 Study 4 完整文本头重拟合均已验收。
本轮没有新 GPU 实验，也没有修改冻结科学源码、配置、原始结果或验收指标。
研究范围和复现边界见 [REPRODUCIBILITY.md](REPRODUCIBILITY.md)，各项结果见 [reports](../reports/README.md)。

## 当前目录

- 活动源码：`project/repo/`，新公共仓库为 `jzdscience/e6998_decision_models`，从一个新根提交开始。
- 非 Git 材料：`project/materials/`，包含 `paper/`、`presentation/`、`course/`、`references/`、`notes/`、`artifacts/` 与 `archive/`。
- 原始证据根：`../materials/artifacts/decision-study`，内部相对路径和文件字节保持原样。
- 历史本机验证与四个旧 worktree：`../materials/archive/validation-2026-11-22`，Git worktree 路径已经修复。
- 原仓库与Git历史：`../materials/archive/legacy-repo-2026-11-22`；历史源码另有固定SHA的外部bundle。
- 迁移前源码备份、哈希和逐项移动清单：`../materials/archive/migration-2026-11-22`。

[目录说明](WORKSPACE_LAYOUT.md)界定 Git 内容、外部原始证据和论文材料。
以前 `decision_study_repo/` 与 `project/solo-experiments-2026-10-30/decision-study` 是历史位置；记录中描述旧运行的路径保留原样。
本页迁移前完整内容已保存在非 Git 的 `materials/notes/history/pre-reorganization-CURRENT_STATE.md`。

## 运行入口

```bash
.venv-lab/bin/python -m decision_study.lab check
bash scripts/run_lab.sh
python3 scripts/restore_audit_history.py
bash scripts/reproduce_cpu.sh --strict
```

默认 CPU 复现为七个实验/分析步骤；完整审计需要外部证据。论文可额外加入：

```bash
bash scripts/reproduce_cpu.sh --strict --paper-dir ../materials/paper
```

实验制图源码与固定依赖在 `analysis/`。论文可用性段落已同步外置存储方式，旧稿另存档；论文实验表、图和科学结论不改。

## 本轮验证与发布

全新克隆、全新环境的七项严格CPU检查通过：1,050项测试通过、22项条件跳过、64个子测试通过；
独立基线环境65项通过。恢复历史源码前后，克隆的可达提交始终只有新根提交。
无需materials的Lab校验和制图通过；demo HTTP及四个交互接口已检查。迁移后30个原始ZIP的SHA-256全部匹配，
332个冻结实验源码、配置和结果文件与迁移前一致。论文链接同步到新公共仓库，PDF仍为20页。
验收见 [course-release-2026-11-22-acceptance.json](../records/course-release-2026-11-22-acceptance.json)。
课程源码版本为 `course-submission-2026-11-22`；远端main/tag的实际SHA以GitHub和本机发布核对记录为准。

课程研究已收口。剩余课程交付包含成员实际复核、PPT制作、展示报名/时长确认与三人排练。
15分钟是既有讲稿内部方案，尚未核实课程展示时长。课程材料和稿件在 `materials/` 单独管理。
