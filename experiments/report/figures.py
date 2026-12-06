"""Lee wave-label figure for block.txt (needs matplotlib): python3 experiments/report/figures.py"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt, numpy as np
from matplotlib.patches import Rectangle, Circle
from PIL import Image
import route as R
from run import parse_problem
# --- Lee wave labels for block.txt
p=parse_problem(ROOT + '/tests/maze/visible/block.txt')
cap={}
of=R._fill
def f(label,mc,tree): of(label,mc,tree); cap['L']=[[c[:] for c in col] for col in label]
R._fill=f
res=R.route_problem(p); R._fill=of
L=np.array(cap['L'],dtype=float)  # W,H,3
br=res.nets[0].branches[0]
fig,axs=plt.subplots(1,3,figsize=(13,3.6))
names=['M1 (east-west)','M2 (north-south)','M3 (east-west)']
for l in range(3):
    ax=axs[l]; A=L[:,:,l].T.copy()
    for x in range(p.width):
        for y in range(p.height):
            v=A[y,x]
            if v<0: ax.add_patch(Rectangle((x-.5,y-.5),1,1,color='#9aa3ad'))
            elif v<R.INT_MAX:
                ax.add_patch(Rectangle((x-.5,y-.5),1,1,color=plt.cm.YlOrBr(0.15+0.75*v/ L[L<R.INT_MAX].max()),ec='white',lw=.5))
                ax.text(x,y,int(v),ha='center',va='center',fontsize=8,color='#222')
    pts=[(c[0],c[1]) for c in br if c[2]==l]
    for a,b in zip(br,br[1:]):
        if a[2]==l and b[2]==l: ax.plot([a[0],b[0]],[a[1],b[1]],color='#1d3557',lw=3)
    for c in br:
        if c[2]==l: ax.plot(c[0],c[1],'o',ms=5,color='#1d3557')
    for a,b in zip(br,br[1:]):
        if a[2]!=b[2] and l in (a[2],b[2]): ax.plot(a[0],a[1],'s',ms=11,mfc='none',mec='black',mew=2)
    ax.set_xlim(-.5,p.width-.5); ax.set_ylim(-.5,p.height-.5); ax.set_aspect('equal')
    ax.set_title(names[l],fontsize=12); ax.set_xticks(range(p.width)); ax.set_yticks(range(p.height)); ax.tick_params(labelsize=7)
plt.tight_layout(); os.makedirs(os.path.join(ROOT,'results'),exist_ok=True); plt.savefig(os.path.join(ROOT,'results/lee_wave.png'),dpi=200); print('wrote results/lee_wave.png')
