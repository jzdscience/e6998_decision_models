# Decision Lab：已验收研究与交互演示

这个 CPU 演示读取已验收的便携证据。V1 的原始回放与阈值探索保留，V2/V3 显示主比较、冻结政策、实际转交
预算、案例和性能证据；2026-11-10 新增的 Follow-ups 页显示 CLINC CPU 基线、CPU/GPU 服务测量和 ANLI 9B
服务研究。11/15 加入 **ANLI learnability** 与 **Direct accuracy** 两页。11/18 加入 **Budget serving** 页，并在
ANLI learnability 页补充 Study 4 完整重拟合的状态。12/4 加入 **Serving animation** 页，用动画展示五项服务测量。
页面不运行模型，也不修改任何实验参数。

## 在本机启动

本机已为这个源码仓库准备独立 `.venv-lab`。在仓库根执行：

```bash
bash scripts/run_lab.sh
```

浏览器打开 `http://127.0.0.1:7860`，在启动它的终端按 Ctrl-C 停止。如果这个端口已被其他应用占用：

```bash
bash scripts/run_lab.sh --port 7861
```

在另一台电脑首次安装，使用 Python 3.11–3.13：

```bash
python3 -m venv .venv-lab
.venv-lab/bin/python -m pip install -e '.[lab]'
bash scripts/run_lab.sh
```

只看演示不需要公司 GPU、原始结果目录或模型权重，五个便携证据包都在 `reports/` 中。启动器也支持已存在的
`.venv`，或显式设置 `DECISION_LAB_PYTHON`；不会自动安装依赖、寻找远端服务或续期 allocation。服务只监听
localhost，公开分享与统计上报关闭。

## 建议的演示顺序

1. **Overview**：两项预定主比较及配对区间。V2/V3 区间均跨零，不宣称主方法改善。下方依次是 Studies 1–3
   的概况、Study 4 的预定比较、之后四项回顾性 follow-up 的要点，以及在线预算服务在 500 ms 下的中位数表。
2. **V2 · SQuAD**：冻结路由的准确率、救回与误伤，以及不同到达率下实测的 SLO goodput。主政策表采用
   validation 10% 目标，实际 holdout 转交率单列。
3. **V3 · ANLI**：positive_gain 零转交，confidence 在 validation 与 holdout 的预算差异。V3 本身没有同驻留
   性能测量，页面显示这一缺项，并指向 Follow-ups 页的独立测量。
4. **Follow-ups**：先在 9B 服务部分选 500 ms 与 40 请求/秒，再切到 80 请求/秒和 1,000 ms，观察排名与
   99% 规则的变化；随后看 CLINC 的 CPU/GPU 对比和四个保存的 ANLI 案例。
5. **ANLI learnability**：默认显示 eligible-dev、Qwen3.5-9B、18,000 标签、text 特征、离线配额。
   读主差值与区间后，切换前级特征、训练规模或后级；再将后级设为 StartLux-9B、特征设为 front、
   规则设为 Frozen deployment threshold，比较 173 题的离线配额与 438 题（25.22%）的阈值转交。
   train-source holdout 是另一评价来源，不与 eligible-dev 合并。页面展示保存结果，没有重训或插值。
   页面下方是 Study 4 完整重拟合的状态卡（176 份 embedding、12 个配置、54 个互不相同的拟合问题，全部决策与指标重现）。
6. **Budget serving**：默认 500 ms、40 请求/秒。先读选中负载的五个部署与逐轮差，再切 80 请求/秒看客户端拒绝与
   容量说明，最后切到 1,000 ms 对比 random 31.675/秒、budget 8.858/秒。下方账本部分区分阈值约 25%、预算 10% 与
   random 未用满的上限。
7. **Serving animation**：Lab 的第一个标签页，打开链接时默认显示；用 `--no-serving-animation` 关闭时，首页仍是
   Overview。页内默认是预算服务、80 请求/秒、500 ms。页内按钮切换五项服务测量、速率和时限，
   适合在讲完数字后展示排队、拒绝和 10% 上限的过程。详见下文“Serving animation 页”。
8. **Direct accuracy**：切换四个原评价集，比较完整的 20 个 LLM 格与 16 个 CPU 格。ANLI 仍是官方 test
   的 3,200 题，不能和新研究的 1,737 题 eligible-dev 混用。
9. **V1 replay**：原有案例、阈值探索和性能页。滑块是在已见数据上的探索，不改变冻结 gate，也没有任意
   滑块工作点的实测时延承诺。

案例按已知结果类型挑选以帮助解释，不代表总体发生比例；总体指标来自完整评价池。

## Follow-ups 页

- **ANLI 9B 服务研究**：SLO 选 500 ms 或 1,000 ms，速率只能选已测的 10/20/40/80 请求/秒。每次选择显示
  三种部署的三轮数值、范围和中位数，每轮及时比例与 99% 规则，含晚到的完成速率、客户端拒绝比例和 p95；
  下方表格列出该 SLO 下全部已测速率，并标出三轮都达到 99% 的速率。质量与显存部分比较实时成功回答的准确率
  和同一批请求的保存预测，列出正式启动的 KV 与采样显存峰值。选择 20 请求/秒时会显示 4B 那一轮异常的说明。
- **CLINC CPU 与 GPU 服务**：速率选 5/25/100 请求/秒，比较 MiniLM-400/1600（单 CPU 线程）和
  StartLux-4B、Qwen3.5-4B（GPU 份额 0.40）的正确 goodput、完成速率、拒绝比例、p95 与资源占用。
- **CLINC 便宜分类器与 ANLI 规模对照**：TF-IDF 与 MiniLM 分类器的主测试、银行、OOS 与压力负载准确率，
  以及 StartLux-9B 相对 4B 的配对差。
- **保存的 ANLI 案例**：四个按结果挑选的例子（更大前级修正了路由保留的错误、后级修正了 9B 也答错的题、
  两个直接模型都答对而级联答错、80 请求/秒时一条正确但超过 1,000 ms 才返回的回答），并列出同一输入在服务
  运行中的实时标签计数。前三类的计数取自 3,200 条保存的 test 预测，并给出所属的更大类别（例如级联弄错的
  157 条）；第四类的计数取自该单元成功返回的实时请求。样本 ID、单元 ID 与源文件哈希放在折叠的证据区。

## Budget serving 页

- 研究对象是 Study 4 中 StartLux4B→StartLux9B 的 front 特征路由（冻结阈值在 eligible-dev 转交 438/1,737，
  25.22%），在看过结果后选定。页面标明它是 1,737 条已评价输入上的回顾性服务对比，不提供新的质量确认。
- 选择器只有已测的 10/20/40/80 请求/秒和 500/1,000 ms；未测值在页面函数里直接报错，不插值，也不模拟。
- 每次选择显示五个部署（直接4B、直接9B 各 0.90 显存份额，三个级联为 0.40 + 0.50）的及时正确回答数中位数、
  三轮值和范围，成功回答的准确率、每个 offer 的正确比例、客户端拒绝比例、排队中位数、成功回答的 p95 延迟和
  每个 offer 的 9B 调用数。及时正确数按 120 秒窗口计数，显示三位小数。
- 逐轮差表列出预算级联与直接4B、直接9B、random、阈值以及 9B 与 4B 在同一到达轨迹上的三轮差值和方向，
  不给区间或显著性。
- 账本部分说明 permit 的因果累计规则：已发放许可少于 floor(已到达 offer / 10) 才批准，被拒绝的 offer 也计入，
  不退款；图中 10% 线只约束 budget 与 random，阈值级联和直接9B 标为不设上限。每个单元列出 offer、上限、候选、
  批准、拒绝、9B 调用和实时 rescue/harm。
- 80 请求/秒时显示容量说明：客户端 16 个 worker 和 64 个在途名额、模型服务时间和显存划分共同作用，页面不把
  饱和归因于单一因素，也不报美元成本。
- 页面最下方是这项证据的适用范围：回顾性选择、重复使用同一批 1,737 题、各部署显存份额不同、80 请求/秒的容量因素
  无法拆开、没有美元成本。Study 4 完整重拟合的状态卡在 ANLI learnability 页。

## Serving animation 页

- 每种部署一条通道，每个点是一个请求：到达、在客户端排队、经过模型，再落入结果栏（答对且按时、答对但迟到、答错、
  被拒绝）。页内有五个子页：Study 1 闭环 benchmark、Study 2 SQuAD 开放到达、CLINC CPU/GPU、ANLI 9B 服务和预算服务。
- 点的密度与到达率成正比，每个点的结果按该单元记录的比例分配；点的移动和排队速度只是示意，不是实测时延。
  大数字、百分比、表格和折线图都是记录值，切换后约 3 秒滚动到记录值。
- 数据在 Lab 启动时从八份已跟踪的仓库文件读取（`decision_study/lab/serving_animation.py` 的 `SOURCES`）：
  `benchmark-2026-11-02/summary.csv`、`v2-complete-2026-11-03/chart_data.json`、
  `followups-2026-11-06/evidence/service/aggregates.csv`、`upgrade-9b-serving-2026-11-09/` 的 `summary.csv` 与
  `evidence/metrics/cells.csv`、`budget-serving-2026-11-18/` 的 `summary.csv` 与 `cells.csv`、
  `decision-lab-followups-2026-11-10/followups.json`。9B 服务的逐单元计数与汇总表不一致时启动失败，不显示页面。
- 页面是一个自包含的 HTML（`decision_study/lab/serving_animation.html`），放在 iframe 中运行，不请求任何网络资源。
  不需要这一页时：`bash scripts/run_lab.sh --no-serving-animation`。

## 数据与复核

- V1 原便携包：`reports/decision-lab-2026-11-02/`。
- V2/V3 便携包：`reports/decision-lab-2026-11-04/`（原字节保持，V3 仍标注无同驻留性能）。
- Follow-up 便携包：`reports/decision-lab-followups-2026-11-10/`。
- Learnability 与 direct-matrix 便携包：`reports/decision-lab-learnability-2026-11-15/`，从五份已验收、固定 SHA 的仓库内来源构造。
- 预算服务便携包：`reports/decision-lab-budget-serving-2026-11-18/`，从两份验收记录固定 SHA 的五份仓库内文件构造：60 单元表、
  20 行汇总、逐轮差、独立审计收据和 Study 4 重拟合汇总。加载时逐份核对 SHA，并从这些副本重新推导页面数据；协议配置在构建时另行交叉核对。
- 程序：`decision_study/lab/`（`followups.py` 负责 follow-up 证据，`followup_view.py` 负责页面；`serving_budget.py` 与
  `serving_budget_view.py` 负责预算服务证据和页面）。本轮扩展了顶层
  Lab 的 `app.py` 与 `cli.py`；冻结的实验源码、原 V1 viewer（`decision_study/v2/lab/`）、`evidence.py` 与旧便携
  证据保持原字节。11/18 的文案修订只改展示层 `app.py`、`followup_view.py`、`learnability_view.py` 与
  `serving_budget_view.py`：改写说明文字，在 Overview 加入 Study 4 预定比较的摘要（`render_study4_overview`，
  数值读自已校验的 learnability 便携包），并把重拟合状态卡只留在 ANLI learnability 页。证据包、页面数值与校验不变。
- 原始结果、冻结参数和独立审计的来源见 [ARTIFACTS_ZH.md](ARTIFACTS_ZH.md)。

校验全部便携包（不启动服务）：

```bash
.venv-lab/bin/python -m decision_study.lab check
```

输出列出 V1–V3、36 个 9B 服务单元、162,801 次 offers、12 组 CLINC 服务数据、7 个基线模型和 4 个案例，
另列 12 个拟合配置、48 个评价组合、20 个 LLM 与 16 个 CPU 矩阵单元，预算服务的 60 个单元、269,195 次 offer 与独立审计状态，
以及 Study 4 完整重拟合状态；`model_calls` 为 0。follow-up 包的数值来自已跟踪、并由验收记录或报告清单固定 SHA-256 的汇总；加载时会核对
校验和、36 个单元的清单与计数算术、已验收的中位数和通过集，以及来源哈希。

旧包重建需要外部原始证据；新的 learnability/matrix 包和预算服务包只读取仓库内固定来源，可用
`.venv-lab/bin/python -m decision_study.lab build-learnability --bundle /path/to/new-learnability-bundle` 和
`.venv-lab/bin/python -m decision_study.lab build-budget-serving --bundle /path/to/new-budget-bundle` 重建；
`check` 会把两个包与重建结果逐字节比较，来源文件被改动或缺失时报错。
新输出目录须不存在。旧包的重建命令如下：

```bash
.venv-lab/bin/python -m decision_study.lab build \
  --evidence-root /path/to/verified-evidence-root \
  --bundle /path/to/new-lab-bundle
.venv-lab/bin/python -m decision_study.lab build-followups \
  --evidence-root /path/to/verified-evidence-root \
  --bundle /path/to/new-followup-bundle
```

`build-followups` 读取已跟踪的验收汇总，并为案例读取 9B 正式 ZIP 与 V3 密封 gold。2026-11-10 在本机用同一
证据重建，结果与已跟踪的 follow-up 包逐字节一致；`bash scripts/reproduce_cpu.sh` 的第 4 步重复这项比较。
新的演示包不替代原结果 ZIP，不用本机重拟合值覆盖原 freeze。
