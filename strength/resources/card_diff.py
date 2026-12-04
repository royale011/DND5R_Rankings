"""Compare whole legal menus independently of SQLite IDs, plan ordering and duplicate interchangeable forms."""
from collections import Counter,defaultdict
from contextlib import closing
from pathlib import Path
from itertools import groupby
import math,sqlite3,json
from .schema import pack,digest

def ro(p):return sqlite3.connect(Path(p).resolve().as_uri()+'?mode=ro',uri=True)
def families(db):
    q="""select p.identity,p.variant,i.candidate%2,i.window,i.stock,i.candidate,m.literal,p.state_hash from incidence i
        join profile p on p.n=i.n join local_mass m on m.n=i.mass
        order by p.identity,p.variant,i.candidate%2,i.window,i.stock,i.candidate,i.member"""
    out={}
    for raw,family in groupby(db.execute(q),key=lambda x:x[:3]):
        windows={}
        for (win,stock),cells in groupby(family,key=lambda x:x[3:5]):
            cover=defaultdict(list)
            for _,alts in groupby(cells,key=lambda x:x[5]):
                group=list(alts);amount=group[0][6];assert all(row[6]==amount for row in group)
                cover[tuple(sorted({r[-1] for r in group}))].append(float(amount))
            windows[win,stock]=digest([[list(ids),round(math.fsum(w),13)] for ids,w in sorted(cover.items())])
        out[raw]=windows
    return out
def diff(base,fresh):
    base,fresh=Path(base),Path(fresh)
    import csv
    with (base/'public-scope.csv').open(encoding='utf-8-sig')as f:admit={r['identity']for r in csv.DictReader(f)if r['status']=='included'}|{'EldritchKnight','ValorTurret'}
    levels=[];allkeys=set()
    for lv in range(1,21):
        filename=f'resource-profiles-L{lv:02}.sqlite3'
        with closing(ro(base/filename))as old,closing(ro(fresh/filename))as new:
            a={k:v for k,v in families(old).items()if k[0] in admit};b=families(new)
            if set(a)!=set(b):raise ValueError(('mismatched public careers',lv,set(a)^set(b)))
            differences=[]
            for key in sorted(a):
                if a[key]==b[key]:continue
                loc=[(wi,gi) for (wi,gi),h in b[key].items() if a[key].get((wi,gi))!=h]
                allkeys.add(key[0]);differences.append([*key,loc])
            levels.append(dict(level=lv,portfolios=len(a),windows=sum(len(q)for q in a.values()),different=differences))
        print(lv,len(a),'changed',len(differences),flush=True)
    return dict(identities=sorted(allkeys),levels=levels)
if __name__=='__main__':
    import sys
    d=diff(*sys.argv[1:3]);Path(sys.argv[3]).write_text(json.dumps(d,ensure_ascii=False,separators=(',',':')),'utf8')
    print('Unique actually different careers',len(d['identities']))
