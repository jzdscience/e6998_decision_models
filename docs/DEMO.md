# Demonstrations

Three demonstrations run on a CPU from a clone, none of which calls a model:

1. The Decision Lab, a local web app that replays every accepted measurement and saved prediction.
2. The results notebook, which rebuilds the headline tables and figures from tracked files.
3. Command-line runs of the evidence checks, table and figure generation, and a synthetic self-test
   of the Study 1 pipeline.

Install the environment first ([SETUP.md](SETUP.md)).

## 1. The Decision Lab

```bash
.venv-lab/bin/python -m decision_study.lab check     # verifies the five portable bundles, under a second
bash scripts/run_lab.sh                              # serves http://127.0.0.1:7860
```

`check` prints a JSON summary that ends with `"model_calls": 0`, including the 36 9B serving
cells, the 60 budget-serving cells with their 269,195 offers, the 12 Study 4 configurations and the
20 LLM and 16 CPU accuracy cells. `run_lab.sh` serves on localhost only, with sharing and analytics
off. Use `--port 7861` when 7860 is taken and `--no-serving-animation` to open on Overview; Ctrl-C
stops the server. Without the script, `python -m decision_study.lab serve --port 7860` does the same.

### A ten-minute walkthrough

The walkthrough follows the Lab's nine tabs from the headline result to the details.

1. The Serving animation tab opens first, with one lane per deployment and one dot per request that
   arrives, queues at the client, passes through the model and lands in an outcome bar (correct and
   on time, correct but late, wrong, rejected). The buttons switch among the five serving studies,
   the measured rates and the deadlines. Dot speeds are illustrative; every number, percentage,
   table and chart value is a recorded result. The default view is the budget-serving study at
   80 requests/s with a 500 ms deadline, where only direct StartLux-4B keeps up (55.86 correct
   answers on time per second, median of three runs).

   ![Serving animation tab](images/lab-serving-animation.png)

2. The Overview tab starts with the two pre-specified primary comparisons and their paired intervals:
   gain minus confidence routing in Study 2 (−0.225 pp, 95% interval [−0.908, +0.478]) and
   positive-gain minus confidence routing with the Qwen3.5-9B fallback in Study 3 (+0.594 pp,
   [−0.528, +1.674]). Both intervals include zero. Below them are the Studies 1–3 summary,
   Study 4's pre-specified comparison, the follow-up highlights and the budget-serving medians.

   ![Overview tab](images/lab-overview.png)

3. Open V2 · SQuAD for the accuracy, rescues and harms of the frozen routing policies on the 4,000-question
   holdout, and on-time goodput measured at each arrival rate. The policy table uses the
   validation 10% deferral target and lists the deferral rate actually reached on the holdout. Set
   the rate to 40 requests/s to see the cascade fall to about 4.9 on-time responses per second.
4. The V3 · ANLI tab shows that the positive-gain policy froze at zero deferrals and that confidence
   routing's 10% validation budget became 23.2% on the holdout. Under "Follow a saved handoff", pick a rescue case
   and a harm case to see each model's prediction and the frozen decision.

   ![A saved ANLI case on the V3 tab](images/lab-v3-case.png)

5. The Follow-ups tab opens with the 9B serving section; choose 500 ms and 40 requests/s, then 80 requests/s and
   1,000 ms, and watch the ranking and the 99%-on-time rule change. Further down are the CLINC CPU
   and GPU service comparison, the CPU classifiers, the StartLux-9B size control and four saved ANLI
   cases.
6. The ANLI learnability tab (Study 4) opens on the eligible development set, the Qwen3.5-9B
   fallback, 18,000 fitting labels, text features and the offline quota. Switch the fallback to
   StartLux-9B, the features to front and the rule to the frozen deployment threshold to compare 173
   handoffs under the offline quota with 438 (25.22%) under the threshold. A status card at the
   bottom reports the full refit (176 embedding matrices, 12 configurations, every decision and
   metric reproduced).
7. Open Budget serving at 500 ms and 40 requests/s, and read the five deployments and their
   repeat-wise differences. At 80 requests/s the page shows client rejections and a capacity note;
   at 80 requests/s with 1,000 ms, random handoff returns 31.675 and the budget cascade 8.858
   correct answers per second. The ledger section shows the threshold cascade's roughly 25%
   handoffs, the budget cascade's 10% cap and the cap that random handoff did not use up.

   ![Budget serving tab](images/lab-budget-serving.png)

8. Open Direct accuracy and switch among the four evaluation sets to compare all 20 LLM cells and 16 CPU
   cells. The ANLI column is the official 3,200-item test, separate from Study 4's 1,737 development
   inputs.

   ![Direct accuracy tab](images/lab-direct-accuracy.png)

9. Open V1 replay for the original Study 1 cases, a threshold explorer and the performance page. The
   explorer recomputes coverage and risk on saved predictions; it leaves the frozen gate unchanged
   and makes no latency claim for slider positions that were never measured.

Cases throughout the Lab were selected by their known outcome to illustrate routing, so they do not
estimate how often each outcome occurs; the totals come from the full evaluation sets.

### What the Lab reads

| Bundle | Content |
|---|---|
| `reports/decision-lab-2026-11-02/` | Study 1 replay cases and the threshold explorer's saved predictions |
| `reports/decision-lab-2026-11-04/` | Studies 2 and 3: policies, intervals, cases and serving evidence |
| `reports/decision-lab-followups-2026-11-10/` | CLINC CPU baselines, the CPU/GPU service study and the 9B serving study |
| `reports/decision-lab-learnability-2026-11-15/` | Study 4 and the direct-accuracy matrix |
| `reports/decision-lab-budget-serving-2026-11-18/` | Budget serving and the Study 4 refit status |

The serving animation reads eight tracked report files at start-up (listed in
`decision_study/lab/serving_animation.py`). Every bundle file is checked against a pinned SHA-256
when it is loaded. The learnability and budget-serving bundles are rebuilt from tracked accepted
files and compared byte for byte by `check`; to rebuild them yourself:

```bash
.venv-lab/bin/python -m decision_study.lab build-learnability --bundle /tmp/new-learnability-bundle
.venv-lab/bin/python -m decision_study.lab build-budget-serving --bundle /tmp/new-budget-bundle
```

The output directory must not exist yet. Rebuilding the older bundles (`build`, `build-followups`)
needs the external evidence described in [ARTIFACTS.md](ARTIFACTS.md).

## 2. The results notebook

[notebooks/results_walkthrough.ipynb](../notebooks/results_walkthrough.ipynb) is saved with its
outputs, so GitHub shows it without running anything. It prints paper Table 2, the paired StartLux-4B
versus Qwen3.5-4B differences, the Study 1 primary endpoint and the budget-serving medians, then
regenerates the six result figures and reports that they match the tracked PDFs byte for byte. To
execute it yourself (on Python 3.11, leave out `-r analysis/requirements-figures.txt`; the figures
are still regenerated, without the byte match):

```bash
.venv-lab/bin/python -m pip install -e '.[lab,notebook]' -r analysis/requirements-figures.txt
.venv-lab/bin/python -m jupyter nbconvert --to notebook --execute notebooks/results_walkthrough.ipynb --output /tmp/walkthrough.ipynb
```

The two older notebooks, `notebooks/Run_Experiments.ipynb` and `notebooks/Analyze_and_Demo.ipynb`,
are the Study 1 run and analysis entry points for a GPU session; they need the original result
bundles.

## 3. Command-line examples

```bash
# Headline tables (paper Table 2, Study 1 primary endpoint, budget-serving medians) as Markdown
.venv-lab/bin/python analysis/results_tables.py

# Redraw the six result figures into a scratch folder
.venv-lab/bin/python analysis/figures/make_figures.py --out /tmp/decision-study-figures

# Strict clone-only reproduction: Lab evidence, 9B report tables and figure, six figures byte for byte
bash scripts/reproduce_cpu.sh --strict --only lab,report-9b,figures

# Study 1 pipeline on synthetic fixtures (about 16 s; writes 18 figures; labelled as a software test)
.venv-lab/bin/python -m decision_study --output-dir /tmp/decision-study-selftest self-test
```

The last command prints `"status": "passed"` with the notice "CPU software self-test only. No real
model predictions or timing results." The GPU entry points for each study are listed in
[EXPERIMENTS.md](EXPERIMENTS.md).
