"""Input generators for the experiments. Writes problems in the project's .txt format.

    python experiments/gen_cases.py OUTDIR [--seeds N]

Families (all random, pins kept at least 2 apart, pins never inside a block):
  a      12 x 9, one block on a straight path, 6 nets
  b      20 x 14, 13 nets, via cost 3, two blocks
  c      22 x 12, a wall on every layer with two 2-cell gaps, 8 nets (most cross the wall)
  scale  W x H, one net per ~25 grid cells, two random blocks (used for scaling plots)
"""
import argparse
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import run  # Problem, Block, Net


def _pin(rnd, prob, used, xr, yr):
    for _ in range(10000):
        q = (rnd.randrange(*xr), rnd.randrange(*yr))
        if any(max(abs(q[0] - u[0]), abs(q[1] - u[1])) < 2 for u in used):
            continue
        if any(b.layer in (None, 0) and b.x1 <= q[0] <= b.x2 and b.y1 <= q[1] <= b.y2 for b in prob.blocks):
            continue
        used.append(q)
        return q
    raise RuntimeError("could not place a pin; the grid is too crowded")


def _nets(rnd, prob, n, sizes=(2, 3)):
    used = []
    for i in range(n):
        prob.nets.append(run.Net(f"N{i + 1}", [_pin(rnd, prob, used, (0, prob.width), (0, prob.height))
                                               for _ in range(rnd.choice(sizes))]))


def family_a(seed):
    rnd = random.Random(seed)
    p = run.Problem(12, 9, 2)
    p.blocks = [run.Block(None, 5, 2, 6, 6)]
    _nets(rnd, p, 6)
    return p


def family_b(seed):
    rnd = random.Random(1000 + seed)
    p = run.Problem(20, 14, 3)
    p.blocks = [run.Block(None, 8, 3, 9, 5), run.Block(1, 3, 9, 6, 10)]
    _nets(rnd, p, 13, sizes=(2, 2, 3))
    return p


def family_c(seed, nnets=8, gap=2):
    rnd = random.Random(2000 + seed)
    p = run.Problem(22, 12, 2)
    gaps, wall_x = [3, 8], 11
    open_rows = {y for g in gaps for y in range(g, g + gap)}
    ys = [y for y in range(12) if y not in open_rows]
    segs, start = [], None
    for y in range(13):
        if y < 12 and y in ys and start is None:
            start = y
        if (y == 12 or y not in ys) and start is not None:
            segs.append((start, y - 1))
            start = None
    p.blocks = [run.Block(None, wall_x, a, wall_x, b) for a, b in segs]
    used = []
    for i in range(nnets):
        cross = rnd.random() < 0.8
        pins = []
        for j in range(rnd.choice([2, 2, 3])):
            left = (j % 2 == 0) if cross else rnd.random() < 0.5
            pins.append(_pin(rnd, p, used, (0, 11) if left else (12, 22), (0, 12)))
        p.nets.append(run.Net(f"N{i + 1}", pins))
    return p


def scale(W, H, seed):
    rnd = random.Random(W * 100003 + H * 1009 + seed)
    p = run.Problem(W, H, 2)
    for _ in range(2):
        bw, bh = max(1, W // 8), max(1, H // 6)
        x, y = rnd.randrange(2, W - bw - 2), rnd.randrange(2, H - bh - 2)
        p.blocks.append(run.Block(None, x, y, x + bw, y + bh))
    _nets(rnd, p, max(4, W * H // 25))
    return p


def write_case(p, path, comment=""):
    with open(path, "w") as f:
        if comment:
            f.write(f"# {comment}\n")
        f.write(f".grid {p.width} {p.height}\n.via_cost {p.via_cost}\n")
        for b in p.blocks:
            f.write(f".block {'*' if b.layer is None else b.layer + 1} {b.x1} {b.y1} {b.x2} {b.y2}\n")
        for n in p.nets:
            f.write(f".net {n.name} " + " ".join(f"{x} {y}" for x, y in n.pins) + "\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("outdir")
    ap.add_argument("--seeds", type=int, default=5)
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    for s in range(a.seeds):
        for name, p in (("a", family_a(s)), ("b", family_b(s)), ("c", family_c(s))):
            write_case(p, os.path.join(a.outdir, f"{name}_seed{s}.txt"), f"family {name}, seed {s}")
        for W, H in ((16, 12), (24, 18), (32, 24)):
            write_case(scale(W, H, s), os.path.join(a.outdir, f"scale_{W}x{H}_seed{s}.txt"),
                       f"scale {W}x{H}, seed {s}")
    print(f"wrote {len(os.listdir(a.outdir))} files to {a.outdir}")


if __name__ == "__main__":
    main()
