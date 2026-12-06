''' Routing Algorithm
Cells are (x, y, l), l 0-based: 0 = M1, 1 = M2, 2 = M3.  M1/M3 run east-west, M2 north-south.

`base` holds BLOCK for everything no net may enter (blocks, ALL pins, cells of routed nets)
and INT_MAX elsewhere. A search copies it, opens only the target pin, sets the tree to 0 and
fills labels. In *force* mode the cells of other routed nets (and via-spacing conflicts) become
enterable with a penalty; the nets that were crossed are ripped up and queued for rerouting.
'''

from dataclasses import dataclass, field

from classes import Block, Net, Problem, RoutedNet, RoutingResult
from collections import deque

BLOCK = -1
INT_MAX = 1 << 60
LAYERS = 3
PEN = 30          # extra cost for taking over another net's cell / breaking via spacing
MAX_RIPS = 200    # total rip-ups allowed before giving up
HIST_STEP = 1     # cost added to a cell each time a rip-up happens on it

# Traceback order as (dx, dy, dl)
ORDER = [(0, 1, 0), (1, 0, 0), (0, -1, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1)]


def _base_grid(p):
    base = [[[INT_MAX] * LAYERS for _ in range(p.height)] for _ in range(p.width)]
    for b in p.blocks:
        for l in (range(LAYERS) if b.layer is None else [b.layer]):
            for x in range(max(b.x1, 0), min(b.x2, p.width - 1) + 1):
                for y in range(max(b.y1, 0), min(b.y2, p.height - 1) + 1):
                    base[x][y][l] = BLOCK
    for net in p.nets:                       # DR1: every pin is off-limits until opened
        for x, y in net.pins:
            if base[x][y][0] == BLOCK:
                raise ValueError(f"Net {net.name}: pin ({x},{y}) lies inside a block")
            base[x][y][0] = BLOCK
    return base


def _fill(label, move_cost, tree):
    """label every reachable cell with its min cost from the tree."""
    levels = {0: list(tree)}
    while levels:
        d = min(levels)
        for cur in levels.pop(d):
            x, y, l = cur
            if label[x][y][l] != d:          # stale entry
                continue
            for dx, dy, dl in ORDER:
                c = move_cost(cur, dx, dy, dl)
                if c is None:
                    continue
                nx, ny, nl = x + dx, y + dy, l + dl
                if d + c < label[nx][ny][nl]:    # never true for -1
                    label[nx][ny][nl] = d + c
                    levels.setdefault(d + c, []).append((nx, ny, nl))


def _trace(p, label, move_cost, target):
    """From the target, step to the first neighbour with label + cost == label"""
    cur, branch = target, [target]
    while label[cur[0]][cur[1]][cur[2]] != 0:
        d = label[cur[0]][cur[1]][cur[2]]
        for dx, dy, dl in ORDER:
            prv = (cur[0] + dx, cur[1] + dy, cur[2] + dl)
            if not (0 <= prv[0] < p.width and 0 <= prv[1] < p.height and 0 <= prv[2] < LAYERS):
                continue
            lp = label[prv[0]][prv[1]][prv[2]]
            if not 0 <= lp < INT_MAX:        # blocked or unreached
                continue
            c = move_cost(prv, -dx, -dy, -dl)    # the forward move is prv -> cur
            if c is not None and lp + c == d:
                break
        else:
            raise RuntimeError(f"traceback stuck at {cur}")   # should be impossible
        cur = prv
        branch.append(cur)
    return branch[::-1]                      # starts at the tree point, ends at the pin


class _Router:
    def __init__(self, p):
        self.p = p
        self.base = _base_grid(p)
        self.via_owner = {}      # (cut, x, y) -> net_id; cut 0 = 1-2, 1 = 2-3
        self.owner = {}          # non-pin cell of a routed net -> net_id
        self.routed = {}         # net_id -> RoutedNet
        self.hist = {}           # cell -> number of rip-ups there (discourages repeat fights)

    # DR3: ids of OTHER nets with neighboring vias on this cut
    def _via_neighbours(self, net_id, cut, x, y):
        out = set()
        for ax in (-1, 0, 1):
            for ay in (-1, 0, 1):
                o = self.via_owner.get((cut, x + ax, y + ay))
                if o is not None and o != net_id:
                    out.add(o)
        return out

    def _search(self, net_id, tree, target, force=False):
        """One branch from `tree` to `target`, or None"""
        p = self.p
        label = [[c[:] for c in col] for col in self.base]
        label[target[0]][target[1]][target[2]] = INT_MAX        # open only the target pin
        if force:                                               # other nets' cells: enterable
            for (x, y, l) in self.owner:
                label[x][y][l] = INT_MAX
        for x, y, l in tree:
            label[x][y][l] = 0

        def move_cost(frm, dx, dy, dl):
            x, y, l = frm
            nx, ny, nl = x + dx, y + dy, l + dl
            if not (0 <= nx < p.width and 0 <= ny < p.height and 0 <= nl < LAYERS):
                return None
            if dl == 0:                                          # DR2
                if (dy != 0) if l != 1 else (dx != 0):
                    return None
                c = 1
            else:
                c = p.via_cost
                if self._via_neighbours(net_id, min(l, nl), x, y):   # DR3
                    if not force:
                        return None
                    c += PEN
            if force and (nx, ny, nl) in self.owner:             # DR1 (rip-up cost)
                c += PEN
            return c + self.hist.get((nx, ny, nl), 0)

        _fill(label, move_cost, tree)
        if label[target[0]][target[1]][target[2]] == INT_MAX:
            return None
        return _trace(p, label, move_cost, target)

    def _victims(self, net_id, branch):
        """Nets to rip up"""
        v = set()
        for c in branch:
            if c in self.owner:
                v.add(self.owner[c])
        for a, b in zip(branch, branch[1:]):
            if a[2] != b[2]:
                v |= self._via_neighbours(net_id, min(a[2], b[2]), a[0], a[1])
        return v

    def _rip(self, net_id):
        """Free a whole routed net"""
        for c in [c for c, o in self.owner.items() if o == net_id]:
            del self.owner[c]
            self.base[c[0]][c[1]][c[2]] = INT_MAX
            self.hist[c] = self.hist.get(c, 0) + HIST_STEP
        for k in [k for k, o in self.via_owner.items() if o == net_id]:
            del self.via_owner[k]
        del self.routed[net_id]

    def route_net(self, net_id):
        net = self.p.nets[net_id - 1]
        routed = RoutedNet(net.name)
        tree = {(net.pins[0][0], net.pins[0][1], 0)}
        ripped = []
        for x, y in net.pins[1:]:            # pins in file order
            target = (x, y, 0)
            branch = self._search(net_id, tree, target)
            if branch is None:               # no free path, force through
                branch = self._search(net_id, tree, target, force=True)
                if branch is None:
                    return False, ripped     # blocked by walls/pins even when forcing
                for v in self._victims(net_id, branch):
                    self._rip(v)
                    ripped.append(v)
            routed.branches.append(branch)
            tree.update(branch)

        pins = {(px, py, 0) for n in self.p.nets for px, py in n.pins}
        for c in tree:                       # commit
            self.base[c[0]][c[1]][c[2]] = BLOCK
            if c not in pins:
                self.owner[c] = net_id
        for br in routed.branches:
            for a, b in zip(br, br[1:]):
                if a[2] != b[2]:
                    self.via_owner[(min(a[2], b[2]), a[0], a[1])] = net_id
        self.routed[net_id] = routed
        return True, ripped


def route_problem(p, max_rips=MAX_RIPS) -> RoutingResult:
    r = _Router(p)
    queue = deque(range(1, len(p.nets) + 1))     # nets in file order
    failed, rips = [], 0
    while queue:
        net_id = queue.popleft()
        ok, ripped = r.route_net(net_id)
        if not ok:
            failed.append(net_id)
        rips += len(ripped)
        if rips <= max_rips:
            queue.extend(ripped)                 # retry ripped nets after the others
        else:
            failed.extend(ripped)                # give up on them
    result = RoutingResult()
    result.nets = [r.routed[i] for i in sorted(r.routed)]
    result.failed = [p.nets[i - 1].name for i in sorted(set(failed) - set(r.routed))]
    return result

# For verification
def check_solution(p, result):
    """checks: DR1-DR3, pins connected, cost = WL + via_cost * vias"""
    errs, cell_net, vias, cost = [], {}, [], 0
    pin_net = {(x, y, 0): n.name for n in p.nets for x, y in n.pins}
    errs += [f"net {n} not routed" for n in result.failed]
    for net in result.nets:
        cells = {c for br in net.branches for c in br}
        for c in cells:
            if cell_net.setdefault(c, net.name) != net.name:
                errs.append(f"DR1: {c} used by {cell_net[c]} and {net.name}")
            if pin_net.get(c, net.name) != net.name:
                errs.append(f"DR1: {net.name} uses pin {c} of {pin_net[c]}")
            for b in p.blocks:
                if (b.layer in (None, c[2]) and b.x1 <= c[0] <= b.x2 and b.y1 <= c[1] <= b.y2):
                    errs.append(f"{net.name} enters a block at {c}")
        for br in net.branches:
            for a, b in zip(br, br[1:]):
                if a[2] != b[2]:
                    vias.append((min(a[2], b[2]), a[0], a[1], net.name))
                else:
                    dx, dy = abs(a[0] - b[0]), abs(a[1] - b[1])
                    if dx + dy != 1 or (dy if a[2] != 1 else dx):
                        errs.append(f"DR2: bad step {a}->{b} in {net.name}")
        errs += [f"{net.name}: pin {c} not connected" for c in
                 ((x, y, 0) for x, y in next(n for n in p.nets if n.name == net.name).pins)
                 if c not in cells]
        cost += net.wirelength + p.via_cost * net.vias
    for i, (c1, x1, y1, n1) in enumerate(vias):
        for c2, x2, y2, n2 in vias[i + 1:]:
            if c1 == c2 and n1 != n2 and max(abs(x1 - x2), abs(y1 - y2)) < 2:
                errs.append(f"DR3: vias of {n1} and {n2} at ({x1},{y1}),({x2},{y2}) cut {c1}")
    return errs, cost