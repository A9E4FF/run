import json,pickle,numpy as np,sys
sys.path.insert(0,'/tmp/w')
from fit3 import FEATS,pack,probs,nll
from scipy.optimize import minimize
C=pickle.load(open('/tmp/w/compact3.pkl','rb'))
def load(paths):
    D=[]
    for path in paths:
      for l in open(path):
        r=json.loads(l);sc=[(m,max(-9,min(9,s))) for m,s in r['scores']]
        k=(r['id'],r['ply'])
        if r['played'] not in dict(sc) or k not in C: continue
        b=max(s for _,s in sc);F=r['feat']
        keep=[(m,s) for m,s in sc if not (F[m]['net']<=-0.5 and b-s>0.3)] or sc
        names=[m for m,_ in keep]
        if r['played'] not in names: continue
        base,cf=C[k]
        if any(m not in cf for m in names): continue
        X=np.array([[(F[m][f] or 0) for f in FEATS]+list(cf[m]) for m in names],float)
        D.append(dict(ph=0 if r['pieces']<14 else 1 if r['pieces']<24 else 2,loss=np.array([b-s for _,s in keep]),X=X,y=names.index(r['played']),n=len(names),base=base,key=k,names=names,pieces=r['pieces'],elo=r['elo']))
    return D
if __name__=='__main__':
    H='/mnt/project-files/frisian/humanlike/'
    tr=load([H+'d3_fit.jsonl',H+'d4_fit.jsonl']);te=load([H+'d3_heldout.jsonl',H+'d4_heldout.jsonl'])
    S=json.load(open('/tmp/w/style_params.json'))
    NM=['spread','rowspread','colspread','advance']
    print('absolute spread of the mover before moving (mean distance of own pieces from their centre), held-out positions')
    for ph,pn in ((0,'endgame <14'),(1,'middle 14-23'),(2,'opening 24+')):
        v=np.array([d['base'][0] for d in te if d['ph']==ph]);print(f'  {pn:13s} n={len(v)} mean {v.mean():.2f} p10 {np.percentile(v,10):.2f} median {np.median(v):.2f} p90 {np.percentile(v,90):.2f}')
    print('\nchange in spread caused by the chosen move (positions where the candidates differ)')
    for ph,pn in ((0,'endgame'),(1,'middle'),(2,'opening')):
        D=[d for d in te if d['ph']==ph and d['X'][:,4].max()>d['X'][:,4].min()];P=pack(D)
        Pp=dict(P);Pp['X']=P['X'][:,:4];ps=probs(Pp,tuple(S['mix'][ph]),np.array(S['beta'][ph]));off=P['off'];x=P['X'][:,4]
        hum=x[P['yidx']]
        # sample sampler outcomes
        rng=np.random.default_rng(0);samp=[]
        for i in range(len(D)):
            p=ps[off[i]:off[i+1]];j=rng.choice(len(p),size=20,p=p/p.sum());samp.extend(x[off[i]:off[i+1]][j])
        samp=np.array(samp)
        print(f' {pn:8s} n={len(D)}: human mean {hum.mean():+.3f}, median {np.median(hum):+.3f}, share of moves that increase spread {np.mean(hum>0.005):.1%}, decrease {np.mean(hum<-0.005):.1%} | sampler mean {samp.mean():+.3f}, increase {np.mean(samp>0.005):.1%}, decrease {np.mean(samp<-0.005):.1%}')
    print('\nIs spread just advancing? heldout NLL gain per move, weights per 1 sd, on top of the 4 style traits')
    sets={'advance only':[7],'spread only':[4],'advance + spread':[4,7],'row/col spread + advance':[5,6,7],'row spread only':[5],'col spread only':[6]}
    for ph,pn in ((0,'endgame'),(1,'middle'),(2,'opening')):
        A=pack([d for d in tr if d['ph']==ph]);B=pack([d for d in te if d['ph']==ph]);mp=tuple(S['mix'][ph]);b4=np.array(S['beta'][ph])
        base=nll({**B,'X':B['X'][:,:4]},mp,b4)
        print(pn)
        for nm,cols in sets.items():
            sd=A['X'][:,cols].std(0)
            fx=lambda P:{**P,'X':np.hstack([P['X'][:,:4],P['X'][:,cols]/sd])}
            Af,Bf=fx(A),fx(B)
            r=minimize(lambda b:nll(Af,mp,np.concatenate([b4,b])),np.zeros(len(cols)),method='L-BFGS-B')
            g=base-nll(Bf,mp,np.concatenate([b4,r.x]))
            print(f'   {nm:26s} gain {g:+.4f}  weights/sd',np.round(r.x,2))
