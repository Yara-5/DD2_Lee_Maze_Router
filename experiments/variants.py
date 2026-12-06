"""Alternatives to the rip-up router, for the alternatives study (experiments only).

1. Ordering variants   reordered(): net order (file / shortest first / longest first) and
                       pin order inside a net (file / minimum-spanning-tree order).
2. A* search           AStarRouter / DijkstraRouter: a branch is found by a goal-directed search
                       with early exit instead of labelling the whole grid.
3. Negotiated          route_pathfinder(): PathFinder (McMurchie and Ebeling, FPGA 1995). Nets may
   congestion          share cells at first; shared cells and DR3-conflicting vias get more
                       expensive every iteration, until no sharing is left.

Everything reuses the project's route.py (the baseline) without changing it.
"""
import copy
import heapq
import os
import sys
import time
from collections import deque
from contextlib import contextmanager

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import route as router
from route import BLOCK, INT_MAX, LAYERS, MAX_RIPS, ORDER, _Router
from classes import RoutedNet, RoutingResult

STATS = {"expanded": 0, "searches": 0, "rips": 0}   # work counters (reset by the caller)


@contextmanager
def counting_fill():
    """Count the cells the baseline's full fill labels (each is expanded once)."""
    orig_fill, orig_rip = router._fill, _Router._rip

    def wrapped_fill(label, move_cost, tree):
        orig_fill(label, move_cost, tree)
        STATS["searches"] += 1
        STATS["expanded"] += sum(1 for col in label for c in col for v in c if 0 <= v < INT_MAX)

    def wrapped_rip(self, net_id):
        STATS["rips"] += 1
        return orig_rip(self, net_id)
    router._fill, _Router._rip = wrapped_fill, wrapped_rip
    try:
        yield
    finally:
        router._fill, _Router._rip = orig_fill, orig_rip


# 1. ordering variants
def _hpwl(net):
    xs, ys = [q[0] for q in net.pins], [q[1] for q in net.pins]
    return max(xs) - min(xs) + max(ys) - min(ys)


def _mst_order(pins):
    """Prim's algorithm on Manhattan distance, starting at the first pin: the order pins join."""
    order, rest = [pins[0]], list(pins[1:])
    while rest:
        best = min(rest, key=lambda q: min(abs(q[0] - o[0]) + abs(q[1] - o[1]) for o in order))
        rest.remove(best)
        order.append(best)
    return order


def reordered(p, net_order="file", pin_order="file"):
    """A copy of the problem with the nets and/or the pins of each net reordered."""
    q = copy.deepcopy(p)
    if pin_order == "mst":
        for n in q.nets:
            n.pins = _mst_order(n.pins)
    if net_order == "short":
        q.nets.sort(key=_hpwl)           # stable: ties keep file order
    elif net_order == "long":
        q.nets.sort(key=_hpwl, reverse=True)
    return q


# driver shared by the rip-up variants
def route_with(cls, p, max_rips=MAX_RIPS):
    """Same driver as router.route_problem, but with a chosen router class."""
    r = cls(p)
    queue = deque(range(1, len(p.nets) + 1))
    failed, rips = [], 0
    while queue:
        net_id = queue.popleft()
        ok, ripped = r.route_net(net_id)
        if not ok:
            failed.append(net_id)
        rips += len(ripped)
        if rips <= max_rips:
            queue.extend(ripped)
        else:
            failed.extend(ripped)
    result = RoutingResult()
    result.nets = [r.routed[i] for i in sorted(r.routed)]
    result.failed = [p.nets[i - 1].name for i in sorted(set(failed) - set(r.routed))]
    return result


# 2. A* search
class AStarRouter(_Router):
    """Branch search with a priority queue ordered by g + h, h = Manhattan distance to the target.
    h never overestimates (a wire step cuts it by at most 1 and costs at least 1; a via leaves it
    unchanged), so the branch cost equals the full-fill result. Stops when the target is popped.
    The forced (rip-up) search still uses the baseline fill."""
    use_h = True

    def _move_cost(self, net_id, frm, dx, dy, dl):
        p = self.p
        x, y, l = frm
        nx, ny, nl = x + dx, y + dy, l + dl
        if not (0 <= nx < p.width and 0 <= ny < p.height and 0 <= nl < LAYERS):
            return None
        if dl == 0:
            if (dy != 0) if l != 1 else (dx != 0):          # DR2
                return None
            c = 1
        else:
            if self._via_neighbours(net_id, min(l, nl), x, y):   # DR3
                return None
            c = p.via_cost
        return c + self.hist.get((nx, ny, nl), 0)

    def _search(self, net_id, tree, target, force=False):
        if force:
            return super()._search(net_id, tree, target, True)
        STATS["searches"] += 1
        tx, ty = target[0], target[1]
        h = (lambda c: abs(c[0] - tx) + abs(c[1] - ty)) if self.use_h else (lambda c: 0)
        base = self.base
        g = {c: 0 for c in tree}
        prev = {}
        heap = [(h(c), 0, c) for c in tree]
        heapq.heapify(heap)
        while heap:
            _, gc, cur = heapq.heappop(heap)
            if gc > g[cur]:
                continue
            if cur == target:
                path = [cur]
                while path[-1] in prev:
                    path.append(prev[path[-1]])
                return path[::-1]
            STATS["expanded"] += 1
            for dx, dy, dl in ORDER:
                c = self._move_cost(net_id, cur, dx, dy, dl)
                if c is None:
                    continue
                nxt = (cur[0] + dx, cur[1] + dy, cur[2] + dl)
                if nxt != target and base[nxt[0]][nxt[1]][nxt[2]] == BLOCK:
                    continue
                ng = gc + c
                if ng < g.get(nxt, INT_MAX):
                    g[nxt] = ng
                    prev[nxt] = cur
                    heapq.heappush(heap, (ng + h(nxt), ng, nxt))
        return None


class DijkstraRouter(AStarRouter):
    """A* with h = 0: isolates the effect of early exit from the effect of the heuristic."""
    use_h = False


# 3. negotiated congestion
def route_pathfinder(p, max_iters=40, pf0=0.5, growth=1.8, hist_step=1.0, time_limit=60.0):
    """PathFinder-style negotiated congestion on the three-layer grid.

    Cost of entering a cell c for net n:   (1 + hist[c]) * (1 + pf * (other nets using c))
    A via adds (via_cost + hist_via) * (1 + pf * (other nets' vias within the DR3 neighbourhood)).
    Iteration 1 uses pf = 0 (sharing is free); pf then starts at pf0 and grows by `growth`.
    Each iteration rips up and reroutes every net; cells used by several nets and vias that break
    DR3 are 'overused' and get history cost. Stops when nothing is overused.
    Blocks and all pins stay hard obstacles (DR1), so a net never enters another net's pin."""
    W, H = p.width, p.height
    hard = router._base_grid(p)                          # BLOCK on blocks and every pin
    pins_all = {(x, y, 0) for n in p.nets for x, y in n.pins}
    users, via_users, hist, hist_via = {}, {}, {}, {}
    routes, cells_of, vias_of, dead = {}, {}, {}, set()
    state = {"pf": 0.0}

    def via_nbrs(nid, cut, x, y):
        s = set()
        for ax in (-1, 0, 1):
            for ay in (-1, 0, 1):
                u = via_users.get((cut, x + ax, y + ay))
                if u:
                    s |= u
        s.discard(nid)
        return s

    def cost(nid, cur, dx, dy, dl):
        x, y, l = cur
        nx, ny, nl = x + dx, y + dy, l + dl
        if not (0 <= nx < W and 0 <= ny < H and 0 <= nl < LAYERS):
            return None
        if dl == 0 and ((dy != 0) if l != 1 else (dx != 0)):
            return None
        dest = (nx, ny, nl)
        u = users.get(dest)
        m = (1 + hist.get(dest, 0)) * (1 + state["pf"] * (len(u) if u else 0))
        if dl == 0:
            return m
        cut = min(l, nl)
        v = len(via_nbrs(nid, cut, x, y))
        return (p.via_cost + hist_via.get((cut, x, y), 0)) * (1 + state["pf"] * v) + (m - 1)

    def find_branch(nid, tree, target):
        STATS["searches"] += 1
        g = {c: 0.0 for c in tree}
        prev = {}
        heap = [(0.0, i, c) for i, c in enumerate(tree)]
        heapq.heapify(heap)
        cnt = len(heap)
        while heap:
            gc, _, cur = heapq.heappop(heap)
            if gc > g[cur]:
                continue
            if cur == target:
                path = [cur]
                while path[-1] in prev:
                    path.append(prev[path[-1]])
                return path[::-1]
            STATS["expanded"] += 1
            for dx, dy, dl in ORDER:
                c = cost(nid, cur, dx, dy, dl)
                if c is None:
                    continue
                nxt = (cur[0] + dx, cur[1] + dy, cur[2] + dl)
                if nxt != target and hard[nxt[0]][nxt[1]][nxt[2]] == BLOCK:
                    continue
                ng = gc + c
                if ng < g.get(nxt, float("inf")):
                    g[nxt] = ng
                    prev[nxt] = cur
                    cnt += 1
                    heapq.heappush(heap, (ng, cnt, nxt))
        return None

    def remove(nid):
        for c in cells_of.pop(nid, ()):
            users[c].discard(nid)
        for v in vias_of.pop(nid, ()):
            via_users[v].discard(nid)
        routes.pop(nid, None)

    def add(nid, branches, tree):
        cells_of[nid] = {c for c in tree if c not in pins_all}
        vias_of[nid] = {(min(a[2], b[2]), a[0], a[1]) for br in branches for a, b in zip(br, br[1:]) if a[2] != b[2]}
        for c in cells_of[nid]:
            users.setdefault(c, set()).add(nid)
        for v in vias_of[nid]:
            via_users.setdefault(v, set()).add(nid)
        routes[nid] = branches

    def conflicts():
        bad_cells = [c for c, s in users.items() if len(s) > 1]
        bad_nets = set()
        for c in bad_cells:
            bad_nets |= users[c]
        bad_vias = []
        for (cut, x, y), s in via_users.items():
            if not s:
                continue
            u = set()
            for ax in (-1, 0, 1):
                for ay in (-1, 0, 1):
                    u |= via_users.get((cut, x + ax, y + ay), set())
            if len(u) > 1:
                bad_vias.append((cut, x, y))
                bad_nets |= u
        return bad_cells, bad_vias, bad_nets

    t0, it = time.time(), 0
    for it in range(1, max_iters + 1):
        for nid, net in enumerate(p.nets, start=1):
            if nid in dead:
                continue
            remove(nid)
            tree = {(net.pins[0][0], net.pins[0][1], 0)}
            branches = []
            for x, y in net.pins[1:]:
                b = find_branch(nid, tree, (x, y, 0))
                if b is None:
                    dead.add(nid)                      # walled in by blocks and pins
                    break
                branches.append(b)
                tree.update(b)
            else:
                add(nid, branches, tree)
        bad_cells, bad_vias, bad_nets = conflicts()
        if not bad_nets or time.time() - t0 > time_limit:
            break
        for c in bad_cells:
            hist[c] = hist.get(c, 0) + hist_step
        for v in bad_vias:
            hist_via[v] = hist_via.get(v, 0) + hist_step
        state["pf"] = pf0 if it == 1 else state["pf"] * growth

    _, _, bad_nets = conflicts()
    bad = dead | bad_nets
    result = RoutingResult()
    result.nets = [RoutedNet(p.nets[i - 1].name, routes[i]) for i in sorted(routes) if i not in bad]
    result.failed = [p.nets[i - 1].name for i in sorted(bad)]
    return result, {"iterations": it}
