"""Report 4: grid points labelled per branch on bus.txt, Lee full fill vs. A* (Manhattan heuristic), each net re-searched with all others fixed."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import sys, heapq; import route as R
from run import parse_problem
from route import route_problem, BLOCK, INT_MAX
p=parse_problem(ROOT + '/tests/maze/visible/bus.txt'); res=route_problem(p)
name2id={n.name:i+1 for i,n in enumerate(p.nets)}
pins={(x,y,0) for n in p.nets for x,y in n.pins}
cap={}
of=R._fill
def f(label,mc,tree):
    of(label,mc,tree)
    cap['lee']=sum(1 for col in label for c in col for v in c if 0<=v<INT_MAX)
    cap['mc']=mc
R._fill=f
rows=[]
for rn in res.nets:
    i=name2id[rn.name]
    r=R._Router(p)
    for o in res.nets:
        j=name2id[o.name]
        if j==i: continue
        for br in o.branches:
            for c in br:
                r.base[c[0]][c[1]][c[2]]=BLOCK
                if c not in pins: r.owner[c]=j
            for a,b in zip(br,br[1:]):
                if a[2]!=b[2]: r.via_owner[(min(a[2],b[2]),a[0],a[1])]=j
    net=p.nets[i-1]; tree={(net.pins[0][0],net.pins[0][1],0)}
    for k,(x,y) in enumerate(net.pins[1:]):
        t=(x,y,0); br=r._search(i,tree,t); lee=cap['lee']; mc=cap['mc']
        # A*
        h=lambda c: abs(c[0]-x)+abs(c[1]-y)
        g={c:0 for c in tree}; pq=[(h(c),0,c) for c in tree]; heapq.heapify(pq); closed=set(); cost=None
        while pq:
            fv,gv,c=heapq.heappop(pq)
            if c in closed: continue
            closed.add(c)
            if c==t: cost=gv; break
            for dx,dy,dl in R.ORDER:
                m=mc(c,dx,dy,dl)
                if m is None: continue
                n=(c[0]+dx,c[1]+dy,c[2]+dl)
                lab=r.base[n[0]][n[1]][n[2]]
                if lab==BLOCK and n!=t and n not in tree: continue
                if gv+m<g.get(n,INT_MAX): g[n]=gv+m; heapq.heappush(pq,(gv+m+h(n),gv+m,n))
        bc=sum(1 if a[2]==b[2] else p.via_cost for a,b in zip(br,br[1:]))
        rows.append((rn.name,k+1,lee,len(closed),bc,cost))
        tree.update(br)
tl=ta=0
for row in rows: print(*row); tl+=row[2]; ta+=row[3]
print('total',tl,ta, len(rows), 'cells', p.width*p.height*3)
