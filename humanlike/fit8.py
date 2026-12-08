import json,itertools,numpy as np,sys
sys.path.insert(0,'/tmp/w')
from fit7 import load
from fit3 import pack,probs,nll
from scipy.optimize import minimize
H='/mnt/project-files/frisian/humanlike/'
tr=load([H+'d3_fit.jsonl',H+'d4_fit.jsonl']);te=load([H+'d3_heldout.jsonl',H+'d4_heldout.jsonl'])
for D in (tr,te):
    for d in D: d['X']=d['X'][:,[0,1,2,3,6]]
S=json.load(open('/tmp/w/style_params.json'))
res={'mix':[],'beta':[]}
for ph in range(3):
    A=pack([d for d in tr if d['ph']==ph]);B=pack([d for d in te if d['ph']==ph])
    mp=tuple(S['mix'][ph]);beta=np.concatenate([S['beta'][ph],[0]])
    h4=nll({**B,'X':B['X'][:,:4]},mp,np.array(S['beta'][ph]))
    grid=list(itertools.product([0.1,0.15,0.2,0.3,0.45],[2,3,4,6,9],[0.35,0.5,0.65,0.8,0.9]))
    for it in range(3):
        beta=minimize(lambda b:nll(A,mp,b),beta,method='L-BFGS-B').x
        mp=min(grid,key=lambda g:nll(A,g,beta))
    print(ph,'mix',mp,'beta',np.round(beta,3),'heldout NLL old',round(h4,4),'new',round(nll(B,mp,beta),4))
    res['mix'].append(list(mp));res['beta'].append(list(beta))
json.dump(res,open('/tmp/w/style5_params.json','w'),default=float)
# band multipliers with the new model
def band(d,e): pass
