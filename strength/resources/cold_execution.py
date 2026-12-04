"""Triangulate a choice-index discrepancy against the measured encounter participants."""
from __future__ import annotations
from pathlib import Path
import json
from .catalog import Catalog
from .schema import pack,digest
from .loads import Resolver
from .cold_checks import PublishedResolver,signature,predicted
from .cold_cards import modules
from ..function import FunctionStore

def compare(stage, rows):
    out=[];stage=Path(stage)
    with Catalog(stage,include_historical=True) as c, FunctionStore(stage) as f:
        resolver=Resolver(PublishedResolver(c.conn));ss,*unused=modules()
        from books import optional_shelves
        for key,lv,wi,gi,var,paid,*_ in rows:
            s=ss[key]
            ident=key+({'same':'','related':' [关联出版物]','selective':' [关联出版物·仅换燃烧之手]'}[var])+('@paid-drops' if paid else '')
            books=tuple([s.book,*sorted(optional_shelves(s,var!='same')-{s.book})]) if not s.mapped else tuple(sorted(optional_shelves(s)))
            cards=list(f.prepared(ident,lv,wi,gi));assert cards
            def forms(opts):return signature([(w,[digest(pack(q).encode()) for q in vv]) for w,vv in opts])
            now=predicted(resolver,key,lv,wi,gi,var,bool(paid));gen=forms(now)
            signed=forms([(r['weight'],[resolver.state(v,books,bool(paid),key) for v in r['profiles']]) for r in cards])
            hist=[];groups={}
            for r in c._part('profiles',str(lv)).execute("""select i.candidate,m.literal,p.state_hash from incidence i join profile p on p.n=i.n join local_mass m on m.n=i.mass where p.identity=? and p.variant=? and p.profile like ? and i.window=? and i.stock=?""",(key,var,('paid' if paid else 'ordinary')+'.%',wi,gi)):
                group,weight,sha=r
                groups.setdefault(group,(float(weight),[]))[1].append(sha)
            old=signature(groups.values())
            def print_dist(d):return [{'selection_state_sha256':list(k),'p':v} for k,v in sorted(d.items())]
            out.append(dict(identity=key,level=lv,window=wi,stock=gi,variant=var,paid=bool(paid),
                actual_equals_fresh=signed==gen,index_equals_actual=old==signed,index_equals_fresh=old==gen,
                merged_sources=sorted(set(r['source'] for r in cards)),signed_input_signatures=sorted({k for r in cards for k in r['profile_keys']}),
                resource=print_dist(old),actual=print_dist(signed),fresh=print_dist(gen)))
    return out
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('stage',type=Path);p.add_argument('contrast',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
    d=compare(a.stage,json.loads(a.contrast.read_bytes())['differences'])
    a.output.write_text(json.dumps(d,ensure_ascii=False,indent=1)+'\n','utf8')
    print([(k['identity'],k['level'],k['actual_equals_fresh'],k['index_equals_actual']) for k in d])
