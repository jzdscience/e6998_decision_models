#!/usr/bin/env python3
"""Two figures from the independent audit CSVs; no metric is recomputed or fitted here.

Usage (repository root, Python with Matplotlib):
  python reports/budget-serving-2026-11-18/make_figures.py --input reports/budget-serving-2026-11-18 \
      --output reports/budget-serving-2026-11-18
"""
import argparse
import csv
from pathlib import Path
import statistics

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

CONDITIONS = ("direct4b", "direct9b", "threshold", "budget", "random")
STYLE = {"direct4b": ("#4c72b0", "o"), "direct9b": ("#c44e52", "s"), "threshold": ("#8172b2", "^"),
         "budget": ("#55a868", "D"), "random": ("#937860", "v")}
RATES = (10, 20, 40, 80)


def series(rows, condition, key):
    med, low, high = [], [], []
    for rate in RATES:
        values = [float(r[key]) for r in rows if r["condition"] == condition and int(r["rate"]) == rate]
        med.append(statistics.median(values))
        low.append(min(values))
        high.append(max(values))
    return med, low, high


def draw(ax, rows, key, scale=1.0):
    for condition in CONDITIONS:
        med, low, high = (list(map(lambda v: scale * v, s)) for s in series(rows, condition, key))
        color, marker = STYLE[condition]
        ax.errorbar(RATES, med, yerr=[[m - lo for m, lo in zip(med, low)], [hi - m for m, hi in zip(med, high)]],
                    color=color, marker=marker, ms=4, lw=1.2, capsize=2, label=condition)
    ax.set_xscale("log", base=2)
    ax.set_xticks(RATES, [str(r) for r in RATES])
    ax.set_xlabel("offered rate (requests/s)")
    ax.grid(alpha=0.3, lw=0.5)


def save(fig, output, stem):
    fig.savefig(output / f"{stem}.pdf", metadata={"CreationDate": None, "ModDate": None})
    fig.savefig(output / f"{stem}.png", dpi=200, metadata={"Software": None})
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    cells = list(csv.DictReader((args.input / "cells.csv").open()))
    plt.rcParams.update({"font.size": 8, "axes.titlesize": 8.5, "legend.fontsize": 7})
    fig, axes = plt.subplots(1, 2, figsize=(7.0, 2.7), constrained_layout=True)
    for ax, slo in zip(axes, (500, 1000)):
        draw(ax, cells, f"timely_correct_per_second_{slo}")
        ax.set_title(f"timely-correct answers/s within {slo} ms")
        ax.set_ylabel("answers/s (median, min-max of 3 repeats)")
    axes[0].legend(loc="upper left", frameon=False)
    save(fig, args.output, "fig_goodput")
    fig, axes = plt.subplots(1, 2, figsize=(7.0, 2.7), constrained_layout=True)
    draw(axes[0], cells, "mean_worker_ms")
    axes[0].plot(RATES, [16000 / r for r in RATES], "k--", lw=1, label="16 workers / rate")
    axes[0].set_yscale("log")
    axes[0].set_ylabel("mean worker time per admitted offer (ms)")
    axes[0].set_title("client worker time vs. what 16 workers can absorb")
    axes[0].legend(loc="lower right", frameon=False)
    for row in cells:
        row["rejected_share"] = int(row["client_rejected"]) / int(row["offered"])
    draw(axes[1], cells, "rejected_share", scale=100)
    axes[1].set_ylabel("offers rejected at 64 in flight (%)")
    axes[1].set_title("client-side admission rejections")
    save(fig, args.output, "fig_capacity")


if __name__ == "__main__":
    main()
