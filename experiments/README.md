# Alternatives study: how to run the experiments

Run everything from the repository root (the folder with `run.py`). Nothing here is used by `run.py`.
Python 3.10+; only `plot.py` needs a library: **matplotlib** (J. D. Hunter, "Matplotlib: A 2D graphics
environment", Computing in Science & Engineering 9(3), 90-95, 2007).

## Files

| File | What it does |
|---|---|
| `gen_cases.py` | Random input generators; writes cases in the project's `.txt` format |
| `variants.py` | The alternatives (below). They reuse `router.py` and do not change it |
| `bench.py` | Runs methods on the same inputs, checks every result for DR1-DR3, writes `results/<suite>.csv` and prints a table |
| `plot.py` | Makes the figures in `results/` from the csv files |

## The methods compared

| Name in the table | What it is |
|---|---|
| `lee_ripup` | The main solution: file order, Lee-style full fill, rip-up and reroute |
| `lee_no_ripup` | Same, but rip-up is switched off (shows why rip-up is needed) |
| `shortest_first`, `longest_first` | Different first net order (by half-perimeter of the pin bounding box) |
| `mst_pins` | Pins of each net join in minimum-spanning-tree (Prim) order instead of file order |
| `short_mst` | Both of the above |
| `dijkstra_early` | A branch is found by a priority-queue search that stops at the target, no full fill |
| `astar` | Same with the Manhattan distance to the target as the heuristic |
| `pathfinder` | Negotiated congestion (McMurchie and Ebeling, FPGA 1995): nets share cells at first, shared cells and DR3-conflicting vias get more expensive each iteration |

## Experiments

```
# 1. public cases (give the paths of your two visible inputs)
python experiments/bench.py --suite public --cases tests/maze/visible/multi.txt tests/maze/visible/bus.txt

# 2. families shaped like the hidden cases (12x9 + block, 20x14 with via cost 3, 22x12 wall with two gaps)
python experiments/bench.py --suite families --seeds 6

# 3. scaling: grid size and net count grow together (about 1 net per 25 grid cells)
python experiments/bench.py --suite scale --seeds 5 --sizes 16x12 24x18 32x24

# 4. figures
python experiments/plot.py

# optional: write the generated inputs as .txt files, e.g. to run them through grade.py or run.py
python experiments/gen_cases.py experiments/cases --seeds 5
```

`--methods NAME ...` runs a subset. `--tag NAME` adds a suffix to the csv file, so a second run does not
overwrite the first. A run of the scale suite with 5 seeds takes about 80 seconds.

## Reading the results

* **complete**: every net routed, and `check_solution` found no DR1-DR3 violation. The harness prints a line
  starting with `!!` if a method ever returns a rule violation.
* **cost ratio**: total cost (WL + via cost x vias) divided by the cheapest complete result *any method in this
  study* got on the same case. It compares the methods with each other. It is not the grader's reference.
* **time s**: wall-clock seconds per problem, averaged over the group. Python, one run, no warm-up.
* **searches / rips**: how many branch searches and rip-ups were needed. The rip-up variants take different
  equal-cost paths, so they can collide differently; compare **exp/search** (cells expanded per search) when
  you want to judge the search itself, not the totals.
* The A* and Dijkstra variants do not follow the spec's traceback order, so their branches can differ from
  `lee_ripup` while costing the same. They only run as experiments.
* `pathfinder` stops after 40 iterations or 15 s per problem. Nets still in conflict then are reported as failed.

## Limits of these experiments

* Inputs are random (pins at least 2 apart); they are not the hidden test inputs.
* Few seeds per size, so differences of a few percent are noise. Report means and say how many seeds.
* Timings come from one machine and one run; repeat them before putting numbers in the slides.
