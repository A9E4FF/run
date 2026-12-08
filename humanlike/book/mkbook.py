import sys,json,collections
sys.path.insert(0,'/tmp/w');sys.path.insert(0,'/tmp/r/rules')
import build,frisian_ref as F
PLIES=10;MINN=3
def hubpos(pos):
    return pos.side[0].upper()+''.join(
        ('e' if not (p:=pos.board.get(F._num_to_rc(pos.n,n))) else (p[0] if p[1]=='m' else p[0].upper()))
        for n in range(1,51))
def hubmove(pos,m):
    s,e,t=m;a,b=pos.num(s),pos.num(e)
    return f"{a}x{b}"+''.join('x%d'%x for x in sorted(pos.num(q) for q in t)) if t else f"{a}-{b}"
def elo(h,k):
    v=h.get(k,'?');return int(v) if v.isdigit() else 0
tab=collections.defaultdict(collections.Counter);ng=0;seen=set()
for h,mv in build.games():
    if min(elo(h,'WhiteElo'),elo(h,'BlackElo'))<1800: continue
    r=build.replay(h,mv[:PLIES])
    if not r: continue
    ng+=1
    for pos,m in r: tab[hubpos(pos)][hubmove(pos,m)]+=1
book={}
for k,c in tab.items():
    n=sum(c.values())
    if n>=MINN: book[k]=dict(c.most_common())
print('games',ng,'positions',len(book))
# coverage check
cov=collections.Counter();tot=collections.Counter()
for h,mv in build.games():
    if min(elo(h,'WhiteElo'),elo(h,'BlackElo'))<1800: continue
    r=build.replay(h,mv[:PLIES])
    if not r: continue
    for L in (4,6,8,10):
        if len(r)>=L: tot[L]+=1; cov[L]+= all(hubpos(p) in book for p,_ in r[:L])
print({L:round(cov[L]/tot[L],2) for L in tot})
out={'plies':PLIES,'minGames':MINN,'games':ng,'minElo':1800,'book':{k:[[m,n] for m,n in v.items()] for k,v in book.items()}}
json.dump(out,open('/mnt/project-files/frisian/humanlike/book/book.json','w'),separators=(',',':'))
open('/mnt/project-files/frisian/humanlike/book/book.js','w').write('window.OPENING_BOOK='+json.dumps(out,separators=(',',':'))+';\n')
