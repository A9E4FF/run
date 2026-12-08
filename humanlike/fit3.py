import json,math,sys,numpy as np
from scipy.optimize import minimize
FEATS=['same','xo','bc','back']
def load(path):
    D=[]
    for l in open(path):
        r=json.loads(l);sc=r['scores']
        sc=[(m,max(-9,min(9,s))) for m,s in sc]
        if r['played'] not in dict(sc): continue
        b=max(s for _,s in sc);F=r['feat']
        keep=[(m,s) for m,s in sc if not (F[m]['net']<=-0.5 and b-s>0.3)]
        if not keep: keep=sc
        names=[m for m,_ in keep]
        if r['played'] not in names: continue      # human played a filtered move: not scorable
        D.append(dict(ph=0 if r['pieces']<14 else 1 if r['pieces']<24 else 2,
            loss=np.array([b-s for _,s in keep]),X=np.array([[ (F[m][f] or 0) for f in FEATS] for m in names],float),
            y=names.index(r['played']),n=len(names),elo=r['elo'],id=r['id']))
    return D
def pack(D):
    n=np.array([d['n'] for d in D]);off=np.concatenate([[0],np.cumsum(n)])
    return dict(loss=np.concatenate([d['loss'] for d in D]),X=np.vstack([d['X'] for d in D]),off=off,n=n,
                yidx=off[:-1]+np.array([d['y'] for d in D]))
def logp(P,mp,beta):   # returns per-candidate log prob
    T1,T2,w=mp
    base=(1-w)*np.exp(-P['loss']/T1)+w*np.exp(-P['loss']/T2)    # unnormalised mixture (each part normalised separately below)
    return base
def probs(P,mp,beta):
    T1,T2,w=mp;off=P['off']
    a=np.exp(-P['loss']/T1);c=np.exp(-P['loss']/T2)
    za=np.add.reduceat(a,off[:-1]);zc=np.add.reduceat(c,off[:-1])
    pm=(1-w)*a/np.repeat(za,P['n'])+w*c/np.repeat(zc,P['n'])
    s=pm*np.exp(P['X']@beta)
    z=np.add.reduceat(s,off[:-1]);return s/np.repeat(z,P['n'])
def nll(P,mp,beta):
    p=probs(P,mp,beta);return -np.mean(np.log(np.maximum(p[P['yidx']],1e-9)))
if __name__=='__main__':
    tr=load('/mnt/project-files/frisian/humanlike/d3_fit.jsonl');te=load('/mnt/project-files/frisian/humanlike/d3_heldout.jsonl')
    print(len(tr),len(te))
    PP=json.load(open('/tmp/w/mix_params_nogift.json'))
    res={'mix':[],'beta':[]}
    import itertools
    for ph in range(3):
        P=pack([d for d in tr if d['ph']==ph]);Pt=pack([d for d in te if d['ph']==ph])
        mp=tuple(PP[ph]);beta=np.zeros(4)
        base=nll(P,mp,beta);print('phase',ph,'n',len(P['n']),'NLL start',round(base,4))
        for it in range(3):
            r=minimize(lambda b:nll(P,mp,b),beta,method='L-BFGS-B');beta=r.x
            grid=list(itertools.product([0.1,0.15,0.2,0.3,0.45],[2,3,4,6,9],[0.35,0.5,0.65,0.8,0.9]))
            mp=min(grid,key=lambda g:nll(P,g,beta))
        print('  fitted mix',mp,'beta',dict(zip(FEATS,np.round(beta,2))),'train NLL',round(nll(P,mp,beta),4),'| heldout NLL no-style',round(nll(Pt,tuple(PP[ph]),np.zeros(4)),4),'-> style',round(nll(Pt,mp,beta),4))
        res['mix'].append(list(mp));res['beta'].append(list(beta))
    json.dump(res,open('/tmp/w/style_params.json','w'));print(res)
