import json,numpy as np,sys
sys.path.insert(0,'/tmp/w')
from fit7 import load
from fit3 import pack,probs
H='/mnt/project-files/frisian/humanlike/'
te=load([H+'d3_heldout.jsonl',H+'d4_heldout.jsonl'])
for d in te: d['X']=d['X'][:,[0,1,2,3,6]]
S=json.load(open('/tmp/w/style5_params.json'))
def lerp(x,xs,ys):
    if x<=xs[0]: return ys[0]
    for i in range(1,len(xs)):
        if x<=xs[i]: return ys[i-1]+(ys[i]-ys[i-1])*(x-xs[i-1])/(xs[i]-xs[i-1])
    return ys[-1]
K=[1400,1650,1950,2250,2500,2600,2700]
W=lambda e:lerp(e,K,[1.4,1.2,1.0,0.8,0.7,0.62,0.55]);T=lambda e:lerp(e,K,[2.0,2.0,1.0,0.8,0.7,0.62,0.55])
Ps=[pack([d for d in te if d['ph']==ph]) for ph in range(3)]
def rates(slider,shift):
    e=slider+shift;top=l1=l2=n=0
    for ph in range(3):
        P=Ps[ph];T1,T2,w=S['mix'][ph];p=probs(P,(T1,T2*T(e),min(.97,w*W(e))),np.array(S['beta'][ph]));off=P['off'];L=P['loss']
        top+=np.add.reduceat(p*(L<1e-9),off[:-1]).sum();l1+=np.add.reduceat(p*(L>1),off[:-1]).sum();l2+=np.add.reduceat(p*(L>2),off[:-1]).sum();n+=len(off)-1
    return top/n,l1/n,l2/n
print('slider | old build (no shift): top1, loss>1pawn, loss>2 | new build (+200): top1, loss>1, loss>2')
for s in (1400,1600,1800,2000,2100,2200,2300,2400,2500):
    a=rates(s,0);b=rates(s,200);print(s,' '.join(f'{x:.3f}' for x in a),'|',' '.join(f'{x:.3f}' for x in b))
