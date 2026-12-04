"""Compare regenerated legal states and their mutually exclusive ticket probabilities."""
from __future__ import annotations
from collections import Counter,defaultdict
from pathlib import Path
from types import SimpleNamespace
from . import cold_cards,sources
from .schema import digest,normal,pack
from .catalog import Catalog
from .build import Builder
from .loads import Resolver

class PublishedResolver:
    lookup=Builder.lookup
    def __init__(self,db):
        self.db=db;self.byname=defaultdict(set)
        for kind,name,source,rid in db.execute('select kind,name,source,id from resource'):
            self.byname[kind,normal(name),''].add(rid);self.byname[kind,normal(name),source.lower()].add(rid)
        for alias,rid,src,kind in db.execute("select a.alias,r.id,r.source,r.kind from alias a join resource r on r.id=a.id where a.reason='printed short name'"):
            self.byname[kind,alias,src.lower()].add(rid)

def signature(options):
    """Weighted multiset of sets, independent of local SQLite row numbers."""
    out=Counter()
    for weight,choices in options:out[tuple(sorted(set(choices)))]+=weight
    return {k:round(v,13) for k,v in out.items()}

def predicted(resolver,identity,level,window,stock,variant='same',paid=False):
    ss,*_=cold_cards.modules();subject=ss[identity]
    from books import optional_shelves
    books=tuple([subject.book,*sorted(optional_shelves(subject,variant!='same')-{subject.book})]) if not subject.mapped else tuple(sorted(optional_shelves(subject)))
    return [(w,tuple(resolver.state(v,books,paid,identity) for v in opts)) for w,opts in cold_cards.options(identity,level,window,stock,variant=variant,paid=paid)]

def control(catalog,resolver,key,lv,wi=0,gi=0,var='same',paid=False):
    branch='paid' if paid else 'ordinary';c=catalog._part('profiles',str(lv))
    observed=defaultdict(list);actual={}
    for candidate,share,h in c.execute("""select i.candidate,m.literal,p.state_hash from incidence i join profile p on p.n=i.n
        join local_mass m on m.n=i.mass where p.identity=? and p.variant=? and p.level=? and p.profile like ? and i.window=? and i.stock=? order by i.candidate,i.member""",(key,var,lv,branch+'.%',wi,gi)):
        observed[candidate].append(h);actual[candidate]=float(share)
    target=signature([(actual[a],b) for a,b in observed.items()])
    fresh=predicted(resolver,key,lv,wi,gi,var,paid)
    lookup={digest(pack(q).encode()):q for _,opts in fresh for q in opts}
    new=signature([(w,[digest(pack(v).encode()) for v in opts]) for w,opts in fresh])
    if target==new:return {'equal':True,'candidates':len(new),'choices':len(lookup)}
    import json,zlib
    old={h:json.loads(zlib.decompress(c.execute('select payload from state_set where digest=?',(h,)).fetchone()[0])) for group in set(target)-set(new) for h in group}
    old_rows=list(old.values());diff={}
    for h,after in lookup.items():
        if any(h in group for group in target):continue
        def compare(a):
            fields={}
            for k in a.keys()|after.keys():
                if a.get(k)==after.get(k):continue
                if k in ('selection','unresolved'):
                    for j in set(a.get(k,{}))|set(after.get(k,{})):
                        x,y=map(set,(a.get(k,{}).get(j,()),after.get(k,{}).get(j,())))
                        if x!=y:fields[k+'.'+j]=[sorted(x-y),sorted(y-x)]
                else:fields[k]=[a.get(k),after.get(k)]
            return fields
        if old_rows:
            delta=min((compare(row) for row in old_rows),key=lambda d:(len(d),len(str(d))))
            for name,v in delta.items():diff.setdefault(name,v)
    return {'equal':False,'count':[len(target),len(new)],'exact_groups':len(set(target)&set(new)),'fields':diff,'masses':[sorted(target.values()),sorted(new.values())]}

def audit(source, levels, output, *, all_windows=False):
    import json,hashlib
    source=Path(source);checked=[];problems=[]
    with Catalog(source,include_historical=True) as c:
        r=Resolver(PublishedResolver(c.conn))
        for lv in levels:
            budget=c._part('profiles',str(lv))
            identities=budget.execute("select distinct identity,variant,case when profile like 'paid.%' then 1 else 0 end from profile order by 1,2,3")
            for key,variant,paid in identities:
                if key in ('EldritchKnight','ValorTurret') or not c.publication_status.get(key,{'status':None})=='included':continue
                # One deterministic rotating position per identity and level for the
                # smoke audit; --all-windows also checks the other fifteen.
                pos=hashlib.sha256(str((key,lv,variant,paid)).encode()).digest()
                for wi,si in (((i,j)for i in range(4)for j in range(4)) if all_windows else ((pos[0]%4,pos[1]%4),)):
                    try:rec=control(c,r,key,lv,wi,si,variant,bool(paid))
                    except Exception as e:rec={'equal':False,'error':repr(e)}
                    (checked if rec['equal'] else problems).append([key,lv,wi,si,variant,paid,rec])
            Path(output).write_text(json.dumps({'completed_level':lv,'checked':checked,'differences':problems},ensure_ascii=False,separators=(',',':')),'utf8')
            print('Level',lv,'exact',len(checked),'requiring review',len(problems),flush=True)
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('reference',type=Path);p.add_argument('out',type=Path);p.add_argument('levels',type=int,nargs='+');p.add_argument('--all-windows',action='store_true');a=p.parse_args()
    audit(a.reference,a.levels,a.out,all_windows=a.all_windows)
