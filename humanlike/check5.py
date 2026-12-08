import json,numpy as np,sys
sys.path.insert(0,'/tmp/w')
from fit7 import load
from fit3 import pack,probs
H='/mnt/project-files/frisian/humanlike/'
te=load([H+'d3_heldout.jsonl',H+'d4_heldout.jsonl'])
for d in te: d['X']=d['X'][:,[0,1,2,3,6]]
S=json.load(open('/tmp/w/style5_params.json'))
for ph,pn in ((0,'endgame'),(1,'middle'),(2,'opening')):
    D=[d for d in te if d['ph']==ph];P=pack(D);p=probs(P,tuple(S['mix'][ph]),np.array(S['beta'][ph]));off=P['off']
    L=P['loss'];y=P['yidx']
    line=f'{pn:8s} top1 human {np.mean(L[y]<1e-9):.3f} sampler {np.add.reduceat(p*(L<1e-9),off[:-1]).mean():.3f} | loss>1 human {np.mean(L[y]>1):.3f} sampler {np.add.reduceat(p*(L>1),off[:-1]).mean():.3f}'
    for k,nm in enumerate(['same','xo','bc','back']):
        x=P['X'][:,k];av=np.add.reduceat(x,off[:-1])>0
        line+=f' | {nm} {P["X"][y,k][av].mean():.3f}/{np.add.reduceat(p*x,off[:-1])[av].mean():.3f}'
    x=P['X'][:,4];av=np.add.reduceat(np.abs(x),off[:-1])>0
    line+=f' | colspread mean change human {x[y][av].mean():+.3f} sampler {np.add.reduceat(p*x,off[:-1])[av].mean():+.3f}; increases: human {np.mean(x[y][av]>0.005):.1%} sampler {np.add.reduceat(p*(x>0.005),off[:-1])[av].mean():.1%}'
    print(line)
