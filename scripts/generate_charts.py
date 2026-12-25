#!/usr/bin/env python3
"""Generate publication charts from the raw files in results/.

Reads:
  results/regime_a_uniform.csv
  results/regime_b_zipf_skew.csv
  results/regime_c_bounded_sensitivity.csv
  results/regime_d_node_failure.csv
  results/go_bench.txt

Writes PNG files into charts/.
"""

from __future__ import annotations

import argparse
import csv
import os
import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

BLUE = "#2563EB"
TEAL = "#0D9488"
CORAL = "#DC2626"
AMBER = "#D97706"
PURPLE = "#7C3AED"
SLATE = "#64748B"
INK = "#0F172A"
GRID = "#E2E8F0"
BG = "#F8FAFC"

COLORS = {
    "Classic Ring (1 vnode)": SLATE,
    "Ring (50 vnodes)": "#94A3B8",
    "Ring (160 vnodes)": BLUE,
    "Ring (160 vnodes / Ketama)": BLUE,
    "Ring (500 vnodes)": "#60A5FA",
    "Rendezvous (HRW)": PURPLE,
    "Jump Consistent Hash": AMBER,
    "Maglev (M=65537)": TEAL,
    "Bounded-Load Ring (c=1.25)": CORAL,
}


def read_csv(path: str) -> list[dict[str, str]]:
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def style(ax, title: str, ylabel: str) -> None:
    ax.set_title(title, loc="left", color=INK, fontsize=13, fontweight="bold", pad=10)
    ax.set_ylabel(ylabel, color=INK)
    ax.set_facecolor("white")
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.tick_params(colors="#334155")


def save(fig, path: str) -> None:
    fig.savefig(path, dpi=160, facecolor=BG, bbox_inches="tight")
    plt.close(fig)
    print("Wrote", path)


def chart_regime_a(results: str, out: str) -> None:
    rows = read_csv(os.path.join(results, "regime_a_uniform.csv"))
    algorithms = []
    for row in rows:
        if row["algorithm"] not in algorithms:
            algorithms.append(row["algorithm"])
    ns = ["32", "64", "128"]
    x = np.arange(len(algorithms))
    width = 0.25
    fig, ax = plt.subplots(figsize=(12, 6), facecolor=BG)
    for i, n in enumerate(ns):
        vals = []
        for algo in algorithms:
            match = [r for r in rows if r["algorithm"] == algo and r["N"] == n][0]
            vals.append(float(match["cv_pct"]))
        ax.bar(x + (i - 1) * width, vals, width, label=f"N = {n}", color=[BLUE, TEAL, AMBER][i])
    ax.set_xticks(x)
    ax.set_xticklabels(algorithms, rotation=20, ha="right")
    style(ax, "Regime A: key-count imbalance under a uniform key distribution", "Coefficient of variation (%)")
    ax.legend(frameon=False)
    save(fig, os.path.join(out, "regime_a_uniform_cv.png"))


def chart_regime_b(results: str, out: str) -> None:
    rows = read_csv(os.path.join(results, "regime_b_zipf_skew.csv"))
    algorithms = []
    for row in rows:
        if row["algorithm"] not in algorithms:
            algorithms.append(row["algorithm"])
    alphas = []
    for row in rows:
        if row["alpha"] not in alphas:
            alphas.append(row["alpha"])
    fig, ax = plt.subplots(figsize=(11, 6), facecolor=BG)
    for algo in algorithms:
        ys = []
        for alpha in alphas:
            match = [r for r in rows if r["algorithm"] == algo and r["alpha"] == alpha][0]
            ys.append(float(match["max_to_avg"]))
        ax.plot(
            [float(a) for a in alphas],
            ys,
            marker="o",
            linewidth=2.2,
            label=algo,
            color=COLORS.get(algo, INK),
        )
    ax.set_xlabel("Zipf exponent alpha")
    style(ax, "Regime B: peak node load under Zipfian hot-key skew (N = 64)", "Max / average load")
    ax.legend(frameon=False, fontsize=9)
    save(fig, os.path.join(out, "regime_b_zipf_max_to_avg.png"))


def chart_regime_c(results: str, out: str) -> None:
    rows = read_csv(os.path.join(results, "regime_c_bounded_sensitivity.csv"))
    labels = [r["c"] for r in rows]
    spill = [float(r["spillover_pct"]) for r in rows]
    cache = [float(r["cache_hit_rate_pct"]) for r in rows]
    chain = [float(r["max_probe_chain"]) for r in rows]
    x = np.arange(len(labels))
    fig, ax = plt.subplots(figsize=(11, 6), facecolor=BG)
    ax.bar(x - 0.2, spill, 0.4, color=CORAL, label="Spillover (%)")
    ax.bar(x + 0.2, cache, 0.4, color=TEAL, label="Local cache hit rate (%)")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_xlabel("Capacity factor c")
    style(ax, "Regime C: bounded-load sensitivity at Zipf alpha = 0.99", "Percent")
    ax2 = ax.twinx()
    ax2.plot(x, chain, color=PURPLE, marker="D", linewidth=2, label="Max probe chain")
    ax2.set_ylabel("Max probe chain (hops)", color=PURPLE)
    ax2.spines["top"].set_visible(False)
    handles, labels1 = ax.get_legend_handles_labels()
    handles2, labels2 = ax2.get_legend_handles_labels()
    ax.legend(handles + handles2, labels1 + labels2, frameon=False, loc="upper right")
    save(fig, os.path.join(out, "regime_c_bounded_sensitivity.png"))


def chart_regime_d(results: str, out: str) -> None:
    rows = read_csv(os.path.join(results, "regime_d_node_failure.csv"))
    labels = [r["algorithm"] for r in rows]
    mid = [float(r["mid_node_removal_remap_pct"]) for r in rows]
    tail = [float(r["tail_node_removal_remap_pct"]) for r in rows]
    opt = float(rows[0]["theoretical_opt_pct"])
    x = np.arange(len(labels))
    fig, ax = plt.subplots(figsize=(11, 6), facecolor=BG)
    ax.bar(x - 0.18, mid, 0.36, color=CORAL, label="Remove mid-cluster node-017")
    ax.bar(x + 0.18, tail, 0.36, color=BLUE, label="Remove tail node-063")
    ax.axhline(opt, color=INK, linestyle="--", linewidth=1.2, label=f"Theoretical 1/N = {opt}%")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=15, ha="right")
    style(ax, "Regime D: keys remapped after one node leaves a 64-node cluster", "Keys remapped (%)")
    ax.legend(frameon=False)
    save(fig, os.path.join(out, "regime_d_node_churn.png"))


BENCH_RE = re.compile(
    r"^(Benchmark\S+)\s+\d+\s+([0-9.]+)\s+ns/op",
)


def parse_go_bench(path: str) -> dict[str, float]:
    found = {}
    with open(path) as f:
        for line in f:
            m = BENCH_RE.match(line.strip())
            if m:
                found[m.group(1)] = float(m.group(2))
    return found


def chart_go(results: str, out: str) -> None:
    bench = parse_go_bench(os.path.join(results, "go_bench.txt"))
    names = [
        ("Maglev65537", "Maglev"),
        ("Ring160", "Ketama ring"),
        ("BoundedRing160", "Bounded-load ring"),
        ("JumpHash", "Jump hash"),
        ("RendezvousHRW", "Rendezvous HRW"),
    ]
    labels = [label for _, label in names]
    n64 = [bench[f"BenchmarkLookup/{key}_N64-8"] for key, _ in names]
    n512 = [bench[f"BenchmarkLookup/{key}_N512-8"] for key, _ in names]
    x = np.arange(len(labels))
    fig, ax = plt.subplots(figsize=(11, 6), facecolor=BG)
    ax.bar(x - 0.18, n64, 0.36, color=TEAL, label="N = 64")
    ax.bar(x + 0.18, n512, 0.36, color=BLUE, label="N = 512")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    style(ax, "Compiled Go lookup latency on this machine (see results/environment.json)", "Nanoseconds per lookup")
    ax.legend(frameon=False)
    for i, (a, b) in enumerate(zip(n64, n512)):
        ax.text(i - 0.18, a, f"{a:.2f}", ha="center", va="bottom", fontsize=8, color=INK)
        ax.text(i + 0.18, b, f"{b:.2f}", ha="center", va="bottom", fontsize=8, color=INK)
    save(fig, os.path.join(out, "go_lookup_latency.png"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate charts from results/.")
    parser.add_argument("--results", default=os.path.join(ROOT, "results"))
    parser.add_argument("--out", default=os.path.join(ROOT, "charts"))
    args = parser.parse_args()
    os.makedirs(args.out, exist_ok=True)
    chart_regime_a(args.results, args.out)
    chart_regime_b(args.results, args.out)
    chart_regime_c(args.results, args.out)
    chart_regime_d(args.results, args.out)
    chart_go(args.results, args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
