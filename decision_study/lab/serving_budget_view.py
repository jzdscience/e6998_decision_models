"""Budget-serving page of the CPU Decision Lab: measured online-budget evidence only.

Every value comes from the validated portable budget-serving bundle. The two selectors pick one of the
four measured offered rates and one of the two measured SLOs; any other value raises instead of being
interpolated, and nothing is scheduled, simulated or called. Ranges are the spread of three repeats and
are not confidence intervals. Timely-correct rates are counts over a 120 s window, so they are printed with
three decimals, where a count divided by 120 can never fall on a rounding tie. No model calls.
"""
from __future__ import annotations

import math

from .app import _number, _text
from .learnability_view import HALO, MINUS, _grid, _stat

LABELS = {"direct4b": "Direct StartLux-4B", "direct9b": "Direct StartLux-9B", "threshold": "Threshold cascade",
          "budget": "Budget cascade, 10% cap", "random": "Random handoff, 10% cap"}
SHORT = {"direct4b": "4B alone", "direct9b": "9B alone", "threshold": "Threshold", "budget": "Budget 10%",
         "random": "Random 10%"}
RULES = {
    "direct4b": "StartLux-4B answers every admitted request; StartLux-9B is never called.",
    "direct9b": "StartLux-9B answers every admitted request.",
    "threshold": "StartLux-4B first; StartLux-9B whenever the frozen router's gain reaches its threshold, with no cap.",
    "budget": "The same threshold candidates, each needing a permit under the causal 10% cap.",
    "random": "Each valid StartLux-4B answer is flagged with probability 0.10 and needs a permit under the same cap.",
}
# Blue, green and yellow keep the follow-up page's meaning (4B, 9B, uncapped cascade); orange and grey are new,
# and every deployment also has its own marker shape and a text label.
STYLE = {"direct4b": ("#2a78d6", "circle"), "direct9b": ("#008300", "square"), "threshold": ("#eda100", "diamond"),
         "budget": ("#eb6834", "triangle"), "random": ("#6b7785", "triangle-down")}
INK, INK2, MUTED, GRID, CAP = "#172f46", "#52667c", "#7a8da3", "#e0e7ef", "#b07a2a"
SLO_LABELS = {500: "500 ms (primary)", 1000: "1,000 ms (secondary)"}
SHOWN_CONTRASTS = ("budget - direct4b", "budget - direct9b", "budget - random", "budget - threshold", "direct9b - direct4b")
DEFAULT = (40, 500)


# Formatting --------------------------------------------------------------------------------------

def _rate(value) -> str:
    return f"{_number(value):.3f}"


def _signed(value, digits=3) -> str:
    text = f"{_number(value):+.{digits}f}"
    return f"{0:.{digits}f}" if float(text) == 0 else text.replace("-", MINUS)


def _pct(value, digits=1) -> str:
    return f"{100 * _number(value):.{digits}f}%"


def _ms(value) -> str:
    value = _number(value)
    return f"{value:.2f} ms" if value < 10 else f"{value:.1f} ms" if value < 100 else f"{value:,.0f} ms"


def _span(stats: dict, fmt) -> str:
    """Median with the repeat range below it; a range that rounds to one value is printed once."""
    low, high = fmt(stats["min"]), fmt(stats["max"])
    spread = low if low == high else f"{low}–{high}"
    return f'{fmt(stats["median"])} <span class="ds-policy-role">{spread}</span>'


def _range_text(low, high, fmt) -> str:
    return fmt(low) if fmt(low) == fmt(high) else f"{fmt(low)}–{fmt(high)}"


def _contrast_label(contrast: str) -> str:
    a, b = contrast.split(" - ")
    return f"{LABELS[a]} {MINUS} {LABELS[b]}"


# Selection ---------------------------------------------------------------------------------------

def _measured(value, allowed, what: str) -> int:
    """Accept only a measured setting; never snap or interpolate to a neighbour."""
    number = None
    if not isinstance(value, bool):
        try:
            number = float(value)
        except (TypeError, ValueError):
            number = None
    if number is None or not math.isfinite(number) or not number.is_integer() or int(number) not in allowed:
        raise ValueError(f"No measured result for this selection: {what} {value!r} was not part of the study")
    return int(number)


def select(data: dict, rate, slo) -> tuple[int, int]:
    design = data["design"]
    return _measured(rate, design["rates"], "offered rate"), _measured(slo, design["slos_ms"], "SLO")


def _goodput(data: dict, condition: str, rate: int, slo: int) -> dict:
    return data["summary"][condition][str(rate)][f"timely_correct_per_second_{slo}"]


# Charts ------------------------------------------------------------------------------------------

def _marker(shape: str, x: float, y: float, size: float, color: str) -> str:
    if shape == "square":
        return f'<rect x="{x - size:.2f}" y="{y - size:.2f}" width="{2 * size:.2f}" height="{2 * size:.2f}" fill="{color}" stroke="#ffffff" stroke-width="1.5"/>'
    if shape == "diamond":
        d = size * 1.3
        return f'<polygon points="{x:.2f},{y - d:.2f} {x + d:.2f},{y:.2f} {x:.2f},{y + d:.2f} {x - d:.2f},{y:.2f}" fill="{color}" stroke="#ffffff" stroke-width="1.5"/>'
    if shape in ("triangle", "triangle-down"):
        d, sign = size * 1.3, (1 if shape == "triangle" else -1)
        return (f'<polygon points="{x:.2f},{y - sign * d:.2f} {x + d:.2f},{y + sign * d * 0.8:.2f} {x - d:.2f},{y + sign * d * 0.8:.2f}" '
                f'fill="{color}" stroke="#ffffff" stroke-width="1.5"/>')
    return f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{size:.2f}" fill="{color}" stroke="#ffffff" stroke-width="1.5"/>'


def _goodput_chart(data: dict, rate: int, slo: int) -> str:
    """One row per deployment: the three repeats, their range and the median, against the offered rate."""
    rows = [(c, _goodput(data, c, rate, slo)) for c in data["design"]["conditions"]]
    top = max(float(rate), *(_number(v) for _, s in rows for v in s["repeats"]))
    x0, x1 = 250.0, 690.0
    x = lambda value: x0 + _number(value) / top * (x1 - x0)
    height = 58 + 50 * len(rows)
    svg = [f'<svg class="ds-dot-chart" viewBox="0 0 860 {height}" role="img" aria-label="Timely-correct answers within {slo} ms '
           f'per second at {rate} requests per second for five deployments; each row shows three repeats, their range and the median">',
           f'<line x1="{x(rate):.2f}" x2="{x(rate):.2f}" y1="16" y2="{height - 40}" stroke="{GRID}" stroke-width="2"/>',
           f'<text x="{x(rate):.2f}" y="12" text-anchor="middle" fill="{MUTED}" font-size="12">offered {rate}/s</text>']
    for i, (condition, s) in enumerate(rows):
        y = 40 + 50 * i
        color, shape = STYLE[condition]
        svg.append(f'<text x="12" y="{y + 5}" fill="{INK}" font-size="14" font-weight="600">{_text(LABELS[condition])}</text>')
        svg.append(f'<line x1="{x(s["min"]):.2f}" x2="{x(s["max"]):.2f}" y1="{y}" y2="{y}" stroke="{color}" stroke-width="2"/>')
        for value in s["repeats"]:
            svg.append(f'<circle cx="{x(value):.2f}" cy="{y}" r="3.5" fill="{color}" stroke="#ffffff" stroke-width="1"/>')
        svg.append(_marker(shape, x(s["median"]), y, 7, color))
        svg.append(f'<text x="{x1 + 26}" y="{y + 5}" fill="{INK}" font-size="13" {HALO}>{_rate(s["median"])}/s</text>')
    axis_y = height - 26
    svg.append(f'<line x1="{x0}" x2="{x1}" y1="{axis_y - 12}" y2="{axis_y - 12}" stroke="{GRID}" stroke-width="1"/>')
    for tick in (0, top / 2, top):
        svg.append(f'<text x="{x(tick):.2f}" y="{axis_y + 4}" text-anchor="middle" fill="{INK2}" font-size="12">{tick:g}</text>')
    svg.append(f'<text x="{(x0 + x1) / 2:.2f}" y="{height - 4}" text-anchor="middle" fill="{INK2}" font-size="12">'
               f'Timely-correct answers within {slo:,} ms per second</text></svg>')
    return '<p class="ds-scroll-hint">Charts scroll horizontally.</p><div class="ds-table-wrap">' + "".join(svg) + "</div>"


def _attempts_chart(data: dict, rate: int) -> str:
    """StartLux-9B attempts per offer for the three cascades; the 10% line binds only the two capped ones."""
    paired, capped = data["design"]["paired"], data["design"]["capped"]
    rows = [(c, data["accounting"][c][str(rate)]["attempts_per_offer"]) for c in paired]
    top = 0.30
    if max(_number(v) for _, s in rows for v in s["repeats"]) > top:
        raise ValueError("A cascade's StartLux-9B attempts per offer exceed the chart scale")
    x0, x1 = 250.0, 690.0
    x = lambda value: x0 + _number(value) / top * (x1 - x0)
    height = 64 + 50 * len(rows)
    cap = 1 / 10
    svg = [f'<svg class="ds-dot-chart" viewBox="0 0 860 {height}" role="img" aria-label="StartLux-9B attempts per offer at {rate} '
           'requests per second for the threshold, budget and random cascades, with the 10 percent cap that binds budget and random">',
           f'<line x1="{x(cap):.2f}" x2="{x(cap):.2f}" y1="20" y2="{height - 40}" stroke="{CAP}" stroke-width="1.5" stroke-dasharray="6 4"/>',
           f'<text x="{x(cap) + 6:.2f}" y="15" fill="#8a5d1c" font-size="12">10% cap, budget and random only</text>']
    for i, (condition, s) in enumerate(rows):
        y = 46 + 50 * i
        color, shape = STYLE[condition]
        note = "cap applies" if condition in capped else "no cap"
        svg.append(f'<text x="12" y="{y + 1}" fill="{INK}" font-size="14" font-weight="600">{_text(LABELS[condition])}</text>')
        svg.append(f'<text x="12" y="{y + 18}" fill="{INK2}" font-size="12">{note}</text>')
        svg.append(f'<line x1="{x(s["min"]):.2f}" x2="{x(s["max"]):.2f}" y1="{y}" y2="{y}" stroke="{color}" stroke-width="2"/>')
        for value in s["repeats"]:
            svg.append(f'<circle cx="{x(value):.2f}" cy="{y}" r="3.5" fill="{color}" stroke="#ffffff" stroke-width="1"/>')
        svg.append(_marker(shape, x(s["median"]), y, 7, color))
        svg.append(f'<text x="{x1 + 26}" y="{y + 5}" fill="{INK}" font-size="13">{_number(s["median"]):.3f}</text>')
    axis_y = height - 26
    svg.append(f'<line x1="{x0}" x2="{x1}" y1="{axis_y - 12}" y2="{axis_y - 12}" stroke="{GRID}" stroke-width="1"/>')
    for tick in (0, 0.1, 0.2, 0.3):
        svg.append(f'<text x="{x(tick):.2f}" y="{axis_y + 4}" text-anchor="middle" fill="{INK2}" font-size="12">{tick:.1f}</text>')
    svg.append(f'<text x="{(x0 + x1) / 2:.2f}" y="{height - 4}" text-anchor="middle" fill="{INK2}" font-size="12">'
               'StartLux-9B attempts per offer, rejected offers included</text></svg>')
    return '<p class="ds-scroll-hint">Charts scroll horizontally.</p><div class="ds-table-wrap">' + "".join(svg) + "</div>"


# Sections ----------------------------------------------------------------------------------------

def render_intro(data: dict) -> str:
    study, totals, design = data["study"], data["totals"], data["design"]
    router = study["router"]
    memory = lambda c: " + ".join(f"{v:.2f}" for v in study["memory"][c].values())
    rows = [[_text(LABELS[c]) + f'<span class="ds-policy-role">{_text(RULES[c])}</span>', memory(c)] for c in design["conditions"]]
    budget_low = min(_number(data["accounting"]["budget"][str(r)]["attempts_per_offer"]["min"]) for r in design["rates"])
    budget_high = max(_number(data["accounting"]["budget"][str(r)]["attempts_per_offer"]["max"]) for r in design["rates"])
    stats = "".join([
        _stat("Scheduled offers", f'{totals["offers"]:,}', f'{totals["cells"]} cells: 5 deployments × 4 rates × 3 repeats'),
        _stat("Client rejections", f'{totals["client_rejected"]:,}',
              f'all at {", ".join(str(r) for r in totals["rejecting_rates"])} requests/s, each with 64 requests in flight'),
        _stat("Errors and 30 s timeouts", f'{totals["errors"] + totals["deadlines"]:,}', "every admitted request was answered; some missed the SLO"),
        _stat("Budget cascade, 9B attempts", f"{budget_low:.3f}–{budget_high:.3f}", "per offer in the 12 budget cells (cap 0.100)"),
    ])
    return (
        '<section class="ds-section"><h2>Online 10% budget for StartLux-9B calls</h2>'
        '<div class="ds-lx-role ds-lx-role-secondary">Retrospective service comparison · 1,737 already-evaluated inputs</div>'
        f'<p>In Study 4 the frozen threshold of the front-feature router for the StartLux-4B → StartLux-9B cascade handed off '
        f'{router["eligible_dev_threshold_deferred"]} of the '
        f'{study["inputs"]:,} eligible dev inputs offline '
        f'({100 * router["eligible_dev_threshold_deferred"] / study["inputs"]:.2f}%), although it had handed off '
        f'{router["selection_deferred"]} of {router["selection_count"]} selection inputs. This follow-up served that frozen router live with and without a causal cap '
        'on StartLux-9B calls. The router and threshold were chosen after Study 4\'s results had been viewed, and every request reuses '
        'one of the same 1,737 inputs, so these measurements describe the service trade-off of a retrospectively selected '
        'candidate and add no new quality confirmation.</p>'
        f'<div class="ds-lx-stats">{stats}</div>'
        + _grid(["Deployment and call rule", "GPU memory share"], rows, {1})
        + f'<p class="ds-caption">All five deployments ran on one NVIDIA L40S, each cell on freshly started services. Requests arrive as a Poisson process for {study["window_seconds"]} s per cell; within '
          'each repeat and rate the five deployments share one arrival trace and input order. The client has '
          f'{study["client_workers"]} workers and admits at most {study["max_in_flight"]} requests in flight, every engine is capped at '
          f'{study["max_num_seqs"]} sequences, and each model call gets one HTTP attempt. Timely-correct answers per second count the '
          'offers scheduled in the window whose correct answer completed within the SLO, measured from scheduled arrival with client '
          'queueing included, divided by the window. The independent audit recomputed every value from raw traces, budget ledgers '
          f'and gold ({data["audit"]["checks"]:,} checks, status {_text(data["audit"]["status"])}).</p></section>')


def render_rate(data: dict, rate, slo) -> str:
    """The selected measured group: five deployments at one rate and one SLO."""
    rate, slo = select(data, rate, slo)
    design, summary = data["design"], data["summary"]
    conditions = design["conditions"]
    metric = f"timely_correct_per_second_{slo}"
    best = max(conditions, key=lambda c: _number(_goodput(data, c, rate, slo)["median"]))
    vs4, vs9 = (data["paired"][k][str(rate)][metric]["repeats"] for k in ("budget - direct4b", "budget - direct9b"))
    sentence = (f'At {rate} requests/s, {_text(LABELS[best])} had the highest median, '
                f'{_rate(_goodput(data, best, rate, slo)["median"])} timely-correct answers per second within {slo:,} ms. '
                'On the same arrivals the budget cascade returned '
                f'{", ".join(_signed(v) for v in vs4)} per second relative to direct StartLux-4B and '
                f'{", ".join(_signed(v) for v in vs9)} relative to direct StartLux-9B (repeats r0, r1, r2).')
    rejecting = [c for c in conditions if _number(summary[c][str(rate)]["client_rejected_fraction"]["max"]) > 0]
    table = []
    for c in conditions:
        s = summary[c][str(rate)]
        memory = " + ".join(f"{v:.2f}" for v in data["study"]["memory"][c].values())
        table.append([
            _text(LABELS[c]), memory, _span(s[metric], _rate),
            " / ".join(_rate(v) for v in s[metric]["repeats"]),
            _span(s["accuracy_successful"], lambda v: _pct(v, 2)),
            _pct(s["correct_per_offer"]["median"]),
            _span(s["client_rejected_fraction"], _pct),
            _ms(s["client_queue_p50_ms"]["median"]),
            _ms(s["latency_p95_ms"]["median"]),
            f'{_number(s["startlux9b_attempts_per_offer"]["median"]):.3f}',
        ])
    worker_budget = data["study"]["client_workers"] * 1000 / rate
    worker = [_number(summary[c][str(rate)]["mean_worker_ms"]["median"]) for c in conditions]
    busy = [_number(summary[c][str(rate)]["mean_active_workers"]["median"]) for c in conditions]
    capacity = (f'At {rate} requests/s the {data["study"]["client_workers"]} client workers can spend at most '
                f'{worker_budget:,.0f} ms per request. Mean worker time per admitted request (median of the repeats) ranged from '
                f'{min(worker):,.0f} to {max(worker):,.0f} ms across the five deployments, with '
                f'{min(busy):.1f} to {max(busy):.1f} workers busy on average.')
    note = ""
    if rejecting:
        shares = [_number(summary[c][str(rate)]["client_rejected_fraction"][k]) for c in rejecting for k in ("min", "max")]
        count = ("One", "Two", "Three", "Four", "Five")[len(rejecting) - 1]
        names = f'{count} deployment{"s" if len(rejecting) > 1 else ""} ({", ".join(SHORT[c] for c in rejecting)})'
        spared = [LABELS[c] for c in conditions if c not in rejecting]
        note = (f'<div class="ds-callout ds-uncertain"><strong>Capacity-bound at {rate} requests/s</strong><br>{_text(names)} '
                f'rejected {_pct(min(shares))} to {_pct(max(shares))} of offers, each rejection arriving with 64 requests already in '
                f'flight{"; " + _text(", ".join(spared)) + " rejected none" if spared else ""}. {capacity} The client\'s worker '
                'count and in-flight limit, model service time and the memory split act together here, and this study does not '
                'separate their contributions.</div>')
    caption = ('<p class="ds-caption">Small dots are the three repeats and the line spans their range; the large marker is the median. '
               'Accuracy counts answered requests only; correct per offer and timely-correct answers keep rejected offers in the '
               'denominator. Queue and p95 latency come from answered requests, so a rejected offer adds no latency value. Ranges '
               'show variation between repeats and are not confidence intervals.' + ("" if rejecting else " " + capacity) + '</p>')
    return ('<section class="ds-section"><h2>Measured cells at the selected load</h2>' + f'<p>{sentence}</p>' + note
            + _goodput_chart(data, rate, slo) + caption
            + _grid(["Deployment", "GPU share", f"Timely-correct /s within {slo:,} ms", "Repeats r0 / r1 / r2",
                     "Accuracy of answered requests", "Correct per offer", "Client rejected", "Queue p50", "p95 latency",
                     "9B attempts per offer"], table, set(range(1, 10)))
            + '</section>')


def render_paired(data: dict, rate, slo) -> str:
    rate, slo = select(data, rate, slo)
    metric = f"timely_correct_per_second_{slo}"
    rows = []
    for contrast in SHOWN_CONTRASTS:
        d = data["paired"][contrast][str(rate)]
        t, a = d[metric], d["accuracy_successful"]
        direction = ("higher in every repeat" if all(v > 0 for v in t["repeats"]) else
                     "lower in every repeat" if all(v < 0 for v in t["repeats"]) else "mixed")
        rows.append([_text(_contrast_label(contrast)), *(_signed(v) for v in t["repeats"]), direction,
                     " / ".join(_signed(100 * v, 2) for v in a["repeats"])])
    return ('<section class="ds-section"><h2>Repeat-by-repeat differences</h2>'
            f'<p>Each repeat compares two deployments on the same arrival trace at {rate} requests/s; values are timely-correct '
            f'answers per second within {slo:,} ms, then the accuracy difference on answered requests in percentage points.</p>'
            + _grid(["Comparison", "r0", "r1", "r2", "Direction", "Accuracy, pp (r0 / r1 / r2)"], rows, {1, 2, 3, 5})
            + '<p class="ds-caption">Three repeats show run-to-run variation; they carry no confidence interval or significance test, '
              'and the repeated requests reuse the same 1,737 inputs, so they add no independent quality samples.</p></section>')


def render_accounting(data: dict, rate) -> str:
    rate = _measured(rate, data["design"]["rates"], "offered rate")
    acct = {c: data["accounting"][c][str(rate)] for c in data["design"]["conditions"]}
    b, r, t, d9 = acct["budget"], acct["random"], acct["threshold"], acct["direct9b"]
    at_cap = b["granted_at_cap"]
    random_short = [cap - g for cap, g in zip(r["cap_final"], r["granted"])]
    rows = []
    for c in data["design"]["paired"]:
        a = acct[c]
        for rep, offered in enumerate(a["offered"]):
            capped = a["cap_applies"]
            rows.append([
                _text(f"{LABELS[c]} · r{rep}"), f"{offered:,}", f'{a["admitted"][rep]:,}',
                f'{a["candidates"][rep]:,} ({_pct(a["candidate_fraction_of_admitted"]["repeats"][rep])})',
                f'{a["cap_final"][rep]:,}' if capped else "not capped",
                f'{a["granted"][rep]:,}' if capped else "—", f'{a["denied"][rep]:,}' if capped else "—",
                f'{a["attempts"][rep]:,}', f'{_number(a["attempts_per_offer"]["repeats"][rep]):.4f}',
                f'{a["rescues"][rep]:,} / {a["harms"][rep]:,}'])
    lo = lambda s: _number(s["min"])
    hi = lambda s: _number(s["max"])
    random_reason = ("Rejected offers raise the cap but produce no StartLux-4B answer to flag, so random stays further below it at this load."
                     if max(acct["random"]["offered"][i] - acct["random"]["admitted"][i] for i in range(3)) > 0 else
                     "Flags arrive at the same average rate as the cap grows, so clusters of flags meet a full ledger and are denied while "
                     "gaps leave permits unclaimed.")
    return (
        '<section class="ds-section"><h2>What the 10% cap allowed and what each deployment spent</h2>'
        '<p>The ledger is causal and cumulative. When a candidate asks for a StartLux-9B call, the permit is granted only if the permits '
        'already issued are fewer than floor(O / 10), where O counts every offer that has arrived so far in the cell, including offers '
        'the client rejected. Permits are never refunded or borrowed from future arrivals, and a denied candidate keeps its StartLux-4B '
        'answer. The cap binds the budget and random cascades; the threshold cascade and direct StartLux-9B are uncapped references.</p>'
        + _attempts_chart(data, rate)
        + '<ul class="ds-lx-limits">'
        + f'<li>Budget cascade: {_range_text(lo(b["attempts_per_offer"]), hi(b["attempts_per_offer"]), lambda v: f"{v:.4f}")} StartLux-9B '
          f'attempts per offer; permits reached the final cap in {at_cap} of 3 repeats. The frozen threshold flagged '
          f'{_pct(lo(b["candidate_fraction_of_admitted"]))}–{_pct(hi(b["candidate_fraction_of_admitted"]))} of admitted requests, and '
          f'the ledger denied {_pct(lo(b["denied_fraction_of_candidates"]))}–{_pct(hi(b["denied_fraction_of_candidates"]))} of those '
          'candidates.</li>'
        + f'<li>Random handoff: {_number(r["attempts_per_offer"]["min"]):.4f}–{_number(r["attempts_per_offer"]["max"]):.4f} attempts per '
          f'offer, ending {min(random_short):,}–{max(random_short):,} permits short of its cap. It shares the cap with the budget cascade '
          f'but made fewer StartLux-9B calls, so the two are not matched in realised calls. {random_reason}</li>'
        + f'<li>Threshold cascade: called StartLux-9B for every candidate, {_pct(lo(t["candidate_fraction_of_admitted"]))}–'
          f'{_pct(hi(t["candidate_fraction_of_admitted"]))} of admitted requests or {_number(t["attempts_per_offer"]["min"]):.3f}–'
          f'{_number(t["attempts_per_offer"]["max"]):.3f} attempts per offer.</li>'
        + f'<li>Direct StartLux-9B answered every admitted request itself, '
          f'{_range_text(lo(d9["attempts_per_offer"]), hi(d9["attempts_per_offer"]), lambda v: f"{v:.3f}")} attempts per offer. '
          'Direct StartLux-4B made none.</li></ul>'
        + _grid(["Deployment · repeat", "Offers", "Admitted", "Candidates (of admitted)", "Cap floor(offers/10)", "Permits granted",
                 "Denied", "9B attempts", "Attempts per offer", "Live rescues / harms"], rows, set(range(1, 10)))
        + '<p class="ds-caption">Attempts equal granted permits in every capped cell, with no unused permit in the study. Live rescues '
          'and harms count requests where both models answered; the same input recurs across offers, so they describe this workload. '
          'No value here is simulated; each row is one measured cell.</p></section>')


def render_all_rates(data: dict, slo, selected_rate=None) -> str:
    slo = _measured(slo, data["design"]["slos_ms"], "SLO")
    selected = None if selected_rate is None else _measured(selected_rate, data["design"]["rates"], "offered rate")
    rates = data["design"]["rates"]
    rows = [[_text(LABELS[c])] + [_span(_goodput(data, c, rate, slo), _rate) for rate in rates] for c in data["design"]["conditions"]]
    headers = ["Deployment"] + [f"{r}/s" + (" (selected)" if r == selected else "") for r in rates]
    return (f'<section class="ds-section"><h2>Every measured rate within {slo:,} ms</h2>'
            + _grid(headers, rows, set(range(1, len(rates) + 1)))
            + '<p class="ds-caption">Median timely-correct answers per second over three repeats, with the repeat range below. Only '
              'these four rates were measured, and nothing is implied between them. GPU memory shares differ by deployment.</p></section>')


def render_limits(data: dict) -> str:
    items = [
        'The candidate router and threshold were chosen after Study 4\'s secondary results were viewed, and every request reuses one of '
        'the same 1,737 already-evaluated eligible dev inputs. The study offers no new confirmatory quality result or equivalence claim.',
        f'The {data["totals"]["offers"]:,} offers cycle through those inputs, so they measure serving workload and add no independent '
        'examples. Three repeats per cell are summarised by medians, ranges and repeat-wise differences, without intervals or '
        'significance tests.',
        'Direct deployments use a 0.90 memory share and the cascades 0.40 + 0.50, so model, co-residency, memory split and routing '
        'change together. This is a deployment comparison and does not isolate one mechanism.',
        'At 80 requests/s the client\'s 16 workers and 64-request in-flight limit bind together with model service time and the memory '
        'split; the measurements do not separate their contributions or locate a capacity limit between the tested rates.',
        'No dollar cost was measured. Every deployment holds a whole L40S, so fewer StartLux-9B calls do not imply a proportional bill.',
        'The protocol has no pass/fail SLO rule; the page reports timely-correct rates at the two measured SLOs.',
        'The page reads accepted aggregates only; it holds no input text, gold labels or per-request traces and makes no model calls.',
    ]
    return ('<section class="ds-section"><h2>Scope of this evidence</h2><ul class="ds-lx-limits">'
            + "".join(f"<li>{_text(item)}</li>" for item in items) + '</ul></section>')


def render_budget_overview(data: dict) -> str:
    """Overview-tab pointer: the primary endpoint at every measured rate, kept apart from V1–V3."""
    rates = data["design"]["rates"]
    rows = [[_text(LABELS[c])] + [_rate(_goodput(data, c, rate, 500)["median"]) for rate in rates] for c in data["design"]["conditions"]]
    return ('<section class="ds-section"><h2>Online budget follow-up</h2>'
            '<p>A retrospectively selected StartLux-4B → StartLux-9B cascade from Study 4 served the 1,737 already-evaluated eligible dev '
            'inputs live, with and without a causal cap of 10% StartLux-9B calls, against both direct models on one L40S.</p>'
            + _grid(["Deployment"] + [f"{r}/s" for r in rates], rows, set(range(1, len(rates) + 1)))
            + '<p class="ds-caption">Median timely-correct answers per second within 500 ms over three 120-second repeats. Details, '
              'the 1,000 ms SLO and the budget accounting are in the Budget serving tab.</p></section>')


def trace(data: dict, rate, slo) -> dict:
    rate, slo = select(data, rate, slo)
    metric = f"timely_correct_per_second_{slo}"
    return {"selection": {"offered_rate_per_second": rate, "slo_ms": slo},
            "cells": [f"r{rep}-rate{rate}-{c}" for c in data["design"]["conditions"] for rep in data["design"]["repeats"]],
            "medians": {c: _goodput(data, c, rate, slo)["median"] for c in data["design"]["conditions"]},
            "accepted_source": "accepted/budget-serving-cells.csv; medians cross-checked with summary.csv and differences with paired.csv",
            "metric": f"{metric}: correct answers completed within {slo} ms of scheduled arrival among offers in the 120 s window, "
                      "divided by 120 s",
            "cap_rule": "permit iff permits issued < floor(offers arrived / 10); rejected offers count; no refunds",
            "model_calls": 0}


def show(data: dict, rate, slo) -> tuple[str, str, str, str, dict]:
    return (render_rate(data, rate, slo), render_paired(data, rate, slo), render_accounting(data, rate),
            render_all_rates(data, slo, rate), trace(data, rate, slo))


def budget_tab(gr, data: dict):
    """Build the Budget serving tab body inside an open gr.Tab context."""
    gr.HTML(render_intro(data))
    with gr.Row():
        slo = gr.Radio(choices=[(SLO_LABELS[s], s) for s in data["design"]["slos_ms"]], value=DEFAULT[1],
                       label="Latency SLO, from scheduled arrival")
        rate = gr.Radio(choices=[(f"{r} requests/s", r) for r in data["design"]["rates"]], value=DEFAULT[0],
                        label="Measured offered load")
    first = show(data, *DEFAULT)
    selected, paired, accounting, overview = (gr.HTML(html) for html in first[:4])
    with gr.Accordion("Selected cells and evidence identities", open=False):
        source = gr.JSON(first[4], label="Selected accepted cells")
        gr.JSON(data["provenance"], label="Accepted inputs and SHA-256")
    update = lambda slo_value, rate_value: show(data, rate_value, slo_value)
    gr.on(triggers=[slo.change, rate.change], fn=update, inputs=[slo, rate],
          outputs=[selected, paired, accounting, overview, source], api_name="budget_serving_view")
    gr.HTML(render_limits(data))
