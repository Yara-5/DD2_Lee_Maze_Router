"""Run the baseline and the alternatives on the same inputs and compare them.

    python experiments/bench.py --suite public --cases tests/maze/visible/multi.txt tests/maze/visible/bus.txt
    python experiments/bench.py --suite families --seeds 20
    python experiments/bench.py --suite scale --seeds 5 [--sizes 16x12 24x18 32x24] [--tag run2]

Per run it records: complete (all nets routed, no DR1-DR3 violation), total cost (WL + via_cost x vias),
time, and the cells expanded by the searches. Results go to experiments/results/<suite>.csv and a summary
table is printed. 'cost ratio' is cost / the cheapest complete result any method got on the same case.
"""
import argparse
import csv
import os
import sys
import time
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import gen_cases
import route as router
import run
import variants as V

# name -> function(problem) -> (RoutingResult, extra stats)
METHODS = {
    "lee_ripup":      lambda p: (router.route_problem(p), {}),
    "lee_no_ripup":   lambda p: (router.route_problem(p, max_rips=0), {}),
    "shortest_first": lambda p: (router.route_problem(V.reordered(p, "short")), {}),
    "longest_first":  lambda p: (router.route_problem(V.reordered(p, "long")), {}),
    "mst_pins":       lambda p: (router.route_problem(V.reordered(p, "file", "mst")), {}),
    "short_mst":      lambda p: (router.route_problem(V.reordered(p, "short", "mst")), {}),
    "dijkstra_early": lambda p: (V.route_with(V.DijkstraRouter, p), {}),
    "astar":          lambda p: (V.route_with(V.AStarRouter, p), {}),
    "pathfinder":     lambda p: V.route_pathfinder(p, time_limit=15),
}
SELF_COUNTING = {"pathfinder"}          # these count their own expansions in the timed run
DEFAULT = list(METHODS)


def measure(name, p):
    V.STATS.update(expanded=0, searches=0, rips=0)
    t = time.time()
    res, extra = METHODS[name](p)
    dt = time.time() - t
    st = dict(V.STATS) if name in SELF_COUNTING else None
    if name in ("lee_ripup", "dijkstra_early", "astar"):          # separate, untimed run to count work
        V.STATS.update(expanded=0, searches=0, rips=0)
        with V.counting_fill():
            METHODS[name](p)
        st = dict(V.STATS)
    expanded = st["expanded"] if st else None
    searches = st["searches"] if st else None
    rips = st["rips"] if st and name != "pathfinder" else None
    errs, cost = router.check_solution(p, res)
    violations = [e for e in errs if "not routed" not in e]
    return dict(complete=not res.failed and not violations, cost=cost, time=dt, expanded=expanded,
                searches=searches, rips=rips,
                exp_per_search=(expanded / searches if expanded is not None and searches else None),
                violations=len(violations), failed=len(res.failed), iterations=extra.get("iterations"))


def problems(args):
    if args.suite == "public":
        for path in args.cases:
            yield os.path.splitext(os.path.basename(path))[0], run.parse_problem(path)
    elif args.suite == "families":
        for s in range(args.seeds):
            yield f"a_{s}", gen_cases.family_a(s)
            yield f"b_{s}", gen_cases.family_b(s)
            yield f"c_{s}", gen_cases.family_c(s)
    else:
        for W, H in (tuple(map(int, z.split("x"))) for z in args.sizes):
            for s in range(args.seeds):
                yield f"scale_{W}x{H}_{s}", gen_cases.scale(W, H, s)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--suite", choices=["public", "families", "scale"], required=True)
    ap.add_argument("--cases", nargs="*", default=["tests/maze/visible/multi.txt", "tests/maze/visible/bus.txt"], help="public suite: the input files")
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--sizes", nargs="*", default=["16x12", "24x18", "32x24"], help="scale suite: grid sizes WxH")
    ap.add_argument("--tag", default="", help="suffix for the output csv name")
    ap.add_argument("--methods", nargs="*", default=DEFAULT, choices=list(METHODS))
    a = ap.parse_args()

    rows = []
    for case, p in problems(a):
        for m in a.methods:
            r = measure(m, p)
            if r["violations"]:
                print(f"!! {case}/{m}: {r['violations']} rule violations", flush=True)
            rows.append(dict(case=case, method=m, nets=len(p.nets), cells=p.width * p.height * 3,
                             family=case.rsplit("_", 1)[0] if a.suite != "public" else case, **r))
        print(f"  done {case}", flush=True)

    best = {}
    for r in rows:
        if r["complete"]:
            best[r["case"]] = min(best.get(r["case"], 1e18), r["cost"])
    for r in rows:
        r["cost_ratio"] = r["cost"] / best[r["case"]] if r["complete"] and r["case"] in best else None

    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    out = os.path.join(HERE, "results", a.suite + (("_" + a.tag) if a.tag else "") + ".csv")
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    groups = defaultdict(list)
    for r in rows:
        groups[(r["family"] if a.suite != "public" else "all", r["method"])].append(r)
    print(f"\n{'group':14s} {'method':15s} {'complete':>9s} {'cost ratio':>11s} {'time s':>8s} "
          f"{'searches':>9s} {'rips':>6s} {'exp/search':>11s}")
    for (g, m), rs in sorted(groups.items(), key=lambda kv: (kv[0][0], DEFAULT.index(kv[0][1]))):
        ok = [r for r in rs if r["complete"]]
        ratios = [r["cost_ratio"] for r in ok if r["cost_ratio"] is not None]
        avg = lambda k: (lambda v: sum(v) / len(v) if v else float("nan"))([r[k] for r in rs if r[k] is not None])
        print(f"{g:14s} {m:15s} {f'{len(ok)}/{len(rs)}':>9s} "
              f"{(sum(ratios) / len(ratios) if ratios else float('nan')):11.3f} "
              f"{sum(r['time'] for r in rs) / len(rs):8.3f} "
              f"{avg('searches'):9.0f} {avg('rips'):6.0f} {avg('exp_per_search'):11.0f}")
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
