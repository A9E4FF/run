import sys,json,numpy as np
sys.path.insert(0,'/tmp/w')
import fit3
from fit3 import *
te=load('/mnt/project-files/frisian/humanlike/d3_heldout.jsonl');S=json.load(open('/tmp/w/style_params.json'))
PP=json.load(open('/tmp/w/mix_params_nogift.json'))
rows=[]
for ph in range(3):
    D=[d for d in te if d['ph']==ph];P=pack(D)
    for name,(mp,beta) in (('old',(tuple(PP[ph]),np.zeros(4))),('style',(tuple(S['mix'][ph]),np.array(S['beta'][ph])))):
        p=probs(P,mp,beta);off=P['off']
        top=np.add.reduceat(p*(P['loss']<1e-9),off[:-1]);l1=np.add.reduceat(p*(P['loss']>1),off[:-1])
        feat={f:[] for f in FEATS}
        for k,f in enumerate(FEATS):
            x=P['X'][:,k];avail=np.add.reduceat(x,off[:-1])>0
            exp=np.add.reduceat(p*x,off[:-1])[avail]; hum=P['X'][P['yidx'],k][avail]
            feat[f]=(avail.sum(),hum.mean(),exp.mean())
        rows.append((ph,name,len(D),top.mean(),l1.mean(),feat))
    hum_top=np.mean(P['loss'][P['yidx']]<1e-9);hum_l1=np.mean(P['loss'][P['yidx']]>1)
    print('phase',ph,'n',len(D),'human top1 %.3f loss>1 %.3f'%(hum_top,hum_l1))
    for r in rows[-2:]:
        print('  ',r[1],'top1 %.3f loss>1 %.3f'%(r[3],r[4]),' '.join('%s hum/sampler %.3f/%.3f(n=%d)'%(f,r[5][f][1],r[5][f][2],r[5][f][0]) for f in FEATS))
