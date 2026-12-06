# DD2_Lee_Maze_Router

A three-layer Lee maze router for CSCE 3304 Digital Design II, Project 2, Option 4 (individual).

It routes nets with 2 or more pins on a grid with three metal layers. M1 and M3 run east-west and M2 runs north-south, and every pin is on M1. A route's cost is `WL + VIA_COST × vias`. Every route obeys the three design rules:

- **DR1:** a grid point belongs to at most one net, and a pin only to its own net.
- **DR2:** wires move only in their layer's direction.
- **DR3:** vias of different nets on the same cut are never neighbours, diagonals included.

Multi-pin nets grow as a tree, one branch per pin. When a net cannot be routed, the router forces it through and rips up and re-routes the nets it hits.

**Results:** `grade.py` passes all 6 graded cases. `bus.txt` costs 207 against a reference of 232, and `multi.txt` costs 134 against 130 (bound 149.5).

---

## Contents

1. [Requirements](#requirements)
2. [Quick start](#quick-start)
4. [Input and output formats](#input-and-output-formats)
5. [How the router works](#how-the-router-works)
6. [Grading](#grading)
7. [Alternatives study (`experiments/`)](#alternatives-study-experiments)
8. [Report scripts (`experiments/report/`)](#report-scripts-experimentsreport)
9. [Reproducing every number in the slides](#reproducing-every-number-in-the-slides)
10. [Known limitations](#known-limitations)
11. [References](#references)

---

## Requirements

| What | Needed for |
|---|---|
| Python 3.10 or newer | everything; `run.py`, `route.py`, `draw.py` and `grade.py` use only the standard library |
| `matplotlib` | `experiments/plot.py`, `experiments/report/figures.py` |


Run every command below from the repository root, the folder that holds `run.py`.

---

## Quick start

```bash
# route one input and print the routes
python3 run.py route tests/maze/visible/bus.txt

# route one input and save the routes
python3 run.py route tests/maze/visible/bus.txt -o results/bus.txt

# draw the saved routes: one SVG panel per layer, with blocks, vias, pins and a legend
python3 run.py draw tests/maze/visible/bus.txt results/bus.txt -o results/bus.svg

# check everything the way the course grader does
python3 grade.py maze --sub .
```

`route` takes well under a second on every public case.

---

### What each source file does

| File | Main contents |
|---|---|
| `run.py` | Parses the input file (`parse_problem`), then calls `route_problem` or `draw_routing_svg` |
| `route.py` | `_base_grid` (blocks and all pins as walls) · `_fill` (bucket-queue Dijkstra wave) · `_trace` (traceback N, E, S, W, Up, Down) · `_Router` (per-net search, DR3 check, rip-up victims) · `route_problem` · `check_solution` (independent DR1–DR3 and connectivity check) |
| `classes.py` | Problem model and `RoutingResult.write` / `read` for the route format; WL and vias counted from unique edges |
| `draw.py` | One panel per layer with grid, blocks, each net's wires in its own colour, vias on both layers they join, pins, and a legend with pin count, WL and vias |

---

## Input and output formats

### Input

```
.grid W H
.via_cost V
.block L x1 y1 x2 y2        # inclusive rectangle on layer L = 1, 2, 3, or * for all layers
.net NAME x1 y1 x2 y2 [x3 y3 ...]   # 2 or more pins, all on M1, in connection order
```

### Output (`run.py route`)

```
NET N3
BRANCH
0 2 1          # x y layer, from the branch's tree point ...
0 2 2
...
8 1 1          # ... to the new pin
END
WL 9 VIAS 2    # totals over all branches of this net
```

There is one `NET … END` block per net, in file order, and one `BRANCH` block per pin after the first, in the order the pins joined.

---

## How the router works

1. **Grid.** `base[x][y][l]` is `BLOCK` for blocks, for every pin, and for cells of routed nets. All other cells hold `INT_MAX`.
2. **One branch = one search.** All points already in the net's tree get label 0, and the target pin is opened. A bucket-queue Dijkstra fills the labels in cost order. A wire step costs 1 and a via costs `VIA_COST`.
3. **Rules inside the search.** A single function, `move_cost`, decides every move:
   - it returns `None` for a wrong-way step (DR2);
   - it returns `None` for a via whose 3 × 3 window holds another net's via on the same cut (DR3);
   - routed cells are already `BLOCK` (DR1).

   The fill and the traceback both use `move_cost`, so they never disagree.
4. **Traceback.** It starts at the new pin and repeatedly steps to the first neighbour, in the order N, E, S, W, Up, Down, whose label plus move cost equals the current label. It stops at the first label-0 point. This makes the branch unique, and the core cases match the expected output exactly.
5. **Multi-pin nets.** Pins join in file order, each with one branch from anywhere on the existing tree. A net's own unconnected pins stay walls.
6. **Rip-up and re-route.** If a net finds no free path, it is searched again in *force* mode: other nets' cells and DR3-blocked vias open at a penalty of +50.
   - Every net the forced branch crosses or crowds is ripped up and queued again.
   - Each freed cell gets `hist += 1`, so repeated fights cost more.
   - The router stops after 200 rip-ups (`MAX_RIPS`).

On `bus.txt`, N7 fails in file order. Forcing it rips up N2 and N4, and N4's re-route then rips up N6. That is 3 rip-ups, and the final order is N1 N3 N5 N7 N8 N9 N2 N4 N6.

**Complexity:** one search is O(V) with V = 3·W·H grid points (at most 6 moves per point, plus a DR3 check of 9 lookups per via). A whole problem costs O(S·V), where S is the number of branch searches including re-routes.

---

## Grading

```bash
python3 grade.py maze --sub .                  # all graded cases
python3 grade.py maze --sub . --only core      # core cases only (intermediate checkpoint)
```

| Case | Check | Result |
|---|---|---|
| `open`, `block`, `tree` | points and order match `tests/maze/expected/*.out` exactly | PASS |
| `multi` | all nets legal, cost ≤ 1.15 × reference | 134 vs 130 (bound 149.5): PASS |
| `bus` | all nets legal, cost ≤ 1.15 × reference | 207 vs 232 (bound 266.8): PASS |
| `multi_draw` | valid SVG with every net labelled | PASS |

---

## Alternatives study (`experiments/`)

Nothing in `experiments/` is used by `run.py`. The variants reuse `route.py` without changing it.

### Methods compared

| Name | What changes compared with the submitted router | Based on |
|---|---|---|
| `lee_ripup` | Nothing: this is the submitted router | Lee 1961 |
| `lee_no_ripup` | Rip-up switched off, to show why it is needed | |
| `shortest_first`, `longest_first` | First net order by pin bounding-box half-perimeter | net-ordering heuristics |
| `mst_pins` | Each net's pins join in Prim minimum-spanning-tree order | Prim 1957 |
| `short_mst` | `shortest_first` and `mst_pins` together | |
| `dijkstra_early` | Heap search that stops when the target pin is popped | Dijkstra 1959 |
| `astar` | Same, ordered by cost + Manhattan distance to the pin | Hart, Nilsson, Raphael 1968 |
| `pathfinder` | Negotiated congestion: nets may share cells at first, and shared cells and DR3-conflicting vias get dearer each round until nothing is shared (≤ 40 rounds or 15 s) | McMurchie & Ebeling 1995 |

### Running them

```bash
# 1. the two public cases (multi.txt and bus.txt by default)
python3 experiments/bench.py --suite public

# 2. families shaped like the hidden cases: 12×9 with a block, 20×14 with via cost 3,
#    22×12 split by a wall with two gaps
python3 experiments/bench.py --suite families --seeds 6

# 3. scaling: grid and net count grow together (about 1 net per 25 cells), ~80 s
python3 experiments/bench.py --suite scale --seeds 5 --sizes 16x12 24x18 32x24

# 4. figures from the CSV files
python3 experiments/plot.py

# write the generated inputs as .txt files to run them through run.py
python3 experiments/gen_cases.py experiments/cases --seeds 5
```

Useful options:

- `--methods NAME ...` runs only some of the methods.
- `--tag NAME` adds a suffix to the CSV name, so a second run doesn't overwrite the first.

`bench.py` writes `experiments/results/<suite>.csv` and prints a table. `plot.py` writes `experiments/results/scale_*.png` and `families_*.png`.

### Reading the results

| Column | Meaning |
|---|---|
| `complete` | every net routed and `check_solution` found no DR1–DR3 violation (a line starting with `!!` is printed if any method returns a violation) |
| `cost ratio` | total cost ÷ the cheapest complete result of *any method in this study* on the same case. It compares the methods with each other; it is not the grader's reference |
| `time` | wall-clock seconds per problem, one run, no warm-up |
| `searches`, `rips` | branch searches and rip-ups needed |
| `exp/search` | points expanded per search; use this to judge the search itself |


---

## Report scripts (`experiments/report/`)

Each script prints or draws one "Report" item from the slides.

| Script | Slide item | Command |
|---|---|---|
| `report1_2_bus.py` | Report 1: `bus.txt` cost, WL, vias, net order, rip-ups, run time. Report 2: VIA_COST 1, 2, 3, 5 | `python3 experiments/report/report1_2_bus.py` |
| `report3_dr3_cost.py` | Report 3: cost DR3 adds to each `bus.txt` net, with each net re-routed with DR3 on and off while the other nets stay fixed; also each net's minimum via count | `python3 experiments/report/report3_dr3_cost.py` |
| `report4_labels.py` | Report 4: grid points labelled per branch, Lee full fill vs. A* | `python3 experiments/report/report4_labels.py` |
| `figures.py` | Lee wave-label figure for `block.txt` → `results/lee_wave.png` | `python3 experiments/report/figures.py` |

```bash
python3 run.py route tests/maze/visible/bus.txt -o results/bus.txt
python3 run.py draw  tests/maze/visible/bus.txt results/bus.txt -o results/bus.svg
```

---

## Reproducing every number in the slides

```bash
python3 grade.py maze --sub .                                  # results table, pass/fail
python3 experiments/report/report1_2_bus.py                    # Report 1 and 2
python3 experiments/report/report3_dr3_cost.py                 # Report 3 table
python3 experiments/report/report4_labels.py                   # Report 4
python3 experiments/bench.py --suite public                    # alternatives on the public cases
python3 experiments/bench.py --suite families --seeds 6        # hidden-like families
python3 experiments/bench.py --suite scale --seeds 5           # scaling
python3 experiments/plot.py                                    # figures
```

---

## Known limitations

- **Ping-pong:** rip-up frees whole nets, so two nets can keep ripping each other up. On `multi.txt`, N1 and N5 cause 12 of the 19 rip-ups before the history cost settles it.
- **Large grids:** on random 32 × 24 grids with about 30 nets, only 2 of 5 cases complete; PathFinder completes 4.
- **Margin on hidden-like inputs:** on inputs shaped like the hidden cases, the cost is 9–15% above the best method in the study, close to the 1.15× bound.
- **Net order:** it is file order plus a first-in, first-out retry queue. There is no smarter first ordering.

---

## References

- C. Y. Lee, "An algorithm for path connections and its applications," *IRE Trans. Electronic Computers*, vol. EC-10, no. 3, pp. 346–365, 1961.
- E. W. Dijkstra, "A note on two problems in connexion with graphs," *Numerische Mathematik*, vol. 1, pp. 269–271, 1959.
- P. E. Hart, N. J. Nilsson and B. Raphael, "A formal basis for the heuristic determination of minimum cost paths," *IEEE Trans. Systems Science and Cybernetics*, vol. 4, no. 2, pp. 100–107, 1968.
- L. McMurchie and C. Ebeling, "PathFinder: a negotiation-based performance-driven router for FPGAs," *Proc. ACM FPGA*, pp. 111–117, 1995.
- R. C. Prim, "Shortest connection networks and some generalizations," *Bell System Technical Journal*, vol. 36, no. 6, pp. 1389–1401, 1957.
- A. B. Kahng, J. Lienig, I. L. Markov and J. Hu, *VLSI Physical Design: From Graph Partitioning to Timing Closure*, Springer, 2011.
- J. D. Hunter, "Matplotlib: A 2D graphics environment," *Computing in Science & Engineering*, vol. 9, no. 3, pp. 90–95, 2007 (used for plots).
