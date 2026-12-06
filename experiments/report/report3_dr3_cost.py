"""Report 3: for every bus.txt net, re-route it with all other nets fixed, once with DR3 and once with DR3 switched off, and print the cost DR3 added. Also prints each net's minimum via count (routed alone, VIA_COST 1000)."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import sys, json
import route as R
from run import parse_problem
from route import route_problem, check_solution, BLOCK
p = parse_problem(ROOT + '/tests/maze/visible/bus.txt')
res = route_problem(p)
name2id = {n.name:i+1 for i,n in enumerate(p.nets)}
pins = {(x,y,0) for n in p.nets for x,y in n.pins}
def state_without(skip):
    r = R._Router(p)
    for rn in res.nets:
        i = name2id[rn.name]
        if i==skip: continue
        for br in rn.branches:
            for c in br:
                r.base[c[0]][c[1]][c[2]]=BLOCK
                if c not in pins: r.owner[c]=i
            for a,b in zip(br,br[1:]):
                if a[2]!=b[2]: r.via_owner[(min(a[2],b[2]),a[0],a[1])]=i
        r.routed[i]=rn
    return r
orig = R._Router._via_neighbours
out=[]
for rn in res.nets:
    i=name2id[rn.name]
    r=state_without(i); ok,_=r.route_net(i); on=r.routed[i]
    R._Router._via_neighbours=lambda self,*a: set()
    r2=state_without(i); ok2,_=r2.route_net(i); off=r2.routed[i]
    R._Router._via_neighbours=orig
    c_on=on.wirelength+p.via_cost*on.vias; c_off=off.wirelength+p.via_cost*off.vias
    if on.branches!=off.branches:
        out.append(dict(net=rn.name,on=(on.wirelength,on.vias,c_on),off=(off.wirelength,off.vias,c_off),
          vias_on=[(a[0],a[1],min(a[2],b[2])+1) for br in on.branches for a,b in zip(br,br[1:]) if a[2]!=b[2]],
          vias_off=[(a[0],a[1],min(a[2],b[2])+1) for br in off.branches for a,b in zip(br,br[1:]) if a[2]!=b[2]],
          br_on=on.branches, br_off=off.branches))
for o in out:
    print(o['net'],'DR3 on',o['on'],'off',o['off']); print(' on ',o['vias_on']); print(' off',o['vias_off'])
    print(' br_on',o['br_on']); print(' br_off',o['br_off'])
# who blocks: via neighbours
json.dump(out,open(os.path.join(ROOT, 'experiments/results/dr3.json'), 'w'),default=str)
# min vias per net alone (via cost 1000)
import copy
tot=0
for i,n in enumerate(p.nets):
    q=copy.deepcopy(p); q.nets=[n]; q.via_cost=1000
    rr=route_problem(q); tot+=rr.vias; print('minvia',n.name,rr.vias, rr.wirelength)
print('sum min vias',tot)
