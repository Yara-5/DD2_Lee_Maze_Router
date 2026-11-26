''' Routing Algorithm'''

from dataclasses import dataclass, field

from classes import Block, Net, Problem, RoutedNet, RoutingResult

BLOCK = -1
INT_MAX = 1 << 31
LAYERS = 3

ORDER = [(0, 1, 0), (1, 0, 0), (0, -1, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1)]


def route_problem(p) -> RoutingResult:
    grid = _base_grid(p)
    via_owner = {}                           # (cut, x, y) -> net_id; cut 0 = 1-2, 1 = 2-3
    result = RoutingResult()

    for net_id, net in enumerate(p.nets, start=1):
        routed = RoutedNet(net.name)
        tree = {(net.pins[0][0], net.pins[0][1], 0)}
        for x, y in net.pins[1:]:            # pins join in file order
            branch = _search(p, grid, via_owner, net_id, tree, (x, y, 0))
            if branch is None:
                break
            routed.branches.append(branch)
            tree.update(branch)
        else:                                # commit the net to the grid
            for x, y, l in tree:
                grid[x][y][l] = BLOCK
            for br in routed.branches:
                for a, b in zip(br, br[1:]):
                    if a[2] != b[2]:
                        via_owner[(min(a[2], b[2]), a[0], a[1])] = net_id
            result.nets.append(routed)
            continue
        result.failed.append(net.name)       # failed
    return result


def rip_up():
    pass


def _base_grid(p):
    grid = [[[INT_MAX] * LAYERS for _ in range(p.height)] for _ in range(p.width)]
    for b in p.blocks:                
        for l in (range(LAYERS) if b.layer is None else [b.layer]):
            for x in range(max(b.x1, 0), min(b.x2, p.width - 1) + 1):
                for y in range(max(b.y1, 0), min(b.y2, p.height - 1) + 1):
                    grid[x][y][l] = BLOCK
    for net in p.nets:                       # DR1
        for x, y in net.pins:
            if grid[x][y][0] == BLOCK:
                raise ValueError(f"Net {net.name}: pin ({x},{y}) lies inside a block")
            grid[x][y][0] = BLOCK
    return grid


def _step_ok(p, via_owner, net_id, cell, dx, dy, dl):
    """Is the move cell -> cell+(dx,dy,dl) legal? DR2 direction and DR3"""
    x, y, l = cell
    nx, ny, nl = x + dx, y + dy, l + dl
    if not (0 <= nx < p.width and 0 <= ny < p.height and 0 <= nl < LAYERS):     # grid bounds
        return False
    if dl == 0:                              # DR2
        return dy == 0 if l != 1 else dx == 0
    cut = min(l, nl)                         # DR3
    for ax in (-1, 0, 1):
        for ay in (-1, 0, 1):
            o = via_owner.get((cut, x + ax, y + ay))
            if o is not None and o != net_id:
                return False
    return True


def _cost(p, dl):
    return p.via_cost if dl else 1


def _fill(p, label, step_ok, tree):
    """Wavefront by cost level"""
    levels = {0: list(tree)}
    while levels:
        d = min(levels)
        for cur in levels.pop(d):
            x, y, l = cur
            if label[x][y][l] != d:          # already set
                continue
            for dx, dy, dl in ORDER:
                if not step_ok(cur, dx, dy, dl):
                    continue
                nx, ny, nl = x + dx, y + dy, l + dl
                nd = d + _cost(p, dl)
                if nd < label[nx][ny][nl]:   # never true for BLOCK (-1)
                    label[nx][ny][nl] = nd
                    levels.setdefault(nd, []).append((nx, ny, nl))


def _trace(p, label, step_ok, target):
    """From the target, step to the first neighbour (N,E,S,W,Up,Down) with label + cost == label."""
    cur, branch = target, [target]
    while label[cur[0]][cur[1]][cur[2]] != 0:
        d = label[cur[0]][cur[1]][cur[2]]
        for dx, dy, dl in ORDER:
            prv = (cur[0] + dx, cur[1] + dy, cur[2] + dl)
            if not (0 <= prv[0] < p.width and 0 <= prv[1] < p.height and 0 <= prv[2] < LAYERS):
                continue
            lp = label[prv[0]][prv[1]][prv[2]]
            if 0 <= lp < INT_MAX and lp + _cost(p, dl) == d and step_ok(prv, -dx, -dy, -dl):
                break
        else:
            raise RuntimeError(f"traceback stuck at {cur}")   # should be impossible
        cur = prv
        branch.append(cur)
    return branch[::-1]                      # starts at the tree point, ends at the pin


def _search(p, grid, via_owner, net_id, tree, target):
    """One branch from tree to target, Works on a copy of grid"""
    label = [[c[:] for c in col] for col in grid]
    label[target[0]][target[1]][target[2]] = INT_MAX        # open only the target pin
    for x, y, l in tree:
        label[x][y][l] = 0
    step_ok = lambda cell, dx, dy, dl: _step_ok(p, via_owner, net_id, cell, dx, dy, dl)
    _fill(p, label, step_ok, tree)
    if label[target[0]][target[1]][target[2]] == INT_MAX:
        return None
    return _trace(p, label, step_ok, target)