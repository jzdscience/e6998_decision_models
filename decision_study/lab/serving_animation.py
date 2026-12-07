"""Animated view of the recorded serving studies, read from tracked report files; no model calls.

The page in ``serving_animation.html`` draws one lane of requests per deployment. Dot density follows the
offered rate and each dot's outcome follows the proportions recorded for that cell; movement speeds are
illustrative. Every number, percentage, table and chart value it shows comes from the files in ``SOURCES``.
"""
from __future__ import annotations

import csv
from collections import defaultdict
from html import escape
import json
from pathlib import Path
import statistics

TEMPLATE = Path(__file__).with_name("serving_animation.html")
SOURCES = (
    "reports/benchmark-2026-11-02/summary.csv",
    "reports/v2-complete-2026-11-03/chart_data.json",
    "reports/followups-2026-11-06/evidence/service/aggregates.csv",
    "reports/upgrade-9b-serving-2026-11-09/summary.csv",
    "reports/upgrade-9b-serving-2026-11-09/evidence/metrics/cells.csv",
    "reports/budget-serving-2026-11-18/summary.csv",
    "reports/budget-serving-2026-11-18/cells.csv",
    "reports/decision-lab-followups-2026-11-10/followups.json",
)
WINDOW_S = 120  # Offered window of each 9B serving cell; goodput columns are counts divided by it.


def _num(value, digits=4):
    return None if value in (None, "") else round(float(value), digits)


def _csv(root: Path, name: str) -> list[dict]:
    with open(root / name, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _json(root: Path, name: str):
    with open(root / name, encoding="utf-8") as handle:
        return json.load(handle)


def _closed_loop(root: Path) -> list[dict]:
    """Study 1: closed-loop benchmark, CLINC and SQuAD at concurrency 1 and 8 (means of 3 runs)."""
    return [dict(task=x["task"], dep=x["deployment"], conc=int(x["concurrency"]),
                 thr=_num(x["throughput_inputs_per_second_mean"], 2),
                 thrMin=_num(x["throughput_inputs_per_second_min"], 2),
                 thrMax=_num(x["throughput_inputs_per_second_max"], 2),
                 p50=_num(x["p50_ms_mean"], 1), p95=_num(x["p95_ms_mean"], 1),
                 acc=_num(x["accuracy_mean"]), fb=_num(x["fallback_fraction_mean"]),
                 gpuSec=_num(x["allocated_gpu_seconds_per_1000_mean"], 1),
                 peakGiB=_num(float(x["peak_sampled_used_mib"]) / 1024, 1),
                 n=int(x["total_timed_inputs"]))
            for x in _csv(root, SOURCES[0])]


def _open_arrival(root: Path) -> list[dict]:
    """Study 2: SQuAD open-arrival serving, all three rounds."""
    return [dict(dep=x["condition"], rate=int(float(x["requested_rate"])),
                 offered=_num(x["offered_mean"], 1), on=_num(x["met_slo_mean"], 1),
                 late=_num(x["late_successful_mean"], 1), rej=_num(x["rejected_mean"], 1),
                 fail=_num(x["failed_mean"], 1),
                 gp=_num(x["goodput_per_second_mean"], 3), gpMin=_num(x["goodput_per_second_min"], 3),
                 gpMax=_num(x["goodput_per_second_max"], 3),
                 p95=_num(x["latency_ms_p95_mean"], 1),
                 defer=_num(x["deferred_fraction_all_admitted_mean"]))
            for x in _json(root, SOURCES[1])["all_rounds"]]


def _clinc_service(root: Path) -> list[dict]:
    """CLINC CPU/GPU service study (medians of 5 runs, totals over runs)."""
    return [dict(dep=x["condition"], rate=int(x["rate"]), reps=int(x["repeats"]),
                 offered=int(x["offered_total"]), succ=int(x["successful_total"]),
                 rej=int(x["rejected_total"]), fail=int(x["failed_admitted_total"]),
                 correct=int(x["correct_total"]), tc=int(x["correct_met_slo_total"]),
                 cg=_num(x["correct_goodput_per_second_median"], 3),
                 cgMin=_num(x["correct_goodput_per_second_min"], 3),
                 cgMax=_num(x["correct_goodput_per_second_max"], 3),
                 p95=_num(x["latency_p95_ms_median"], 1),
                 acc=_num(x["accuracy_successful_median"]))
            for x in _csv(root, SOURCES[2])]


def _nine_b(root: Path) -> list[dict]:
    """ANLI 9B serving study: medians from the summary, counts summed over the three runs of each cell."""
    cells = defaultdict(list)
    for x in _csv(root, SOURCES[4]):
        cells[(x["condition"], int(x["rate"]))].append(x)
    out = []
    for x in _csv(root, SOURCES[3]):
        key, slo = (x["condition"], int(x["rate_per_second"])), int(x["slo_ms"])
        group = cells[key]
        if not group:
            raise ValueError(f"9B serving summary row {key} has no cells")
        timely = sum(round(float(c[f"goodput{slo}"]) * WINDOW_S) for c in group)
        if timely != int(x["correct_and_timely_total"]):
            raise ValueError(f"9B serving cells and summary disagree for {key} at {slo} ms")
        out.append(dict(dep=key[0], rate=key[1], slo=slo,
                        offered=sum(int(c["offered"]) for c in group),
                        succ=sum(int(c["successful"]) for c in group),
                        rej=sum(int(c["rejected"]) for c in group),
                        correct=sum(int(c["correct"]) for c in group), tc=timely,
                        cg=_num(x["correct_goodput_median"], 3), cgMin=_num(x["correct_goodput_min"], 3),
                        cgMax=_num(x["correct_goodput_max"], 3),
                        p95=_num(x["latency_p95_ms_median"], 1),
                        defer=_num(x["live_deferral_median"])))
    return out


def _budget(root: Path) -> list[dict]:
    """Budget serving study: one row per deployment, rate and deadline."""
    cells = defaultdict(list)
    for x in _csv(root, SOURCES[6]):
        cells[(x["condition"], int(x["rate"]))].append(x)
    out = []
    for x in _csv(root, SOURCES[5]):
        key = (x["condition"], int(x["rate"]))
        group = cells[key]
        if not group:
            raise ValueError(f"Budget serving summary row {key} has no cells")
        total = lambda column: sum(int(float(c[column] or 0)) for c in group)
        for slo in (500, 1000):
            out.append(dict(dep=key[0], rate=key[1], slo=slo,
                            offered=total("offered"), succ=total("successful"), rej=total("client_rejected"),
                            correct=total("correct"), tc=total(f"timely_correct_{slo}"),
                            att9b=total("startlux9b_attempts"), rescues=total("rescues"), harms=total("harms"),
                            granted=total("budget_granted"), denied=total("budget_denied"), cand=total("candidates"),
                            cg=_num(x[f"timely_correct_per_second_{slo}_median"], 3),
                            cgMin=_num(x[f"timely_correct_per_second_{slo}_min"], 3),
                            cgMax=_num(x[f"timely_correct_per_second_{slo}_max"], 3),
                            p95=_num(x["latency_p95_ms_median"], 1),
                            acc=_num(x["accuracy_successful_median"]),
                            apo=_num(x["startlux9b_attempts_per_offer_median"]),
                            apoMin=_num(x["startlux9b_attempts_per_offer_min"]),
                            apoMax=_num(x["startlux9b_attempts_per_offer_max"]),
                            queue=_num(statistics.median(float(c["client_queue_p50_ms"]) for c in group), 1)))
    return out


def _late_case(root: Path) -> dict:
    """The saved request from the 9B serving study that was correct but missed both deadlines."""
    cases = [c for c in _json(root, SOURCES[7])["cases"] if c.get("id") == "late-correct"]
    if len(cases) != 1:
        raise ValueError("The follow-up bundle must hold exactly one late-correct case")
    case, trace = cases[0], cases[0]["trace"]
    return dict(queue=round(trace["client_queue_ms"], 2), model=round(trace["model_call_ms"], 2),
                total=round(trace["arrival_to_completion_ms"], 2), gold=case.get("gold"),
                pred=trace.get("prediction"), count=case["pattern_count"], base=case["pattern_base"],
                offer=case["offer_id"])


def load_data(repo_root: Path | str) -> dict:
    """Read the recorded serving values the page shows. Raises ValueError if a source is missing or inconsistent."""
    root = Path(repo_root)
    missing = [name for name in SOURCES if not (root / name).is_file()]
    if missing:
        raise ValueError("Serving animation sources are missing: " + ", ".join(missing))
    try:
        return {"s1": _closed_loop(root), "s2": _open_arrival(root), "clinc": _clinc_service(root),
                "nineb": _nine_b(root), "budget": _budget(root), "late": _late_case(root)}
    except (KeyError, TypeError) as exc:
        raise ValueError(f"Serving animation sources have an unexpected layout: {exc!r}") from exc


def render_page(data: dict) -> str:
    """The standalone HTML page with the data embedded."""
    template = TEMPLATE.read_text(encoding="utf-8")
    if template.count("__DATA__") != 1:
        raise ValueError("The serving animation template must contain one data placeholder")
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return template.replace("__DATA__", payload)


def render_frame(page: str) -> str:
    """Embed the page in an iframe; Gradio's HTML component does not run scripts, an iframe document does."""
    return ('<iframe class="ds-serving-frame" title="Serving animation" loading="eager" '
            f'srcdoc="{escape(page, quote=True)}" '
            'style="display:block;width:100%;height:1500px;border:0;border-radius:7px;background:#fff"></iframe>')


def serving_animation_tab(gr, data: dict):
    gr.Markdown("Requests from the recorded serving studies, drawn as they would flow through each deployment. "
                "Pick a study, rate and deadline inside the page. Dot speeds are illustrative; every number, "
                "percentage, table and chart value is a recorded result. Nothing here calls a model.")
    gr.HTML(render_frame(render_page(data)))
