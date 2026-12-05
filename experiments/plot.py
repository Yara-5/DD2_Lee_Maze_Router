"""Make the comparison figures from results/scale.csv (and families.csv, if present).

    python experiments/plot.py            # writes results/scale_*.png and results/families_*.png

Needs matplotlib. 'cost ratio' = cost / cheapest complete result any method got on the same case,
so it only shows how methods compare with each other, not with the grader's reference.
"""
import csv
import os
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")
SHOW = ["lee_ripup", "mst_pins", "dijkstra_early", "astar", "pathfinder"]


def load(name):
    path = os.path.join(RES, name)
    return list(csv.DictReader(open(path))) if os.path.exists(path) else []


def series(rows, key, fn, methods=SHOW):
    """{method: [(x, mean of fn over that group)]} grouped by key(row) and sorted by x."""
    out = {}
    for m in methods:
        g = defaultdict(list)
        for r in rows:
            if r["method"] == m:
                v = fn(r)
                if v is not None:
                    g[key(r)].append(v)
        out[m] = sorted((x, sum(v) / len(v)) for x, v in g.items())
    return out


def draw(data, title, ylabel, fname, logy=False, xlabel="grid points (W x H x 3 layers)"):
    plt.figure(figsize=(5.5, 3.8))
    for m, pts in data.items():
        if pts:
            plt.plot([p[0] for p in pts], [p[1] for p in pts], marker="o", label=m)
    plt.title(title)
    plt.xlabel(xlabel)
    plt.ylabel(ylabel)
    if logy:
        plt.yscale("log")
    plt.grid(alpha=0.3)
    plt.legend(fontsize=8)
    plt.tight_layout()
    plt.savefig(os.path.join(RES, fname), dpi=150)
    plt.close()
    print("wrote", os.path.join(RES, fname))


def num(v):
    return float(v) if v not in ("", None) else None


rows = load("scale.csv")
if rows:
    cells = lambda r: int(r["cells"])
    draw(series(rows, cells, lambda r: 100.0 * (r["complete"] == "True")),
         "Problems routed completely", "% complete", "scale_completion.png")
    draw(series(rows, cells, lambda r: num(r["time"])),
         "Run time", "seconds per problem", "scale_time.png", logy=True)
    draw(series(rows, cells, lambda r: num(r["cost_ratio"]) if r["complete"] == "True" else None),
         "Cost relative to the best method", "cost ratio", "scale_cost.png")
    draw(series(rows, cells, lambda r: num(r["exp_per_search"]), ["lee_ripup", "dijkstra_early", "astar", "pathfinder"]),
         "Cells expanded per search", "cells", "scale_expanded.png")

rows = load("families.csv")
if rows:
    plt.figure(figsize=(6, 3.8))
    fam = sorted({r["family"] for r in rows})
    w = 0.8 / len(SHOW)
    for i, m in enumerate(SHOW):
        vals = []
        for f in fam:
            v = [num(r["cost_ratio"]) for r in rows if r["family"] == f and r["method"] == m and r["complete"] == "True"]
            vals.append(sum(v) / len(v) if v else 0)
        plt.bar([k + i * w for k in range(len(fam))], vals, w, label=m)
    plt.xticks([k + 0.4 - w / 2 for k in range(len(fam))], [f"family {f}" for f in fam])
    plt.ylim(0.95, None)
    plt.ylabel("mean cost ratio (1 = best found)")
    plt.legend(fontsize=7)
    plt.tight_layout()
    plt.savefig(os.path.join(RES, "families_cost.png"), dpi=150)
    print("wrote", os.path.join(RES, "families_cost.png"))
