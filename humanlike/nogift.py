import sys,json,math,collections,random
sys.path.insert(0,'/tmp/w')
exec(open('/tmp/w/feat.py').read().split("# feature ->")[0])
test=load('/tmp/w/d2.jsonl')
rng=random.Random(5)
N=collections.Counter();agg=collections.defaultdict(float)
hum_filtered=0;hum_n=0;exp={'top':0,'l1':0,'gift_unj_before':0.0,'gift_unj_after':0.0};nl_b=nl_a=0.0
for r in rows:
    if r['id'] not in G or r not in test and False: pass
tid={r['id'] for r in test}
for r in rows:
    if r['id'] not in tid or r['id'] not in G: continue
    rp=replays(r['id'])
    if rp is None or r['ply']>=len(rp): continue
    pos,mv=rp[r['ply']]
    moves={F.canonical_move(pos,m):m for m in F.legal_moves(pos)}
    if r['played'] not in moves: continue
    sc=dict(cap(r['scores']));best=max(sc.values())
    P=mix.pr(r,*PP[phase(r)])
    bad=set()
    for cm,m in moves.items():
        net=val(pos,m)-q(F.apply_move(pos,m))
        if net<=-0.5 and best-sc[cm]>0.3: bad.add(cm)
    if len(bad)==len(moves): bad=set()
    z=sum(p for c,p in P.items() if c not in bad)
    Q={c:(0 if c in bad else p/z) for c,p in P.items()}
    hum_n+=1;hum_filtered+=r['played'] in bad
    exp['gift_unj_before']+=sum(P[c] for c in bad);exp['gift_unj_after']+=0
    exp['top']+=(sum(Q[c] for c in Q if best-sc[c]<1e-4),)[0]
    exp['l1']+=sum(Q[c] for c in Q if best-sc[c]>1)
    exp.setdefault('l1_before',0.0);exp['l1_before']+=sum(P[c] for c in P if best-sc[c]>1)
    exp.setdefault('top_before',0.0);exp['top_before']+=sum(P[c] for c in P if best-sc[c]<1e-4)
    if r['played'] in Q:
        nl_b-=math.log(max(P[r['played']],1e-6));nl_a-=math.log(max(Q[r['played']],1e-3))
print('test positions',hum_n)
print('humans: played a filtered move in %.1f%% of positions'%(100*hum_filtered/hum_n))
print('sampler before: unjustified-gift prob %.1f%%; after: 0'%(100*exp['gift_unj_before']/hum_n))
print('top1 before %.3f after %.3f | loss>1 before %.3f after %.3f'%(exp['top_before']/hum_n,exp['top']/hum_n,exp['l1_before']/hum_n,exp['l1']/hum_n))
print('NLL before %.3f after (floor 1e-3) %.3f'%(nl_b/hum_n,nl_a/hum_n))
