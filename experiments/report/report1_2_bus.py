"""Report 1 and 2 on bus.txt: cost, WL, vias, net order, rip-ups, branch-search label counts, and the VIA_COST sweep (1, 2, 3, 5). Run from anywhere: python3 experiments/report/report1_2_bus.py"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import sys, time, json, copy
import route as R
from run import parse_problem
from route import route_problem, check_solution, INT_MAX

def instrument():
    log = {'order': [], 'rips': [], 'fills': []}
    of, orn, orip = R._fill, R._Router.route_net, R._Router._rip
    def f(label, mc, tree):
        of(label, mc, tree)
        log['fills'].append(sum(1 for col in label for c in col for v in c if 0 <= v < INT_MAX))
    def rn(self, nid):
        ok, rp = orn(self, nid)
        log['order'].append((self.p.nets[nid-1].name, ok, [self.p.nets[v-1].name for v in rp]))
        return ok, rp
    R._fill, R._Router.route_net = f, rn
    return log, (of, orn)
def restore(o): R._fill, R._Router.route_net = o

out = {}
for case in ['multi', 'bus']:
    p = parse_problem(ROOT + f'/tests/maze/visible/{case}.txt')
    log, o = instrument()
    t = time.perf_counter(); res = route_problem(p); dt = time.perf_counter() - t
    restore(o)
    errs, cost = check_solution(p, res)
    # time over 20 runs
    ts=[]
    for _ in range(20):
        t=time.perf_counter(); route_problem(p); ts.append(time.perf_counter()-t)
    out[case] = dict(cost=cost, wl=res.wirelength, vias=res.vias, errs=errs, order=log['order'],
                     fills=log['fills'], time_ms=1000*min(ts), per_net=[(n.name, n.wirelength, n.vias, len(n.branches)) for n in res.nets])
    # file order without ripup
    rr = R._Router(p); fo = []
    for i in range(1, len(p.nets)+1):
        b = rr.base
        # try non-force only
        net = p.nets[i-1]; tree={(net.pins[0][0],net.pins[0][1],0)}; ok=True
        for x,y in net.pins[1:]:
            br = rr._search(i, tree, (x,y,0))
            if br is None: ok=False; break
            tree.update(br)
        fo.append((net.name, ok))
        if ok: rr.route_net(i)
    out[case]['strict_file_order'] = fo

# via cost sweep on bus
p0 = parse_problem(ROOT + '/tests/maze/visible/bus.txt')
sweep = []
for vc in [1,2,3,5]:
    p = copy.deepcopy(p0); p.via_cost = vc
    log, o = instrument(); res = route_problem(p); restore(o)
    errs, cost = check_solution(p, res)
    rips = sum(len(r) for _,_,r in log['order'])
    sweep.append(dict(vc=vc, wl=res.wirelength, vias=res.vias, cost=cost, ok=not errs, rips=rips, failed=res.failed))
out['sweep'] = sweep
print(json.dumps(out, indent=1, default=str))
