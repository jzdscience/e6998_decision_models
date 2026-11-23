"""ANLI learnability and direct-accuracy pages of the CPU Decision Lab.

Every value comes from the validated portable learnability bundle. Each control picks one of the
accepted, frozen configurations; an unmeasured choice raises instead of being interpolated, and
nothing is refitted, reselected or re-thresholded. Percentages are rounded half-up from the exact
counts, matching the paper tables. No model calls.
"""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
import math

from .app import _number, _text

MINUS = "−"
INK, INK2, GRID = "#172f46", "#52667c", "#e0e7ef"
ARM_COLORS = {"front": "#2463A6", "text": "#B9482C"}
HALO = 'paint-order="stroke" stroke="#ffffff" stroke-width="4" stroke-linejoin="round"'
DEFAULT = ("eligible_dev", "qwen9b", 18000, "text", "quota")

POPULATION_LABELS = {"eligible_dev": "Eligible dev", "train_holdout": "Train-source holdout"}
FALLBACK_LABELS = {"qwen9b": "Qwen3.5-9B", "startlux9b": "StartLux-9B"}
FEATURE_LABELS = {"front": "Front information only", "text": "Front + frozen text features"}
ROUTER_LABELS = {"front": "front router", "text": "text router"}
MODE_LABELS = {"quota": "Offline exact 10% quota", "threshold": "Frozen deployment threshold"}
DIRECT_LABELS = {"startlux4b": "StartLux-4B", "qwen9b": "Qwen3.5-9B", "startlux9b": "StartLux-9B"}
REFERENCE_LABELS = {"confidence": "Lowest StartLux-4B confidence", "random": "Fixed-seed random",
                    "oracle_hindsight": "Hindsight oracle (uses evaluation labels)"}
SYSTEM_LABELS = {"kev4b": "Kev-4B", "startlux4b": "StartLux-4B", "startlux9b": "StartLux-9B", "qwen4b": "Qwen3.5-4B",
                 "qwen9b": "Qwen3.5-9B", "tfidf400": "TF-IDF + LR (400)", "tfidf1600": "TF-IDF + LR (1,600)",
                 "minilm400": "MiniLM + LR (400)", "minilm1600": "MiniLM + LR (1,600)"}
DATASET_LABELS = {"clinc": ("CLINC", "main test"), "squad1": ("SQuAD 2.0 S1", "Study 1 test"),
                  "squad2": ("SQuAD 2.0 S2", "Study 2 holdout"), "anli": ("ANLI", "official test")}
DATASET_OWNERS = {"clinc": "Study 1", "squad1": "Study 1", "squad2": "Study 2", "anli": "Study 3"}
ORIGIN_LABELS = {"matrix_completion": "Direct-matrix completion, retrospective",
                 "size_control": "StartLux-9B size control, retrospective",
                 "clinc_cpu": "CLINC CPU baselines, retrospective",
                 "cpu_matrix": "CPU-matrix completion, retrospective"}


# Formatting --------------------------------------------------------------------------------------

def _signed(value, digits=3) -> str:
    return f"{_number(value):+.{digits}f}".replace("-", MINUS)


def _pp(value, digits=3) -> str:
    return f"{_signed(value, digits)} pp"


def _ci(bounds, digits=3) -> str:
    lo, hi = bounds
    return f"{_signed(lo, digits)} to {_signed(hi, digits)} pp"


def _count(value) -> str:
    return f"{int(value):,}"


def _delta(value) -> str:
    value = int(value)
    return f"+{value:,}" if value > 0 else f"{MINUS}{-value:,}" if value < 0 else "0"


def _share_value(part, whole, digits=2) -> str:
    """Percentage of two counts, rounded half-up from the exact ratio (3,671 of 4,000 is 91.78)."""
    part, whole = int(part), int(whole)
    if whole <= 0 or not 0 <= part <= whole:
        raise ValueError("Cannot display an invalid count ratio")
    return str((Decimal(part) * 100 / Decimal(whole)).quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP))


def _share(part, whole, digits=2) -> str:
    return _share_value(part, whole, digits) + "%"


def _grid(headers: list[str], rows: list[list[str]], numeric: set[int], classes: list[str] | None = None) -> str:
    """Cells are pre-formatted and escaped by callers; numeric columns are right-aligned, headers included."""
    num = ' class="ds-number"'
    head = "".join(f'<th scope="col"{num if i in numeric else ""}>{_text(h)}</th>' for i, h in enumerate(headers))
    body = "".join(f'<tr class="{classes[r] if classes else ""}">'
                   + "".join(f'<td{num if j in numeric else ""}>{v}</td>' for j, v in enumerate(row)) + "</tr>"
                   for r, row in enumerate(rows))
    return ('<p class="ds-scroll-hint">Tables scroll horizontally.</p><div class="ds-table-wrap"><table class="ds-table">'
            f'<thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>')


def _stat(label: str, value: str, note: str) -> str:
    return (f'<div class="ds-lx-stat"><div class="ds-lx-stat-label">{label}</div>'
            f'<div class="ds-lx-stat-value">{value}</div><div class="ds-lx-stat-note">{note}</div></div>')


# Selection ---------------------------------------------------------------------------------------

def _option(value, allowed, what: str) -> str:
    if isinstance(value, str) and value in allowed:
        return value
    raise ValueError(f"No accepted result for this selection: {what} {value!r} was not part of the study")


def _labels(value, allowed) -> int:
    """Accept only a measured fitting size; never snap or interpolate to a neighbour."""
    number = None
    if not isinstance(value, bool):
        try:
            number = float(value)
        except (TypeError, ValueError):
            number = None
    if number is None or not math.isfinite(number) or not number.is_integer() or int(number) not in allowed:
        raise ValueError(f"No accepted result for this selection: {value!r} fitting labels were not measured")
    return int(number)


def select(data: dict, population, fallback, labels, features, mode) -> dict:
    """Look up one accepted result; raises ValueError for anything the study did not run."""
    design = data["design"]
    population = _option(population, design["populations"], "population")
    fallback = _option(fallback, design["fallbacks"], "fallback")
    labels = _labels(labels, design["fitting_labels"])
    features = _option(features, design["features"], "router features")
    mode = _option(mode, design["modes"], "handoff rule")
    pop = data["populations"][population]
    pair = f"{fallback}/n{labels}"
    return {"population": population, "fallback": fallback, "labels": labels, "features": features, "mode": mode,
            "key": f"{pair}/{features}", "pair": pair, "pop": pop, "result": pop["cells"][f"{pair}/{features}"][mode],
            "comparison": pop["comparisons"][pair], "configuration": data["configurations"][f"{pair}/{features}"]}


def role(sel: dict) -> tuple[str, str]:
    """Statistical role of the selected result, as fixed by the protocol."""
    if sel["mode"] == "threshold":
        return "descriptive", "Deployment-threshold reference · descriptive"
    return {"primary": ("primary", "Arm of the prespecified primary comparison"),
            "secondary": ("secondary", "Arm of the secondary comparison · train-source holdout"),
            "descriptive": ("descriptive", "Descriptive configuration")}[sel["comparison"]["role"]]


# Overview and primary estimate -------------------------------------------------------------------

def _interval_chart(primary: dict) -> str:
    rows = [("Eligible dev", "primary", primary, "#087e83", True),
            ("Train-source holdout", "secondary", primary["secondary"], "#4467a1", False)]
    limit = max(1.5, primary["practical_reference_pp"],
                *(abs(_number(v)) for _, _, r, _, _ in rows for v in (*r["ci95_pp"], r["difference_pp"])))
    limit = math.ceil(limit * 2) / 2
    x0, x1 = 330.0, 820.0
    centre = (x0 + x1) / 2
    x = lambda value: centre + _number(value) / limit * (x1 - x0) / 2
    height = 64 + 66 * len(rows)
    ref = primary["practical_reference_pp"]
    svg = [f'<svg class="ds-dot-chart" viewBox="0 0 860 {height}" role="img" aria-label="Text minus front router accuracy '
           'in percentage points with paired 95 percent intervals, primary eligible dev and secondary train-source holdout; '
           'zero means no difference">',
           f'<line class="ds-zero" x1="{centre:.2f}" x2="{centre:.2f}" y1="18" y2="{height - 44}"/>',
           f'<line x1="{x(ref):.2f}" x2="{x(ref):.2f}" y1="18" y2="{height - 44}" stroke="#b07a2a" stroke-width="1.5" stroke-dasharray="2 4"/>',
           f'<text x="{x(ref) + 6:.2f}" y="14" fill="#8a5d1c" font-size="12">{ref:g} pp practical reference</text>']
    for i, (name, kind, r, color, filled) in enumerate(rows):
        y = 42 + 66 * i
        lo, hi, point = x(r["ci95_pp"][0]), x(r["ci95_pp"][1]), x(r["difference_pp"])
        svg += [f'<text x="12" y="{y - 2}" fill="{INK}" font-size="15" font-weight="600">{name}</text>',
                f'<text x="12" y="{y + 17}" fill="{INK2}" font-size="12">{kind} · {_pp(r["difference_pp"])} · CI {_ci(r["ci95_pp"])}</text>',
                f'<line x1="{lo:.2f}" x2="{hi:.2f}" y1="{y}" y2="{y}" stroke="{color}" stroke-width="4"/>',
                f'<line x1="{lo:.2f}" x2="{lo:.2f}" y1="{y - 7}" y2="{y + 7}" stroke="{color}" stroke-width="2"/>',
                f'<line x1="{hi:.2f}" x2="{hi:.2f}" y1="{y - 7}" y2="{y + 7}" stroke="{color}" stroke-width="2"/>',
                f'<circle cx="{point:.2f}" cy="{y}" r="6.5" fill="{color if filled else "#ffffff"}" stroke="{color}" stroke-width="2.5"/>']
    for value in (-limit, -limit / 2, 0, limit / 2, limit):
        tick = "0" if value == 0 else _signed(value, 1)
        svg.append(f'<text x="{x(value):.2f}" y="{height - 26}" text-anchor="middle" fill="{INK2}" font-size="12">{tick}</text>')
    svg.append(f'<text x="{centre:.2f}" y="{height - 6}" text-anchor="middle" fill="{INK2}" font-size="12">'
               'Text minus front router accuracy, percentage points</text></svg>')
    return '<div class="ds-table-wrap">' + "".join(svg) + "</div>"


def render_overview(data: dict) -> str:
    p = data["primary"]
    s = p["secondary"]
    n, text, front, direct = p["n"], p["text"], p["front"], p["direct_front_model"]
    lo, hi = p["ci95_pp"]
    quota = data["populations"][p["population"]]["quota"]["deferred"]
    gap = direct["correct"] - text["correct"]
    versus = f"{gap:,} fewer than" if gap > 0 else f"{-gap:,} more than" if gap < 0 else "the same as"
    verdict = ("The interval includes zero, so this study does not establish a reliable gain." if lo <= 0 <= hi
               else "The interval excludes zero.")
    if hi > p["practical_reference_pp"]:
        verdict += (f" Its upper end passes the prespecified {p['practical_reference_pp']:g} pp practical reference, so a useful "
                    "gain is not ruled out either.")
    verdict += f" The {p['practical_reference_pp']:g} pp line is a descriptive reference, and no equivalence test was run."
    return (
        '<section class="ds-section"><h2>Can a fitted router learn which handoffs help?</h2>'
        '<p>StartLux-4B answers every ANLI input first. A linear router, fitted on 1,800, 6,000 or 18,000 labelled ANLI '
        'training inputs, then ranks which answers to hand to a 9B fallback. The front router sees StartLux-4B\'s three class '
        'probabilities, its predicted label and the log of the input\'s character length. The text router sees the same '
        'features plus a frozen MiniLM descriptor of the premise and hypothesis (1,536 dimensions). Every configuration was '
        'fitted, selected and frozen before the evaluation labels were read.</p>'
        '<div class="ds-lx-headline">'
        '<div class="ds-lx-kicker">Prespecified primary comparison · the study\'s one primary estimate</div>'
        f'<div class="ds-lx-estimate">{_pp(p["difference_pp"])}</div>'
        f'<div class="ds-lx-sub">Text minus front router accuracy · 95% CI {_ci(p["ci95_pp"])}</div>'
        f'<div class="ds-lx-scope">Eligible dev, {n:,} inputs in {p["premise_groups"]:,} premise groups · Qwen3.5-9B fallback · '
        f'{p["labels"]:,} fitting labels · offline exact 10% quota ({quota:,} handoffs)</div></div>'
        + _interval_chart(p)
        + f'<p>The text router answered {text["correct"]:,} of {n:,} correctly ({_share(text["correct"], n)}), '
          f'{p["difference_correct"]:,} more than the front router ({front["correct"]:,}, {_share(front["correct"], n)}) and '
          f'{versus} direct StartLux-4B ({direct["correct"]:,}, {_share(direct["correct"], n)}). {verdict}</p>'
        + f'<p class="ds-caption">On the train-source holdout ({s["n"]:,} inputs, secondary) the same configuration gave '
          f'{_pp(s["difference_pp"])}, 95% CI {_ci(s["ci95_pp"])} ({s["text"]["correct"]:,} versus {s["front"]["correct"]:,} correct). '
          'The two populations point in different directions, so the result has not been shown to transfer between them. Both '
          f'intervals use a paired percentile bootstrap over normalized premise groups ({p["replicates"]:,} draws, quota re-ranked '
          'in each draw) and are conditional on the fitted models.</p></section>')


def render_study4_overview(data: dict) -> str:
    """Overview-tab pointer to Study 4: its one prespecified estimate and the direct front model on the same inputs."""
    p = data["primary"]
    n, text, direct = p["n"], p["text"], p["direct_front_model"]
    lo, hi = p["ci95_pp"]
    scope = ("The interval includes zero, so the study does not establish a gain from the text features."
             if lo <= 0 <= hi else "The interval excludes zero.")
    return ('<section class="ds-section"><h2>Study 4: can richer router features find the useful handoffs?</h2>'
            f'<p>On {n:,} eligible ANLI dev inputs, adding frozen MiniLM text features to a router fitted on {p["labels"]:,} labels '
            f'changed accuracy by {_pp(p["difference_pp"])} (95% CI {_ci(p["ci95_pp"])}) at an offline 10% handoff quota with the '
            f'Qwen3.5-9B fallback. The text router answered {_share(text["correct"], n)} correctly, and direct StartLux-4B '
            f'{_share(direct["correct"], n)}.</p>'
            f'<p class="ds-caption">{scope} The ANLI learnability tab shows the train-source holdout and all 12 frozen '
            'configurations.</p></section>')


EXPLORER_INTRO = (
    '<section class="ds-section"><h2>Explore the accepted results</h2>'
    '<p>Each combination below looks up one of 48 saved results: 12 frozen router configurations, two handoff rules and two '
    'evaluation populations. Nothing is refitted, reselected or re-thresholded and no model is called, so changing a control '
    'cannot tune a router to the evaluation data.</p></section>')


# Selected configuration --------------------------------------------------------------------------

def _comparison_note(sel: dict) -> str:
    comp, n = sel["comparison"], sel["pop"]["n"]
    if sel["mode"] == "threshold":
        return ('<div class="ds-callout ds-uncertain"><strong>Text − front is defined at the exact quota</strong><br>'
                'Under their frozen thresholds the two routers of this configuration hand off different numbers of inputs, '
                'so the table below lists them side by side without a difference.</div>')
    delta = comp["difference_correct"]
    more = f"{abs(delta):,} {'more' if delta >= 0 else 'fewer'} correct of {n:,} for the text router"
    if comp["interval"] is not None:
        lo, hi = (100 * v for v in comp["interval"]["ci95"])
        head = f'<strong>Text − front: {_pp(100 * comp["difference"])}, 95% CI {_ci([lo, hi])}</strong><br>{more.capitalize()}. '
        if comp["role"] == "primary":
            zero = "includes zero" if lo <= 0 <= hi else "excludes zero"
            return f'<div class="ds-callout">{head}This is the study\'s one prespecified primary estimate, and its interval {zero}.</div>'
        return (f'<div class="ds-callout ds-uncertain">{head}Secondary population, reported descriptively; the primary '
                'estimate comes from eligible dev.</div>')
    return (f'<div class="ds-callout ds-uncertain"><strong>Text − front: {_pp(100 * comp["difference"])}</strong> '
            f'(point difference)<br>{more.capitalize()}. This configuration is descriptive and has no interval. The study\'s '
            'primary estimate belongs to Qwen3.5-9B with 18,000 fitting labels on eligible dev.</div>')


def _threshold_note(sel: dict) -> str:
    r, t, n = sel["result"], sel["configuration"]["threshold"], sel["pop"]["n"]
    place = POPULATION_LABELS[sel["population"]].lower()
    if t["selection_deferred"] == 0 and r["deferred"] == 0:
        return ('<p>On the 900-input selection set no positive-gain cutoff improved net correct answers within the 10% cap, '
                'so the frozen rule hands off nothing and this result equals direct StartLux-4B.</p>')
    text = (f'<p>The threshold was frozen on the {t["selection_n"]:,}-input selection set, where it handed off '
            f'{t["selection_deferred"]:,} ({_share(t["selection_deferred"], t["selection_n"])}) under a cap of '
            f'{t["selection_cap"]:,} (10%). Applied unchanged to {place}, it handed off {r["deferred"]:,} of {n:,} '
            f'({_share(r["deferred"], n)}).</p>')
    if r["deferred"] * 10 > n:
        text += ('<div class="ds-callout ds-uncertain"><strong>Above 10% on new inputs</strong><br>The cap was met on the '
                 'selection set and bounds nothing on other inputs. This study did not measure an online budget controller.</div>')
    return text


def _render_selection(data: dict, sel: dict) -> str:
    r, pop, n = sel["result"], sel["pop"], sel["pop"]["n"]
    fb = FALLBACK_LABELS[sel["fallback"]]
    css, label = role(sel)
    direct = pop["direct"]["startlux4b"]
    stats = "".join([
        _stat("Accuracy", _share(r["correct"], n), f'{r["correct"]:,} of {n:,} correct'),
        _stat(f"Handed to {fb}", _count(r["deferred"]), f'{_share(r["deferred"], n)} of inputs'),
        _stat("Rescued", _count(r["rescues"]), "front wrong, fallback right"),
        _stat("Harmed", _count(r["harms"]), "front right, fallback wrong"),
        _stat("Versus direct StartLux-4B", _delta(r["net_correct_vs_front"]),
              f'correct answers; direct {_share(direct["correct"], n)}'),
    ])
    body = _comparison_note(sel)
    if sel["mode"] == "threshold":
        body += _threshold_note(sel)
        rows, classes = [], []
        for features in data["design"]["features"]:
            res = pop["cells"][f'{sel["pair"]}/{features}']["threshold"]
            t = data["configurations"][f'{sel["pair"]}/{features}']["threshold"]
            chosen = ' <span class="ds-policy-role">selected</span>' if features == sel["features"] else ""
            rows.append([_text(FEATURE_LABELS[features]) + chosen,
                         f'{t["selection_deferred"]:,} of {t["selection_n"]:,} ({_share(t["selection_deferred"], t["selection_n"])})',
                         f'{res["deferred"]:,} ({_share(res["deferred"], n)})', _share(res["correct"], n),
                         _count(res["rescues"]), _count(res["harms"])])
            classes.append("ds-primary" if features == sel["features"] else "")
        body += _grid(["Router", "Selection set (frozen)", f"Handoffs on {POPULATION_LABELS[sel['population']].lower()}",
                       "Accuracy", "Rescued", "Harmed"], rows, {1, 2, 3, 4, 5}, classes)
    direct_rows, classes = [], []
    for model in ("startlux4b", "qwen9b", "startlux9b"):
        d = pop["direct"][model]
        part = ("Front model; answers every input" if model == "startlux4b"
                else "Selected fallback" if model == sel["fallback"] else "Other fallback")
        direct_rows.append([_text(DIRECT_LABELS[model]) + f'<span class="ds-policy-role">{part}</span>',
                            f'{d["correct"]:,} / {n:,}', _share(d["correct"], n)])
        classes.append("ds-primary" if model == sel["fallback"] else "")
    return (f'<section class="ds-section"><span class="ds-lx-role ds-lx-role-{css}">{label}</span>'
            f'<h2>{fb} fallback · {sel["labels"]:,} fitting labels · {ROUTER_LABELS[sel["features"]]}</h2>'
            f'<p class="ds-lx-scope">{POPULATION_LABELS[sel["population"]]}, {n:,} inputs · {MODE_LABELS[sel["mode"]]} · '
            'StartLux-4B front model</p>'
            f'<div class="ds-lx-stats">{stats}</div>{body}'
            '<h3>Direct models on this population</h3>'
            + _grid(["Model", "Correct", "Accuracy"], direct_rows, {1, 2}, classes)
            + '<p class="ds-caption">Rescued counts inputs the front model got wrong and the fallback got right after a handoff; '
              'harmed counts the reverse. Handoffs that leave the answer\'s correctness unchanged appear in neither.</p></section>')


def render_selection(data: dict, population, fallback, labels, features, mode) -> str:
    return _render_selection(data, select(data, population, fallback, labels, features, mode))


# Learning curves ---------------------------------------------------------------------------------

def _ticks(lo: float, hi: float) -> list[float]:
    span = hi - lo
    step = 0.5 if span <= 4 else 1.0 if span <= 8 else 2.0 if span <= 16 else 5.0
    first = math.ceil(lo / step) * step
    return [round(first + i * step, 6) for i in range(int((hi - first) / step + 1e-9) + 1)]


def _accuracy_chart(data: dict, sel: dict) -> str:
    pop, mode, fb, n = sel["pop"], sel["mode"], sel["fallback"], sel["pop"]["n"]
    sizes, features = data["design"]["fitting_labels"], data["design"]["features"]
    counts = {f: [pop["cells"][f"{fb}/n{s}/{f}"][mode]["correct"] for s in sizes] for f in features}
    series = {f: [100 * c / n for c in counts[f]] for f in features}
    base_correct, other_correct = pop["direct"]["startlux4b"]["correct"], pop["direct"][fb]["correct"]
    base, other = 100 * base_correct / n, 100 * other_correct / n
    values = [v for vs in series.values() for v in vs] + [base]
    lo, hi = min(values) - 0.4, max(values) + 0.4
    show_other = lo - 0.6 <= other <= hi + 0.6
    if show_other:
        lo, hi = min(lo, other - 0.4), max(hi, other + 0.4)
    if hi - lo < 3:
        middle = (hi + lo) / 2
        lo, hi = middle - 1.5, middle + 1.5
    lo, hi = math.floor(lo * 2) / 2, math.ceil(hi * 2) / 2
    x0, x1, top, bottom = 86.0, 590.0, 26.0, 262.0
    xs = [x0 + (x1 - x0) * (i + 0.5) / len(sizes) for i in range(len(sizes))]
    y = lambda v: bottom - (v - lo) / (hi - lo) * (bottom - top)
    svg = [f'<svg class="ds-dot-chart" viewBox="0 0 860 318" role="img" aria-label="Accuracy at 1,800, 6,000 and 18,000 '
           f'fitting labels for the front and text routers, {MODE_LABELS[mode].lower()}, {POPULATION_LABELS[sel["population"]].lower()}">']
    for tick in _ticks(lo, hi):
        svg.append(f'<line x1="{x0}" x2="{x1}" y1="{y(tick):.2f}" y2="{y(tick):.2f}" stroke="{GRID}" stroke-width="1"/>')
        svg.append(f'<text x="{x0 - 10}" y="{y(tick) + 4:.2f}" text-anchor="end" fill="{INK2}" font-size="12">{tick:.1f}%</text>')
    svg.append(f'<line x1="{x0}" x2="{x1}" y1="{y(base):.2f}" y2="{y(base):.2f}" stroke="#606A73" stroke-width="1.5" stroke-dasharray="6 5"/>')
    if show_other:
        svg.append(f'<line x1="{x0}" x2="{x1}" y1="{y(other):.2f}" y2="{y(other):.2f}" stroke="#34765A" stroke-width="1.8" stroke-dasharray="2 4"/>')
    for i, size in enumerate(sizes):
        svg.append(f'<text x="{xs[i]:.2f}" y="{bottom + 22}" text-anchor="middle" fill="{INK}" font-size="13">{size:,}</text>')
        for f, offset in zip(features, (-15, 15)):
            cx, cy, color = xs[i] + offset, y(series[f][i]), ARM_COLORS[f]
            if f == "front":
                svg.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="6.5" fill="{color}"/>')
            else:
                svg.append(f'<rect x="{cx - 6:.2f}" y="{cy - 6:.2f}" width="12" height="12" fill="{color}"/>')
            anchor, tx = ("end", cx - 16) if offset < 0 else ("start", cx + 16)
            svg.append(f'<text x="{tx:.2f}" y="{cy + 4:.2f}" text-anchor="{anchor}" fill="{color}" font-size="12" {HALO}>'
                       f'{_share_value(counts[f][i], n)}</text>')
            if size == sel["labels"] and f == sel["features"]:
                svg.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="11" fill="none" stroke="{INK}" stroke-width="2"/>')
    svg.append(f'<text x="{(x0 + x1) / 2:.2f}" y="{bottom + 46}" text-anchor="middle" fill="{INK2}" font-size="12">'
               'Fitting labels (the three measured sizes)</text>')
    legend = [("circle", ARM_COLORS["front"], FEATURE_LABELS["front"]), ("rect", ARM_COLORS["text"], FEATURE_LABELS["text"]),
              ("dash", "#606A73", f"Direct StartLux-4B {_share(base_correct, n)}")]
    if show_other:
        legend.append(("dot", "#34765A", f"Direct {FALLBACK_LABELS[fb]} {_share(other_correct, n)}"))
    legend.append(("ring", INK, "Selected configuration"))
    for i, (shape, color, name) in enumerate(legend):
        ly = 44 + 26 * i
        mark = {"circle": f'<circle cx="628" cy="{ly - 4}" r="6" fill="{color}"/>',
                "rect": f'<rect x="622" y="{ly - 10}" width="12" height="12" fill="{color}"/>',
                "dash": f'<line x1="616" x2="640" y1="{ly - 4}" y2="{ly - 4}" stroke="{color}" stroke-width="1.5" stroke-dasharray="6 5"/>',
                "dot": f'<line x1="616" x2="640" y1="{ly - 4}" y2="{ly - 4}" stroke="{color}" stroke-width="1.8" stroke-dasharray="2 4"/>',
                "ring": f'<circle cx="628" cy="{ly - 4}" r="9" fill="none" stroke="{color}" stroke-width="2"/>'}[shape]
        svg.append(mark + f'<text x="650" y="{ly}" fill="{INK}" font-size="12">{_text(name)}</text>')
    if not show_other:
        svg.append(f'<text x="650" y="{44 + 26 * len(legend)}" fill="{INK2}" font-size="12">'
                   f'Direct {FALLBACK_LABELS[fb]} {_share(other_correct, n)}</text>')
        svg.append(f'<text x="650" y="{60 + 26 * len(legend)}" fill="{INK2}" font-size="12">(outside this range)</text>')
    return '<div class="ds-table-wrap">' + "".join(svg) + "</svg></div>"


def _handoff_chart(data: dict, sel: dict) -> str:
    pop, fb, n = sel["pop"], sel["fallback"], sel["pop"]["n"]
    sizes, features = data["design"]["fitting_labels"], data["design"]["features"]
    observed = {f: [pop["cells"][f"{fb}/n{s}/{f}"]["threshold"]["deferred"] for s in sizes] for f in features}
    chosen = {f: [data["configurations"][f"{fb}/n{s}/{f}"]["threshold"] for s in sizes] for f in features}
    rates = [100 * d / n for vs in observed.values() for d in vs]
    rates += [100 * t["selection_deferred"] / t["selection_n"] for ts in chosen.values() for t in ts]
    hi = math.ceil(max(15.0, *rates) / 5) * 5
    x0, x1, top, bottom = 86.0, 590.0, 22.0, 196.0
    xs = [x0 + (x1 - x0) * (i + 0.5) / len(sizes) for i in range(len(sizes))]
    y = lambda v: bottom - v / hi * (bottom - top)
    svg = [f'<svg class="ds-dot-chart" viewBox="0 0 860 248" role="img" aria-label="Handoff rate of each frozen threshold on '
           f'the selection set and on {POPULATION_LABELS[sel["population"]].lower()}">']
    for tick in range(0, int(hi) + 1, 5):
        svg.append(f'<line x1="{x0}" x2="{x1}" y1="{y(tick):.2f}" y2="{y(tick):.2f}" stroke="{GRID}" stroke-width="1"/>')
        svg.append(f'<text x="{x0 - 10}" y="{y(tick) + 4:.2f}" text-anchor="end" fill="{INK2}" font-size="12">{tick}%</text>')
    svg.append(f'<line x1="{x0}" x2="{x1}" y1="{y(10):.2f}" y2="{y(10):.2f}" stroke="#b07a2a" stroke-width="1.5" stroke-dasharray="6 4"/>')
    for i, size in enumerate(sizes):
        svg.append(f'<text x="{xs[i]:.2f}" y="{bottom + 22}" text-anchor="middle" fill="{INK}" font-size="13">{size:,}</text>')
        for f, offset in zip(features, (-15, 15)):
            cx, color, t = xs[i] + offset, ARM_COLORS[f], chosen[f][i]
            sy, oy = y(100 * t["selection_deferred"] / t["selection_n"]), y(100 * observed[f][i] / n)
            svg.append(f'<line x1="{cx:.2f}" x2="{cx:.2f}" y1="{sy:.2f}" y2="{oy:.2f}" stroke="{color}" stroke-width="1" stroke-opacity=".45"/>')
            svg.append(f'<circle cx="{cx:.2f}" cy="{sy:.2f}" r="5" fill="#ffffff" stroke="{color}" stroke-width="2"/>')
            svg.append(f'<circle cx="{cx:.2f}" cy="{oy:.2f}" r="5.5" fill="{color}"/>')
            if observed[f][i] * 10 > n:
                svg.append(f'<text x="{cx + 15:.2f}" y="{oy + 4:.2f}" fill="{color}" font-size="12" {HALO}>{_share(observed[f][i], n)}</text>')
            if size == sel["labels"] and f == sel["features"]:
                svg.append(f'<circle cx="{cx:.2f}" cy="{oy:.2f}" r="10" fill="none" stroke="{INK}" stroke-width="2"/>')
    svg.append(f'<text x="{(x0 + x1) / 2:.2f}" y="{bottom + 46}" text-anchor="middle" fill="{INK2}" font-size="12">Fitting labels</text>')
    svg += [f'<circle cx="628" cy="40" r="5" fill="#ffffff" stroke="{INK2}" stroke-width="2"/><text x="650" y="44" fill="{INK}" font-size="12">Selection set, 900 inputs (frozen)</text>',
            f'<circle cx="628" cy="66" r="5.5" fill="{INK2}"/><text x="650" y="70" fill="{INK}" font-size="12">{POPULATION_LABELS[sel["population"]]}</text>',
            f'<line x1="616" x2="640" y1="92" y2="92" stroke="#b07a2a" stroke-width="1.5" stroke-dasharray="6 4"/><text x="650" y="96" fill="{INK}" font-size="12">10% cap, selection set only</text>',
            f'<text x="650" y="122" fill="{ARM_COLORS["front"]}" font-size="12">Left: front router</text>',
            f'<text x="650" y="142" fill="{ARM_COLORS["text"]}" font-size="12">Right: text router</text>']
    return '<div class="ds-table-wrap">' + "".join(svg) + "</svg></div>"


def _render_curve(data: dict, sel: dict) -> str:
    pop, fb, mode, n = sel["pop"], sel["fallback"], sel["mode"], sel["pop"]["n"]
    sizes = data["design"]["fitting_labels"]
    phrase = lambda f: ", ".join(_share(pop["cells"][f"{fb}/n{s}/{f}"][mode]["correct"], n) for s in sizes)
    head = (f'<p>With the {FALLBACK_LABELS[fb]} fallback, the text router scored {phrase("text")} and the front router '
            f'{phrase("front")} at {", ".join(f"{s:,}" for s in sizes)} fitting labels '
            f'({MODE_LABELS[mode].lower()}, {POPULATION_LABELS[sel["population"]].lower()}).</p>')
    caption = ('<p class="ds-caption">Each marker is one accepted configuration. Only these three fitting sizes were measured, so '
               'the markers stay unconnected and no value between them is implied. Apart from the Qwen3.5-9B, 18,000-label pair on '
               'eligible dev under the exact quota, every point is descriptive.</p>')
    if mode == "quota":
        q = pop["quota"]
        rate = (f'<p class="ds-caption">Every exact-quota point hands off {q["deferred"]:,} of {n:,} inputs '
                f'({_share(q["deferred"], n)}), so only accuracy varies here.</p>')
    else:
        rate = ('<h3>Handoff rate of each frozen threshold</h3>' + _handoff_chart(data, sel)
                + '<p class="ds-caption">Hollow markers show each threshold\'s handoff rate on the 900-input selection set, where '
                  'it was frozen under the 10% cap; filled markers show the rate on this population. Rates above 10% are labelled.</p>')
    return ('<section class="ds-section"><h2>Accuracy by number of fitting labels</h2>' + head
            + _accuracy_chart(data, sel) + caption + rate + '</section>')


def render_curve(data: dict, population, fallback, labels, features, mode) -> str:
    return _render_curve(data, select(data, population, fallback, labels, features, mode))


# Reference routes and handoff budgets ------------------------------------------------------------

def _render_references(data: dict, sel: dict) -> str:
    pop, fb, n = sel["pop"], sel["fallback"], sel["pop"]["n"]
    q = pop["quota"]["deferred"]
    rows, classes = [], []
    for ref in data["design"]["references"]:
        r = pop["references"][fb][ref]
        rows.append([_text(REFERENCE_LABELS[ref]), _share(r["correct"], n), f'{r["correct"]:,}', _count(r["rescues"]), _count(r["harms"])])
        classes.append("")
    for features in data["design"]["features"]:
        r = pop["cells"][f'{sel["pair"]}/{features}']["quota"]
        rows.append([_text(f'{ROUTER_LABELS[features].capitalize()}, {sel["labels"]:,} labels'), _share(r["correct"], n),
                     f'{r["correct"]:,}', _count(r["rescues"]), _count(r["harms"])])
        classes.append("ds-primary" if features == sel["features"] and sel["mode"] == "quota" else "")
    return ('<section class="ds-section"><h2>Reference routes at the same exact quota</h2>'
            f'<p>Every row hands off exactly {q:,} of {n:,} {POPULATION_LABELS[sel["population"]].lower()} inputs to '
            f'{FALLBACK_LABELS[fb]}; direct StartLux-4B answers {pop["direct"]["startlux4b"]["correct"]:,} correctly.</p>'
            + _grid(["Route", "Accuracy", "Correct", "Rescued", "Harmed"], rows, {1, 2, 3, 4}, classes)
            + '<p class="ds-caption">The hindsight oracle chooses handoffs with the evaluation labels, so it shows how much '
              'complementarity the observed answers contain; a router cannot see those labels when it predicts. Confidence hands '
              'off the inputs where StartLux-4B is least confident, and random uses a fixed seed. All rows are descriptive.</p></section>')


def render_references(data: dict, population, fallback, labels, features, mode) -> str:
    return _render_references(data, select(data, population, fallback, labels, features, mode))


def _render_budget(data: dict, sel: dict) -> str:
    pop, n, place = sel["pop"], sel["pop"]["n"], POPULATION_LABELS[sel["population"]].lower()
    q = pop["quota"]
    rows, classes, entries = [], [], []
    for fb in data["design"]["fallbacks"]:
        for size in data["design"]["fitting_labels"]:
            for features in data["design"]["features"]:
                key = f"{fb}/n{size}/{features}"
                r, t = pop["cells"][key]["threshold"], data["configurations"][key]["threshold"]
                entries.append((key, r, t))
                over = ' <span class="ds-policy-role">above 10%</span>' if r["deferred"] * 10 > n else ""
                rows.append([_text(f"{FALLBACK_LABELS[fb]} · {size:,} · {ROUTER_LABELS[features]}"),
                             f'{t["selection_deferred"]:,} of {t["selection_n"]:,} ({_share(t["selection_deferred"], t["selection_n"])})',
                             f'{r["deferred"]:,} of {n:,} ({_share(r["deferred"], n)}){over}',
                             f'{q["deferred"]:,} ({_share(q["deferred"], n)})'])
                classes.append("ds-primary" if key == sel["key"] else "")
    low = min(r["deferred"] for _, r, _ in entries)
    key, r, t = max(entries, key=lambda e: e[1]["deferred"])
    fb, size, features = key.split("/")
    extreme = (f'<div class="ds-callout ds-uncertain"><strong>{FALLBACK_LABELS[fb]} · {int(size[1:]):,} labels · '
               f'{ROUTER_LABELS[features]}</strong><br>{t["selection_deferred"]:,} of {t["selection_n"]:,} handoffs '
               f'({_share(t["selection_deferred"], t["selection_n"])}) on the selection set and {r["deferred"]:,} of {n:,} '
               f'({_share(r["deferred"], n)}) on {place}. A 10% cap met on selection data did not hold on new inputs.</div>'
               if r["deferred"] * 10 > n else "")
    return ('<section class="ds-section"><h2>Two ways to spend a 10% handoff budget</h2>'
            f'<p>The exact quota hands off floor(0.1 × N) inputs with the highest router gain: {q["deferred"]:,} of {n:,} here '
            f'({_share(q["deferred"], n)}). It ranks the whole evaluation batch at once, offline. The deployment threshold was '
            'frozen on the 900-input selection set, where at most 10% (90 inputs) could be handed off and zero was allowed. '
            f'Applied unchanged to {place}, the twelve frozen thresholds handed off between {_share(low, n)} and '
            f'{_share(r["deferred"], n)} of inputs.</p>' + extreme
            + _grid(["Configuration", "Threshold, selection set", f"Threshold, {place}", "Exact quota"], rows, {1, 2, 3}, classes)
            + '<p class="ds-caption">Study 4 measured no arrival process, online budget control, latency or SLO, so no value here '
              'is a serving result.</p></section>')


def render_budget(data: dict, population, fallback, labels, features, mode) -> str:
    return _render_budget(data, select(data, population, fallback, labels, features, mode))


def trace(data: dict, sel: dict) -> dict:
    """Where the selected numbers come from, for the evidence accordion."""
    path = f'{sel["population"]}.cells["{sel["key"]}"]' + (".deployment_threshold_result" if sel["mode"] == "threshold" else "")
    config, comp = sel["configuration"], sel["comparison"]
    # Text − front exists only at the exact quota; a threshold selection reports its scope and no numbers.
    comparison = {"handoff_rule": "quota", "pair": sel["pair"]}
    if sel["mode"] == "threshold":
        comparison["scope"] = ("Defined only at the offline exact quota. The frozen thresholds have no paired text − front "
                               "difference or interval, so none is reported for this selection.")
    else:
        comparison.update({"scope": "Offline exact quota, floor(0.1 × N) handoffs for each router; any interval is "
                                    "conditional on the fitted models.",
                           "role": comp["role"], "difference_correct": comp["difference_correct"],
                           "interval_pp": None if comp["interval"] is None else [100 * v for v in comp["interval"]["ci95"]]})
    return {"accepted_result": f"accepted/learnability-results.json → {path}",
            "configuration": sel["key"], "population": sel["population"], "handoff_rule": sel["mode"],
            "statistical_role": role(sel)[1],
            "frozen_choices": {"selected_l2": config["selected_l2"],
                               "selection_correct_by_l2": dict(zip((str(v) for v in data["study"]["l2_grid"]),
                                                                   config["selection_correct_by_l2"])),
                               "threshold": config["threshold"]},
            "frozen_choices_source": "accepted/learnability-fitting-audit.json → fitting.cells_summary",
            "text_minus_front": comparison, "model_calls": 0}


def show(data: dict, population, fallback, labels, features, mode) -> tuple[str, str, str, str, dict]:
    sel = select(data, population, fallback, labels, features, mode)
    return (_render_selection(data, sel), _render_curve(data, sel), _render_references(data, sel),
            _render_budget(data, sel), trace(data, sel))


def _embedding_limit(study: dict, refit: dict | None) -> str:
    """The embedding sentence of the scope list; without accepted refit evidence it stays exactly as accepted on 11/15."""
    if refit is None:
        return (f'The returned compact archive omitted the {study["omitted_embedding_matrices"]} frozen embedding matrices. Text-router '
                'metrics were recomputed from frozen scores, but text-router fitting, scoring and threshold choice cannot be replayed from '
                'this evidence. This page shows accepted aggregates and replays no training.')
    return (f'The returned compact archive omitted the {study["omitted_embedding_matrices"]} frozen embedding matrices. A supplement '
            f'returned on 2026-11-18 restored all {refit["arrays"]}, and a CPU refit from them reproduced every candidate choice, '
            f'deferral set and reported metric of the {refit["configurations"]} configurations; the embeddings were checked against '
            'their frozen hashes and were not regenerated from model weights. This page shows accepted aggregates and replays no training.')


def render_refit_status(refit: dict) -> str:
    """Accepted 11/18 status of the Study 4 full text-head refit, from the validated budget-serving bundle."""
    lo, hi = refit["primary_ci95_pp"]
    coefficient = max(refit["max_abs_coefficient_difference"].values())
    stats = "".join([
        _stat("Embedding matrices", _count(refit["arrays"]), f'{refit["rows"]:,} rows × {refit["dimension"]:,} dimensions, restored'),
        _stat("Configurations refitted", _count(refit["configurations"]),
              f'{refit["candidate_pairs"]} candidate pairs, {refit["unique_problems"]} distinct fitting problems'),
        _stat("Largest coefficient change", f"{coefficient:.1e}", "cross-platform floating point; every decision identical"),
        _stat("Primary comparison", _pp(refit["primary_difference_pp"]), f"95% CI {_ci([lo, hi])}, reproduced"),
    ])
    return ('<section class="ds-section"><h2>Reproducibility update · full text-router refit</h2>'
            '<p>The compact archive returned on 2026-11-15 left out the frozen MiniLM embedding matrices, so the text routers could not '
            f'be refitted from it. A supplement returned on 2026-11-18 restored all {refit["arrays"]} matrices with bytes matching their '
            f'frozen hashes. Refitting every configuration on a CPU from those arrays reproduced each candidate choice, threshold decision, '
            'deferral set, reported metric and bootstrap interval of the accepted study.</p>'
            f'<div class="ds-lx-stats">{stats}</div>'
            f'<p class="ds-caption">Status {_text(refit["status"])}: {refit["gates"]} gates and {refit["checks"]:,} checks passed and '
            f'{refit["mutants_rejected"]} deliberate corruptions were rejected. Scores differed by at most '
            f'{refit["max_score_difference"]:.1e}, so none of the {refit["score_vectors"]} score vectors is bitwise identical, and all '
            f'{refit["rank_orders_identical"]} kept their rank order. The embeddings were verified against their frozen hashes and were '
            'not regenerated from the MiniLM weights. All evaluation results had been viewed before this refit, so it confirms the frozen '
            'computation and supports no new method choice. The frozen threshold of this study\'s front-feature router for the '
            'StartLux-4B → StartLux-9B cascade was later served live under an online 10% cap; see the Budget serving tab.</p></section>')


def render_limits(data: dict, refit: dict | None = None) -> str:
    p, study = data["primary"], data["study"]
    items = [
        f'Eligible dev holds {study["roles"]["eligible_dev"]["n"]:,} of the 3,200 official ANLI dev inputs, those left after '
        'removing known premise exposure, so it does not estimate accuracy on the full dev set.',
        'Intervals are conditional on the fitted models; they leave out the uncertainty of drawing other training data, refitting '
        'or reselecting.',
        _embedding_limit(study, refit),
        'Only the Qwen3.5-9B, 18,000-label text − front contrast on eligible dev is primary. Other fitting sizes, the StartLux-9B '
        'fallback, the train-source holdout, deployment thresholds, reference routes and the round-weighted sensitivity '
        f'({_pp(p["round_weight_sensitivity_pp"])}) are descriptive, without multiplicity correction.',
        'Both evaluation populations have now been viewed, so choosing a configuration here cannot count as an independent '
        'confirmatory test.',
        'The page reads accepted aggregate results only; it holds no input text, gold labels or per-item predictions and makes no '
        'model calls.',
    ]
    return ('<section class="ds-section"><h2>Scope of this evidence</h2><ul class="ds-lx-limits">'
            + "".join(f"<li>{_text(item)}</li>" for item in items) + '</ul></section>')


# Direct-accuracy matrix --------------------------------------------------------------------------

def _origin(cell: dict) -> str:
    return ORIGIN_LABELS.get(cell["origin"], f'{DATASET_OWNERS[cell["dataset"]]} result')


def render_matrix(data: dict) -> str:
    m = data["matrix"]
    datasets = [d["id"] for d in m["datasets"]]
    sizes = {d["id"]: d["n"] for d in m["datasets"]}
    head = '<th scope="col">System</th>' + "".join(
        f'<th scope="col" class="ds-number">{_text(DATASET_LABELS[d][0])}<span class="ds-lx-th-sub">'
        f'{_text(DATASET_LABELS[d][1])} · {sizes[d]:,}</span></th>' for d in datasets)

    def row(system):
        cells = []
        for d in datasets:
            c = m["cells"][f"{system}/{d}"]
            mark = '<span class="ds-lx-retro" title="Retrospective">†</span>' if c["retrospective"] else ""
            cells.append(f'<td class="ds-number" title="{c["correct"]:,} of {c["n"]:,} correct">'
                         f'{_share_value(c["correct"], c["n"])}{mark}</td>')
        return f'<tr><td>{_text(SYSTEM_LABELS[system])}</td>{"".join(cells)}</tr>'

    body = "".join(row(s) for s in m["llm_systems"])
    body += f'<tr class="ds-lx-group"><td colspan="{len(datasets) + 1}">CPU classifiers · training labels per task</td></tr>'
    body += "".join(row(s) for s in m["cpu_systems"])
    retro = m["retrospective_cells"]
    return ('<section class="ds-section"><h2>Direct accuracy on four test sets</h2>'
            '<p>Each model or classifier answers every input on its own, with no routing. The table keeps all '
            f'{len(m["llm_systems"]) * len(datasets)} LLM cells and {len(m["cpu_systems"]) * len(datasets)} CPU cells as accepted, '
            'with their retrospective marks.</p>'
            '<p class="ds-scroll-hint">Tables scroll horizontally.</p><div class="ds-table-wrap"><table class="ds-table ds-lx-matrix">'
            f'<thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'
            f'<p class="ds-caption">Accuracy (%). † Retrospective: scored after an earlier study had already scored the same test '
            f'set. That covers {retro["llm"]} LLM cells (StartLux-9B on ANLI from the size control and eight cells from the '
            f'direct-matrix completion) and all {retro["cpu"]} CPU cells. Unmarked cells are descriptive results of the study that '
            'owns the column: Study 1 for CLINC and S1, Study 2 for S2 and Study 3 for ANLI. No cell is a primary endpoint; the '
            'paired intervals stay in the matrix reports.</p>'
            '<p class="ds-caption">The ANLI column is the official 3,200-input test. The learnability study evaluated two other '
            'populations, eligible dev (1,737) and the train-source holdout (1,800); its direct results appear on the ANLI '
            'learnability tab and leave these cells unchanged.</p></section>')


def render_matrix_column(data: dict, dataset) -> str:
    m = data["matrix"]
    datasets = [d["id"] for d in m["datasets"]]
    if not isinstance(dataset, str) or dataset not in datasets:
        raise ValueError(f"No accepted accuracy column for {dataset!r}")
    n = next(d["n"] for d in m["datasets"] if d["id"] == dataset)
    systems = list(m["llm_systems"]) + list(m["cpu_systems"])
    cells = sorted((m["cells"][f"{s}/{dataset}"] for s in systems), key=lambda c: (-c["correct"], systems.index(c["system"])))
    lo = max(0, math.floor((100 * min(c["correct"] for c in cells) / n - 5) / 10) * 10)
    x0, x1 = 230.0, 700.0
    x = lambda v: x0 + (v - lo) / (100 - lo) * (x1 - x0)
    height = 46 + 30 * len(cells)
    name, split = DATASET_LABELS[dataset]
    svg = [f'<svg class="ds-dot-chart" viewBox="0 0 860 {height}" role="img" aria-label="Direct accuracy on the {name} {split}, '
           'sorted; circles are LLMs, squares CPU classifiers, hollow markers retrospective cells">']
    for tick in range(int(lo), 101, 10):
        svg.append(f'<line x1="{x(tick):.2f}" x2="{x(tick):.2f}" y1="14" y2="{height - 30}" stroke="{GRID}" stroke-width="1"/>')
        svg.append(f'<text x="{x(tick):.2f}" y="{height - 12}" text-anchor="middle" fill="{INK2}" font-size="12">{tick}%</text>')
    for i, c in enumerate(cells):
        cy, cx = 30 + 30 * i, x(100 * c["correct"] / c["n"])
        cpu = c["system"] in m["cpu_systems"]
        color = "#1b8a63" if cpu else "#2a78d6"
        fill = "#ffffff" if c["retrospective"] else color
        svg.append(f'<text x="12" y="{cy + 4}" fill="{INK}" font-size="13">{_text(SYSTEM_LABELS[c["system"]])}</text>')
        svg.append(f'<line x1="{x0}" x2="{cx:.2f}" y1="{cy}" y2="{cy}" stroke="{GRID}" stroke-width="2"/>')
        svg.append(f'<rect x="{cx - 6:.2f}" y="{cy - 6}" width="12" height="12" fill="{fill}" stroke="{color}" stroke-width="2"/>' if cpu
                   else f'<circle cx="{cx:.2f}" cy="{cy}" r="6.5" fill="{fill}" stroke="{color}" stroke-width="2"/>')
        svg.append(f'<text x="{x1 + 22}" y="{cy + 4}" fill="{INK}" font-size="13">{_share(c["correct"], c["n"])}</text>')
    svg.append("</svg>")
    rows = [[_text(SYSTEM_LABELS[c["system"]]), _text(_origin(c)), f'{c["correct"]:,} / {c["n"]:,}', _share(c["correct"], c["n"])]
            for c in cells]
    return (f'<section class="ds-section"><h2>{_text(name)} {_text(split)} · {n:,} inputs</h2>'
            '<p>All nine systems on this test set, sorted by accuracy.</p>'
            '<div class="ds-table-wrap">' + "".join(svg) + '</div>'
            '<p class="ds-caption">Circles are LLMs and squares CPU classifiers. Filled markers are results of the study that owns '
            'the column; hollow markers are retrospective cells.</p>'
            + _grid(["System", "Origin", "Correct", "Accuracy"], rows, {2, 3}) + '</section>')


# Gradio tabs -------------------------------------------------------------------------------------

def learnability_tab(gr, data: dict, refit: dict | None = None):
    """Build the ANLI learnability tab body inside an open gr.Tab context.

    ``refit`` is the accepted 11/18 refit status from the budget-serving bundle; without it the tab is unchanged.
    """
    design, pops = data["design"], data["populations"]
    gr.HTML(render_overview(data))
    gr.HTML(EXPLORER_INTRO)
    with gr.Row():
        population = gr.Radio(choices=[(f'Eligible dev · {pops["eligible_dev"]["n"]:,} inputs (primary)', "eligible_dev"),
                                       (f'Train-source holdout · {pops["train_holdout"]["n"]:,} inputs (secondary)', "train_holdout")],
                              value=DEFAULT[0], label="Evaluation population")
        fallback = gr.Radio(choices=[(FALLBACK_LABELS[f], f) for f in design["fallbacks"]], value=DEFAULT[1], label="Fallback model")
        mode = gr.Radio(choices=[(MODE_LABELS[m], m) for m in design["modes"]], value=DEFAULT[4], label="Handoff rule")
    with gr.Row():
        labels = gr.Radio(choices=[(f"{s:,}", s) for s in design["fitting_labels"]], value=DEFAULT[2], label="Fitting labels")
        features = gr.Radio(choices=[(FEATURE_LABELS[f], f) for f in design["features"]], value=DEFAULT[3], label="Router features")
        reset = gr.Button("Show the primary configuration", variant="secondary", size="sm")
    first = show(data, *DEFAULT)
    selected, curve, references, budget = (gr.HTML(html) for html in first[:4])
    with gr.Accordion("Frozen choices and evidence identities", open=False):
        source = gr.JSON(first[4], label="Selected accepted result")
        gr.JSON(data["provenance"], label="Accepted inputs and SHA-256")
    controls = [population, fallback, labels, features, mode]
    gr.on(triggers=[c.change for c in controls], fn=lambda *values: show(data, *values), inputs=controls,
          outputs=[selected, curve, references, budget, source], api_name="learnability_view")
    reset.click(lambda: DEFAULT, None, controls, api_name="learnability_primary")
    if refit is not None:
        gr.HTML(render_refit_status(refit))
    gr.HTML(render_limits(data, refit))


def matrix_tab(gr, data: dict):
    """Build the direct-accuracy tab body inside an open gr.Tab context."""
    gr.HTML(render_matrix(data))
    datasets = [d["id"] for d in data["matrix"]["datasets"]]
    dataset = gr.Radio(choices=[(" ".join(DATASET_LABELS[d]), d) for d in datasets], value="anli", label="Test set")
    column = gr.HTML(render_matrix_column(data, "anli"))
    dataset.change(lambda value: render_matrix_column(data, value), dataset, column, api_name="direct_accuracy_column")
