"""CPU viewer for immutable V1–V3 evidence, the accepted follow-ups, the ANLI learnability study and the online budget follow-up; no fitting or model requests."""
from __future__ import annotations

from html import escape
import math
import os
from pathlib import Path

from ..v2.lab.app import CSS as V1_CSS, create_app as create_v1_app
from ..v2.lab.bundle import load_bundle as load_v1_bundle


CSS = V1_CSS + """
.ds-hero {padding:20px 0 24px;max-width:900px;}
.ds-hero h1 {font-size:clamp(30px,4.5vw,48px);letter-spacing:-1.5px;line-height:1.12;
  margin:8px 0 16px;color:#172f46;font-weight:700;}
.ds-hero p,.ds-section p {max-width:78ch;line-height:1.65;color:#506276;}
.ds-brand {font-size:17px;font-weight:700;color:#087e83;}
.ds-status {font-size:13px;color:#546579;margin-top:15px;}
.ds-section {background:#fff;padding:25px 28px;margin:10px 0 20px;border:1px solid #d8e1eb;
  border-radius:7px;min-width:0;}
.ds-section h2 {font-size:23px;line-height:1.3;margin:0 0 14px;color:#172f46;}
.ds-section h3 {font-size:17px;margin:22px 0 10px;}
.ds-caption {font-size:12px;color:#64748b;line-height:1.6;max-width:90ch;}
.ds-ci {width:100%;height:auto;display:block;max-height:290px;}
.ds-ci-mobile,.ds-scroll-hint {display:none;}
.ds-ci-mobile-item {padding:10px 0 15px;}
.ds-ci-mobile-label {font-size:14px;color:#172f46;line-height:1.6;margin:0;}
.ds-ci-mobile-label strong {margin-right:12px;}
.ds-ci-mobile-interval {font-size:12px;color:#52667c;line-height:1.6;}
.ds-ci-mobile svg {width:100%;height:auto;display:block;}
.ds-zero {stroke:#7a8da3;stroke-width:1;stroke-dasharray:5 5;}
.ds-table-wrap {overflow-x:auto;max-width:100%;}
.ds-table {width:100%;border-collapse:collapse;font-size:13px;margin:14px 0;font-variant-numeric:tabular-nums;}
.ds-table th {background:#f0f4f9;font-weight:600;text-align:left;color:#52667c;}
.ds-table th,.ds-table td {padding:11px 10px;border-bottom:1px solid #e0e7ef;vertical-align:top;}
.ds-table td.ds-number,.ds-table th.ds-number {text-align:right;white-space:nowrap;}
.ds-primary td:first-child {border-left:3px solid #087e83;}
.ds-policy-role {display:block;font-size:11px;color:#52667c;margin-top:4px;}
.ds-callout {border-left:4px solid #087e83;background:#eef7f7;padding:13px 17px;margin:18px 0;line-height:1.6;}
.ds-callout.ds-uncertain {border-color:#4467a1;background:#eff3f9;}
.ds-case-grid {display:grid;grid-template-columns:minmax(0,1.4fr) minmax(0,1fr);gap:22px;}
.ds-input {white-space:pre-wrap;overflow-wrap:anywhere;max-height:380px;overflow:auto;
  line-height:1.65;font-size:14px;color:#334b60;}
.ds-case-meta {font-size:12px;color:#64748b;overflow-wrap:anywhere;line-height:1.6;margin:10px 0;}
.ds-route {background:#f0f4f9;border-left:4px solid #4467a1;padding:15px 17px;margin:15px 0;}
.ds-route strong {display:block;font-size:20px;margin-bottom:5px;}
.ds-route.ds-correct {border-color:#087e83;background:#eef7f7;}
.ds-route.ds-wrong {border-color:#9b466a;background:#fbf0f4;}
.ds-prob {margin:11px 0;font-size:13px;}
.ds-prob-label {display:flex;justify-content:space-between;gap:15px;margin-bottom:4px;}
.ds-prob-track {height:7px;background:#e8eef4;border-radius:2px;overflow:hidden;}
.ds-prob-track span {display:block;height:100%;background:#087e83;}
.ds-perf-row {display:grid;grid-template-columns:195px minmax(80px,1fr) 75px;gap:12px;
  align-items:center;margin:15px 0;font-size:13px;}
.ds-perf-track {background:#edf2f6;height:22px;}
.ds-perf-track span {display:block;background:#4467a1;height:100%;}
.ds-perf-number {text-align:right;font-variant-numeric:tabular-nums;font-weight:600;}
.ds-footer {color:#64748b;font-size:12px;line-height:1.65;padding:20px 0;}
.ds-dot-chart {width:100%;min-width:620px;height:auto;display:block;margin:6px 0 4px;}
.ds-lx-headline {border:1px solid #cfe3e3;background:#f3f9f9;border-radius:7px;padding:18px 22px;margin:18px 0 8px;}
.ds-lx-kicker {font-size:12px;font-weight:700;letter-spacing:.5px;text-transform:uppercase;color:#087e83;}
.ds-lx-estimate {font-size:38px;line-height:1.15;font-weight:700;letter-spacing:-.5px;color:#172f46;margin:8px 0 4px;
  font-variant-numeric:tabular-nums;}
.ds-lx-sub {font-size:15px;color:#334b60;}
.ds-lx-scope {font-size:13px;color:#52667c;line-height:1.6;margin:8px 0 0;}
.ds-lx-role {display:inline-block;font-size:12px;font-weight:600;padding:4px 10px;border-radius:12px;margin:0 0 12px;
  background:#eef1f5;color:#52667c;}
.ds-lx-role-primary {background:#e1f1f1;color:#06686c;}
.ds-lx-role-secondary {background:#e8eef8;color:#34578f;}
.ds-lx-stats {display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:16px 0 18px;}
.ds-lx-stat {border:1px solid #e0e7ef;border-radius:6px;padding:12px 14px;background:#fbfcfe;}
.ds-lx-stat-label {font-size:12px;color:#64748b;}
.ds-lx-stat-value {font-size:24px;font-weight:700;color:#172f46;font-variant-numeric:tabular-nums;margin-top:4px;line-height:1.2;}
.ds-lx-stat-note {font-size:12px;color:#52667c;margin-top:3px;line-height:1.4;}
.ds-lx-limits {margin:0;padding-left:20px;}
.ds-lx-limits li {margin:7px 0;line-height:1.6;color:#334b60;max-width:90ch;}
.ds-lx-matrix .ds-lx-th-sub {display:block;font-weight:400;font-size:11px;color:#64748b;margin-top:2px;}
.ds-lx-matrix tr.ds-lx-group td {background:#f7f9fb;font-weight:600;color:#52667c;font-size:12px;}
.ds-lx-retro {color:#9b466a;font-weight:700;margin-left:2px;}
@media(max-width:720px){
 .ds-section{padding:18px 15px;}.ds-case-grid{grid-template-columns:1fr;}
 .ds-perf-row{grid-template-columns:125px minmax(50px,1fr) 58px;font-size:12px;gap:8px;}
 .ds-ci-wrap{display:none;}.ds-ci-mobile{display:block;}
 .ds-scroll-hint{display:block;font-size:12px;color:#64748b;margin:8px 0 2px;line-height:1.5;}
 .ds-table{font-size:12px;}.ds-table td,.ds-table th{padding:9px 7px;}
 .ds-hero h1{letter-spacing:-.7px;}.ds-hero{padding-top:12px;}
}
"""

CONDITION_NAMES = {
    "local_only": "StartLux alone",
    "resident_idle": "Both resident; StartLux only",
    "selected_cascade": "Frozen gain cascade",
    "qwen_only": "Qwen alone",
}

FALLBACK_NAMES = {"qwen": "Qwen 4B", "qwen4b": "Qwen 4B", "qwen9b": "Qwen 9B"}


def policy_label(row: dict) -> str:
    """Name both the routing family and the saved fallback configuration."""
    return f'{row["label"]} · {FALLBACK_NAMES[row["fallback"]]}'


def _text(value) -> str:
    return escape(str(value), quote=True)


def _number(value) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("Cannot display a non-finite evidence value")
    return number


def _percent(value, digits=2) -> str:
    return "Not available" if value is None else f"{100 * _number(value):.{digits}f}%"


def _signed(value, digits=3) -> str:
    return f"{_number(value):+.{digits}f}"


def _table(headers: list[str], rows: list[list[str]], *, classes: list[str] | None = None) -> str:
    """Cells are already escaped/formatted by callers; never pass raw evidence."""
    head = "".join(f'<th scope="col">{_text(h)}</th>' for h in headers)
    body = "".join(
        f'<tr class="{classes[i] if classes else ""}">'
        + "".join(f'<td{(" class=" + chr(34) + "ds-number" + chr(34)) if j else ""}>{v}</td>' for j, v in enumerate(row))
        + "</tr>"
        for i, row in enumerate(rows)
    )
    return f'<p class="ds-scroll-hint">Tables scroll horizontally.</p><div class="ds-table-wrap"><table class="ds-table"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def render_primary_comparison(experiments: list[dict]) -> str:
    """Render paired confidence intervals on a common pp axis, always including zero."""
    if not experiments:
        raise ValueError("No primary comparisons available")
    limit = max(0.5, max(abs(_number(exp["primary"][bound])) for exp in experiments for bound in ("lower_pp", "upper_pp", "estimate_pp")))
    limit = math.ceil(limit * 2) / 2
    x = lambda value: 505 + _number(value) / limit * 265
    height = 68 + len(experiments) * 75
    svg = [f'<svg class="ds-ci" viewBox="0 0 850 {height}" role="img" aria-label="Accuracy differences in percentage points with paired 95 percent confidence intervals; zero means no difference">',
           f'<line class="ds-zero" x1="505" x2="505" y1="12" y2="{height-48}"/>']
    rows, mobile = [], []
    for i, exp in enumerate(experiments):
        primary = exp["primary"]
        y = 32 + i * 75
        color = "#4467a1" if i % 2 == 0 else "#087e83"
        lo, hi, point = (x(primary[k]) for k in ("lower_pp", "upper_pp", "estimate_pp"))
        svg.extend([
            f'<text x="12" y="{y+4}" fill="#172f46" font-size="16" font-weight="600">{_text(exp["id"].upper())}</text>',
            f'<text x="12" y="{y+23}" fill="#52667c" font-size="12">{_signed(primary["estimate_pp"])} pp</text>',
            f'<line x1="{lo:.2f}" x2="{hi:.2f}" y1="{y}" y2="{y}" stroke="{color}" stroke-width="4"/>',
            f'<line x1="{lo:.2f}" x2="{lo:.2f}" y1="{y-7}" y2="{y+7}" stroke="{color}" stroke-width="2"/>',
            f'<line x1="{hi:.2f}" x2="{hi:.2f}" y1="{y-7}" y2="{y+7}" stroke="{color}" stroke-width="2"/>',
            f'<circle cx="{point:.2f}" cy="{y}" r="6" fill="{color}"/>',
        ])
        rows.append([_text(exp["id"].upper()), _text(primary["label"]), _signed(primary["estimate_pp"]) + " pp",
                     f'[{_signed(primary["lower_pp"])}, {_signed(primary["upper_pp"])}] pp'])
        # Use the identical common scale in a compact, fully visible mobile plot.
        mx = lambda value: 150 + _number(value) / limit * 128
        mlo, mhi, mpoint = (mx(primary[k]) for k in ("lower_pp", "upper_pp", "estimate_pp"))
        mobile.append(
            '<div class="ds-ci-mobile-item">'
            + f'<div class="ds-ci-mobile-label"><strong>{_text(exp["id"].upper())}</strong>{_signed(primary["estimate_pp"])} pp</div>'
            + f'<div class="ds-ci-mobile-interval">95% CI [{_signed(primary["lower_pp"])}, {_signed(primary["upper_pp"])}] pp</div>'
            + f'<svg viewBox="0 0 300 70" role="img" aria-label="{_text(exp["id"].upper())} primary accuracy difference with paired 95 percent confidence interval; zero means no difference">'
            + '<line class="ds-zero" x1="150" x2="150" y1="8" y2="43"/>'
            + f'<line x1="{mlo:.2f}" x2="{mhi:.2f}" y1="26" y2="26" stroke="{color}" stroke-width="4"/>'
            + f'<line x1="{mlo:.2f}" x2="{mlo:.2f}" y1="19" y2="33" stroke="{color}" stroke-width="2"/>'
            + f'<line x1="{mhi:.2f}" x2="{mhi:.2f}" y1="19" y2="33" stroke="{color}" stroke-width="2"/>'
            + f'<circle cx="{mpoint:.2f}" cy="26" r="5" fill="{color}"/>'
            + ''.join(f'<text x="{mx(value):.2f}" y="60" text-anchor="middle" fill="#52667c" font-size="13">{value:+g} pp</text>' for value in (-limit, 0, limit))
            + '</svg></div>')
    for value in (-limit, 0, limit):
        svg.append(f'<text x="{x(value):.2f}" y="{height-30}" text-anchor="middle" fill="#52667c" font-size="13">{value:+g} pp</text>')
    svg.append(f'<text x="505" y="{height-8}" text-anchor="middle" fill="#52667c" font-size="12">Candidate accuracy minus frozen confidence policy</text></svg>')
    crosses = all(_number(e["primary"]["lower_pp"]) <= 0 <= _number(e["primary"]["upper_pp"]) for e in experiments)
    interpretation = "Both intervals include zero; neither primary comparison establishes an improvement." if len(experiments) == 2 and crosses else "An interval containing zero does not establish improvement or equivalence."
    return '<section class="ds-section"><h2>Does learned routing improve accuracy?</h2>' + f'<p>{interpretation}</p><div class="ds-ci-wrap">' + "".join(svg) + '</div><div class="ds-ci-mobile">' + ''.join(mobile) + '</div>' + _table(["Study", "Prespecified comparison", "Difference", "95% paired interval"], rows) + '<p class="ds-caption">V2 and V3 are Studies 2 and 3 of the report. Each interval comes from its own task and holdout, and the two are not pooled. Positive values favor the candidate, and the intervals come from the saved paired cluster bootstrap.</p></section>'


# The Lab's V1-V3 labels are the report's Studies 1-3.
STUDY_NAMES = {"v1": "Study 1 · V1", "v2": "Study 2 · V2", "v3": "Study 3 · V3"}


def _short_title(title) -> str:
    """Bundle titles start with their V label ("V2 · Fresh SQuAD answerability"), which the Study column already shows."""
    head, sep, rest = str(title).partition(" · ")
    return rest if sep and head.upper() in {"V1", "V2", "V3"} else str(title)


def render_overview(data: dict, v1: dict, followups: dict | None = None, budget: dict | None = None,
                    learnability: dict | None = None) -> str:
    experiments = [data["experiments"][key] for key in ("v2", "v3")]
    v1_count = sum(int(v) for v in v1["metrics"]["prediction_counts"].values())
    rows = [[STUDY_NAMES["v1"], "CLINC and SQuAD answerability", f"{v1_count:,}", "Frozen model quality, calibration and measured service performance"]]
    rows += [[_text(STUDY_NAMES.get(e["id"], str(e["id"]).upper())), _text(_short_title(e["title"])), f'{int(e["formal_predictions"]):,}',
              f'{int(e["n"]):,} held-out inputs; saved policies and evaluation'] for e in experiments]
    total = v1_count + sum(int(e["formal_predictions"]) for e in experiments)
    later = (" Study 4 and the follow-ups are summarized below, and each has its own tab." if learnability is not None
             else " The follow-ups are summarized below and in their own tabs." if followups is not None or budget is not None else "")
    intro = '<section class="ds-section"><h2>Studies 1–3: the three original experiments</h2>' + _table(["Study", "Question", "Formal predictions", "Evidence"], rows)
    intro += (f'<p class="ds-caption">{total:,} formal model predictions across these three studies; smoke checks and serving requests '
              f'are counted separately.{later} This viewer reads recorded evidence and makes no model calls.</p></section>')
    if learnability is not None:
        from .learnability_view import render_study4_overview
        intro += render_study4_overview(learnability)
    if followups is not None:
        from .followup_view import render_followup_overview
        intro += render_followup_overview(followups)
    if budget is not None:
        from .serving_budget_view import render_budget_overview
        intro += render_budget_overview(budget)
    return render_primary_comparison(experiments) + intro


STUDY_INTROS = {
    "v2": ("Study 2 of the report. StartLux-4B answers each of 4,000 SQuAD 2.0 questions from articles that no earlier split "
           "used, and a frozen router decides whether to hand the question to Qwen3.5-4B. The prespecified comparison is "
           "gain-aware routing against confidence routing at a 10% validation budget."),
    "v3": ("Study 3 of the report. StartLux-4B answers each of the 3,200 official ANLI test items, and frozen routers decide "
           "whether to hand an item to Qwen3.5-4B or Qwen3.5-9B. The prespecified comparison is positive-gain routing against "
           "confidence routing with the 9B fallback."),
}


def render_experiment(exp: dict) -> str:
    direct = [[_text(r["label"]), f'{int(r["correct"]):,} / {int(r["n"]):,}', _percent(r["accuracy"])] for r in exp["direct"]]
    policy_rows, classes = [], []
    for row in exp["policies"]:
        role = "Primary candidate" if row["is_primary_candidate"] else "Primary reference" if row["is_primary_reference"] else "Secondary description"
        policy_rows.append([
            _text(policy_label(row)) + f'<span class="ds-policy-role">{role}</span>',
            _percent(row["accuracy"]),
            f'{int(row["deferrals"]):,} ({_percent(row["deferral_rate"])})',
            str(int(row["rescue"])), str(int(row["harm"])),
        ])
        classes.append("ds-primary" if row["is_primary_candidate"] else "")
    primary = exp["primary"]
    candidate = next(r for r in exp["policies"] if r["id"] == primary["candidate_id"])
    reference = next(r for r in exp["policies"] if r["id"] == primary["reference_id"])
    notes = ('<h3>Notes recorded with this study</h3><ul>' + ''.join(f'<li>{_text(n)}</li>' for n in exp["notes"]) + '</ul>'
             if exp.get("notes") else '')
    zero = ''
    if candidate["deferrals"] == 0:
        zero = '<div class="ds-callout"><strong>The primary candidate chose no handoffs.</strong><br>Its saved decisions equal the local model. Fallback predictions were still collected independently during the experiment.</div>'
    budget = '<section class="ds-section"><h2>Validation budget and actual holdout routing</h2>'
    budget += '<p>Each frozen policy decides one input at a time, so its validation budget is not a guaranteed holdout cap.</p>'
    budget += _table(["Frozen policy", "Validation handoffs", "Holdout handoffs"], [
        [_text(policy_label(row)), _percent(row["validation_deferral_rate"], 3), _percent(row["deferral_rate"], 3)]
        for row in (candidate, reference)]) + '</section>'
    intro = STUDY_INTROS.get(exp["id"])
    return (f'<section class="ds-section"><h2>{_text(exp["title"])}</h2>'
            + (f'<p>{_text(intro)}</p>' if intro else '')
            + f'<p>{int(exp["n"]):,} held-out inputs. Policy accuracy below uses the same saved holdout; rescued and harmed '
            'inputs are counted against the local model\'s own prediction.</p>'
            + zero + '<h3>Direct models</h3>' + _table(["Model", "Correct", "Accuracy"], direct)
            + '<h3>Frozen policies</h3>' + _table(["Policy", "Accuracy", "Handoffs", "Rescued", "Harmed"], policy_rows, classes=classes)
            + notes + '</section>' + budget)


def render_performance(exp: dict, offered_rate: float | None = None, followup_hint: bool = False) -> str:
    perf = exp["performance"]
    title = '<section class="ds-section"><h2>Measured service performance</h2>'
    if not perf["measured"]:
        hint = ('<p>A separate follow-up on 2026-11-09 measured StartLux-9B and a StartLux-4B → Qwen3.5-9B cascade under load on the same ANLI test; '
                'see the Follow-ups tab. It does not change this study’s frozen evidence.</p>') if followup_hint else ''
        return title + '<div class="ds-callout ds-uncertain"><strong>No co-resident performance measurement in this study.</strong><br>' + _text(perf["note"]) + '</div>' + hint + '</section>'
    rows = perf["rows"]
    if offered_rate is None:
        offered_rate = min(_number(r["offered_rate"]) for r in rows)
    selected = [r for r in rows if _number(r["offered_rate"]) == _number(offered_rate)]
    if not selected:
        raise ValueError("No saved performance measurement at this offered rate")
    maximum = max(1.0, *(_number(r["goodput_mean"]) for r in selected), _number(offered_rate))
    bars = []
    table = []
    for row in selected:
        label = CONDITION_NAMES.get(row["condition"], row["condition"].replace("_", " "))
        val = _number(row["goodput_mean"])
        bars.append(f'<div class="ds-perf-row"><span>{_text(label)}</span><div class="ds-perf-track" aria-hidden="true"><span style="width:{max(0,min(100,val/maximum*100)):.3f}%"></span></div><span class="ds-perf-number">{val:.3f}/s</span></div>')
        table.append([_text(label), f'{val:.3f}', f'{_number(row["goodput_min"]):.3f}–{_number(row["goodput_max"]):.3f}', str(int(row["repetitions"]))])
    ranges = '' if 'confidence interval' in str(perf["note"]) else ' Ranges span the repeats and are not confidence intervals.'
    return title + f'<p>Offered load: {_number(offered_rate):g} requests/s. Goodput counts requests completed within 500 ms of their scheduled arrival.</p>' + ''.join(bars) + _table(["Deployment", "Mean goodput /s", "Repeat range /s", "Repeats"], table) + f'<p class="ds-caption">{_text(perf["note"])}{ranges} The serving workload drew its inputs from a different pool than the quality holdout.</p></section>'


def replay_case(exp: dict, sample_id: str, policy_id: str) -> dict:
    """Select recorded case and route; never fit or reevaluate a threshold."""
    case = next((c for c in exp["cases"] if c["sample_id"] == sample_id), None)
    policy = next((p for p in exp["policies"] if p["id"] == policy_id), None)
    if case is None or policy is None:
        raise ValueError("Select a case and policy from the saved experiment")
    if policy_id not in case["routes"]:
        raise ValueError("No saved route for this case and policy")
    fallback = case["fallbacks"].get(policy["fallback"])
    if fallback is None:
        raise ValueError("The selected fallback prediction is missing")
    return {"experiment": exp["id"], "case": case, "policy": policy, "route": case["routes"][policy_id], "fallback": fallback}


def render_case(result: dict) -> str:
    case, policy, route, fallback = (result[k] for k in ("case", "policy", "route", "fallback"))
    local = case["local"]
    probabilities = ''.join(
        f'<div class="ds-prob"><div class="ds-prob-label"><span>{_text(label)}</span><span>{_percent(value)}</span></div><div class="ds-prob-track"><span style="width:{max(0,min(100,_number(value)*100)):.3f}%"></span></div></div>'
        for label, value in (local.get("probabilities") or {}).items())
    path = "Use the fallback prediction" if route["deferred"] else "Keep the local prediction"
    correct = "Correct" if route["correct"] else "Incorrect"
    result_class = "ds-correct" if route["correct"] else "ds-wrong"
    return ('<section class="ds-section"><div class="ds-case-grid"><div><h2>Saved input</h2>'
            + f'<div class="ds-input">{_text(case["state"])}</div><p class="ds-case-meta">Sample {_text(case["sample_id"])}<br>Reference label: {_text(case["gold"])}</p></div>'
            + '<div><h2>Frozen decision path</h2>'
            + f'<p>{_text(local["label"])} predicts <strong>{_text(local["prediction"])}</strong>.<br>Saved confidence: {_percent(local.get("confidence"))}</p>'
            + probabilities + f'<div class="ds-route {result_class}"><strong>{path}</strong>{_text(policy_label(policy))}<br>Final label: <b>{_text(route["final_prediction"])}</b><br>{correct}; {_text(route["outcome"]).replace("_", " ")}</div>'
            + f'<p>{_text(fallback["label"])} independently predicts <strong>{_text(fallback["prediction"])}</strong>. '
            + ('This saved policy used that output.' if route["deferred"] else 'This saved policy did not use that output.')
            + '</p><p class="ds-caption">Qwen returns a label without probabilities. These outputs were recorded during the study; nothing here calls a model.</p></div></div></section>')


def show_case(exp: dict, sample_id: str, policy_id: str) -> tuple[str, dict]:
    result = replay_case(exp, sample_id, policy_id)
    return render_case(result), result


def _experiment_tab(gr, exp: dict, followup_hint: bool = False):
    gr.HTML(render_experiment(exp))
    if exp["performance"]["measured"]:
        rates = sorted({_number(row["offered_rate"]) for row in exp["performance"]["rows"]})
        rate = gr.Radio(choices=[(f"{r:g} requests/s", r) for r in rates], value=rates[-1], label="Measured offered load")
        perf = gr.HTML(render_performance(exp, rates[-1]))
        rate.change(lambda value: render_performance(exp, float(value)), rate, perf, api_name=f'{exp["id"]}_performance')
    else:
        gr.HTML(render_performance(exp, followup_hint=followup_hint))
    gr.Markdown("### Follow a saved handoff")
    gr.Markdown(exp["case_note"])
    initial_case = exp["cases"][0]["sample_id"]
    initial_policy = exp["primary"]["candidate_id"]
    with gr.Row():
        cases = gr.Dropdown(choices=[(f'{c["selection_reason"]} | {c["sample_id"]}', c["sample_id"]) for c in exp["cases"]], value=initial_case, label="Illustrative case", scale=3)
        policy = gr.Dropdown(choices=[(policy_label(p), p["id"]) for p in exp["policies"]], value=initial_policy, label="Saved policy", scale=2)
    first = show_case(exp, initial_case, initial_policy)
    panels = gr.HTML(first[0])
    with gr.Accordion("Saved case and evidence identities", open=False):
        trace = gr.JSON(first[1], label="Normalized recorded decision")
        gr.JSON(exp["provenance"], label="Source hashes")
    callback = lambda sample, chosen: show_case(exp, sample, chosen)
    cases.change(callback, [cases, policy], [panels, trace], api_name=f'{exp["id"]}_case')
    policy.change(callback, [cases, policy], [panels, trace], api_name=f'{exp["id"]}_policy')


def _scope(followups: bool, learnability: bool, budget: bool = False) -> tuple[str, str]:
    """Header scope and lead; without the learnability or budget-serving bundle both stay exactly as before."""
    if budget:
        parts = ["V1–V3"] + [part for part, present in (("follow-up", followups), ("learnability", learnability)) if present]
        scope = ", ".join(parts) + " and budget-serving evidence"
        studies = ["their follow-ups"] if followups else []
        studies += ["an ANLI study of learned routing"] if learnability else []
        studies += ["an online budget follow-up"]
        lead = "three completed experiments, " + ", ".join(studies[:-1]) + " and " + studies[-1] if len(studies) > 1 \
            else "three completed experiments and " + studies[0]
        return scope, lead
    if learnability:
        scope = "V1–V3, follow-up and learnability evidence" if followups else "V1–V3 and learnability evidence"
        lead = ("three completed experiments, their follow-ups and an ANLI study of learned routing" if followups
                else "three completed experiments and an ANLI study of learned routing")
    else:
        scope = "V1–V3 and follow-up evidence" if followups else "V1–V3 evidence"
        lead = "three completed experiments" + (" and their follow-ups" if followups else "")
    return scope, lead


# Hero lead for the full report configuration (every optional bundle loaded, as scripts/run_lab.sh does).
FULL_LEAD = ("A decision model answers each input in one forward pass, and a cascade can hand the uncertain ones to a generative "
             "LLM or a larger decision model. These pages show, from recorded results, what each handoff fixed, what it broke and "
             "what serving it cost across the report's four studies and their follow-ups. The V1–V3 tabs are Studies 1–3 of the "
             "report, and ANLI learnability is Study 4.")


def create_app(bundle_dir: Path | str, v1_bundle_dir: Path | str, followup_bundle_dir: Path | str | None = None,
               learnability_bundle_dir: Path | str | None = None, budget_bundle_dir: Path | str | None = None,
               serving_animation_root: Path | str | None = None):
    """Create the viewer without serving, fitting, opening a browser or calling models.

    ``serving_animation_root`` is the repository root whose tracked serving reports feed the optional
    Serving animation tab; without it the tabs stay exactly as before."""
    os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")
    try:
        import gradio as gr
    except ImportError as exc:
        raise RuntimeError("Install the Lab dependency: pip install 'gradio==6.31.0'") from exc
    from .evidence import load_bundle
    data = load_bundle(bundle_dir)
    v1 = load_v1_bundle(v1_bundle_dir)
    followups = None
    if followup_bundle_dir is not None:
        from .followups import load_bundle as load_followups
        from .followup_view import followup_tab
        followups = load_followups(followup_bundle_dir)
    learnability = None
    if learnability_bundle_dir is not None:
        from .learnability import load_bundle as load_learnability
        from .learnability_view import learnability_tab, matrix_tab
        learnability = load_learnability(learnability_bundle_dir)
    budget = None
    if budget_bundle_dir is not None:
        from .serving_budget import load_bundle as load_budget
        from .serving_budget_view import budget_tab
        budget = load_budget(budget_bundle_dir)
    serving = None
    if serving_animation_root is not None:
        from .serving_animation import load_data as load_serving, serving_animation_tab
        serving = load_serving(serving_animation_root)
    original = create_v1_app(v1_bundle_dir)
    scope, lead = _scope(followups is not None, learnability is not None, budget is not None)
    with gr.Blocks(title=f"Decision Lab | {scope}", analytics_enabled=False, delete_cache=(3600, 3600)) as app:
        full = followups is not None and learnability is not None and budget is not None
        lead_text = FULL_LEAD if full else 'Compare the quality gained, the errors introduced, and the service cost across ' + lead + '.'
        gr.HTML('<header class="ds-hero"><div class="ds-brand">Decision Lab</div><h1>When is a handoff worth it?</h1><p>'
                + lead_text + f'</p><div class="ds-status">Recorded {scope}. CPU only. No model calls.</div></header>')
        # When the animation is on, it is the first tab and the page a visitor sees on opening the link.
        with gr.Tabs(selected="serving_animation" if serving is not None else "overview"):
            if serving is not None:
                with gr.Tab("Serving animation", id="serving_animation"):
                    serving_animation_tab(gr, serving)
            with gr.Tab("Overview", id="overview"):
                gr.HTML(render_overview(data, v1, followups, budget, learnability))
            with gr.Tab("V2 · SQuAD", id="v2"):
                _experiment_tab(gr, data["experiments"]["v2"])
            with gr.Tab("V3 · ANLI", id="v3"):
                _experiment_tab(gr, data["experiments"]["v3"], followup_hint=followups is not None)
            if followups is not None:
                with gr.Tab("Follow-ups", id="followups"):
                    followup_tab(gr, followups)
            if learnability is not None:
                with gr.Tab("ANLI learnability", id="learnability"):
                    learnability_tab(gr, learnability, refit=None if budget is None else budget["refit"])
            if budget is not None:
                with gr.Tab("Budget serving", id="budget_serving"):
                    budget_tab(gr, budget)
            if learnability is not None:
                with gr.Tab("Direct accuracy", id="direct_accuracy"):
                    matrix_tab(gr, learnability)
            with gr.Tab("V1 replay", id="v1"):
                gr.Markdown("This is the original viewer for Study 1 (V1), shown as released. It follows saved CLINC and SQuAD cases "
                            "through StartLux-4B or Kev-4B with Qwen3.5-4B as the fallback, lets you move an exploratory threshold over "
                            "data the study had already scored, and shows the closed-loop serving benchmark. Exploring here changes no "
                            "frozen result, and the counts in its footer cover Study 1 only.")
                original.render()
        gr.HTML('<footer class="ds-footer">Formal policies and intervals come from saved evaluations, and serving values come from accepted measurements at the tested loads. The V1 policy sandbox recomputes exploratory metrics from recorded predictions. Illustrative cases were chosen by their known outcomes, so they show possible paths without estimating how often each occurs. Controls leave every frozen study unchanged.</footer>')
    app._decision_lab_original = original  # Keep original callback export files alive.
    app.queue(max_size=16, default_concurrency_limit=1)
    return app


def launch(bundle_dir: Path | str, v1_bundle_dir: Path | str, host: str = "127.0.0.1", port: int = 7860,
           followup_bundle_dir: Path | str | None = None, learnability_bundle_dir: Path | str | None = None,
           budget_bundle_dir: Path | str | None = None, serving_animation_root: Path | str | None = None):
    if host not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("The evidence viewer binds to localhost only")
    app = create_app(bundle_dir, v1_bundle_dir, followup_bundle_dir, learnability_bundle_dir, budget_bundle_dir,
                     serving_animation_root)
    import gradio as gr
    theme = gr.themes.Base(primary_hue="teal", neutral_hue="slate", radius_size="sm",
                           font=("Aptos", "Trebuchet MS", "Arial", "sans-serif"))
    return app.launch(server_name=host, server_port=port, share=False, inbrowser=False,
                      css=CSS, theme=theme, footer_links=[], show_error=False,
                      enable_monitoring=False, mcp_server=False, pwa=False)
