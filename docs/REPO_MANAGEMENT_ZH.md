# 本机与GPU服务器的仓库管理

2026-11-22。本机项目根目录为 `/Users/zhanj289/Desktop/COMS6998/project`。
`repo/` 是活动Git仓库，发布到 `jzdscience/e6998_decision_models`，从新根提交开始；`materials/`位于Git外。

| 内容 | 位置 |
|---|---|
| 实验与demo源码、配置、测试、数据准备、分析和审计脚本 | `repo/` |
| 技术文档、精选结果、便携证据、manifest、验收收据 | `repo/docs`、`reports`、`records`及根目录清单 |
| 制图源码、固定绘图依赖与参考图 | `repo/analysis` |
| 论文、PPT、课程要求、proposal、参考材料、讨论草稿 | `materials/` 对应子目录 |
| 原始结果ZIP、prepared/sealed数据与历史执行证据 | `materials/artifacts/decision-study` |
| 历史本机验证、旧worktree、旧环境及迁移备份 | `materials/archive` |

[目录说明](WORKSPACE_LAYOUT.md)和[复现指南](REPRODUCIBILITY.md)给出老师/TA的入口。
默认CPU复现七项；论文通过`--paper-dir`额外加入。原始证据须另行取得并按SHA恢复。
完整测试和历史审计先运行 `python3 scripts/restore_audit_history.py` 导入外部固定SHA的源码历史包。
课程版本用固定tag标识；旧仓库与节点历史分支保存在materials归档中。

node首次clone和连接旧controller见 [NODE_GIT_ZH.md](NODE_GIT_ZH.md)。

## 日常流程

本机修改并验证 → 审阅 diff 后提交 → 服务器取得固定 commit → 核验源码、数据、环境和
allocation → 执行 → 按 SHA 保存回传包 → 本机独立验收 → 更新报告和索引。

每次运行除 commit 外，还记录工作区是否有改动、发布清单 SHA、协议和数据 manifest、
模型 revision、运行环境及 allocation。Git commit 不能替代这些已有身份检查。
开发可以用短期分支；运行期间不更新所用 checkout。服务器不能访问同一 Git remote 时，
可另用 Git bundle 传递已提交代码历史；它不包含实验结果或环境。

## 旧实验的迁移边界

- 服务器现有 `results/`、环境和缓存已被 runtime 元数据的绝对路径绑定，保持原位。
  不搬目录后改 JSON 冒充同一次运行，也不复制 Mac 虚拟环境到 Linux。
- 现有 V1/V2/V3 发布文件保持身份。本次源码整理已经发现用户导入含 V3，不再从旧树
  整体覆盖；旧树中另一版 `v2/` 也不作为当前包的替代品。
- 原 V2/V3 verifier 检查源码根下默认位置的 prepared 数据。干净 clone 必须先按指南
  恢复精确文件；仅传外部 `--output-dir` 不能替代该要求。不要为此放宽冻结校验器。
- V2/V3 launcher 已支持从新源码根运行并通过 `PYTHON_BIN` 指向旧 controller；运行时
  显式传递原绝对数据/runtime 路径，下一轮使用新的 run 目录。源码目录分离不代表任意
  参数重定位都受支持，也不能跳过 release verifier 的固定 prepared 路径要求。

提交及推送前检查实际 diff 和文件清单；本次整合证据见
[repo-adoption-2026-11-03.json](../records/repo-adoption-2026-11-03.json)。
