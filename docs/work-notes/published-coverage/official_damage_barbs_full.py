"""Reprice the existing resource lattice with actual SCC preparations, staff, allies and summons."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor,as_completed
from functools import cache
import argparse
import hashlib
import json
from pathlib import Path
import sqlite3
import zlib
from official_damage_barbs_inputs import HERE,OUT,SCRATCH,entry,key_digest,original
from official_damage_barbs_actions import patched
from official_damage_barbs_kernel import program,Stream
from official_damage_barbs_run import Store,archived,write
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import LANES,CLASSES
from dpr.resource_matrix.subclasses import measure
from dpr.resource_matrix.subclasses.adoption import probabilities
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.deployment import preparation
from dpr.area_conditions import PreparedScopes

@cache
def helper_probability(lv):
    # The parent support_mix explicitly uses these thirteen classes with equal
    # prior mass conditional on a teammate who can spend this opportunity.
    from dpr.resource_matrix.subclasses.team_frequency import ALL
    return sum(entry(k,lv)[0] for k in ALL)/len(ALL)

def funded_scopes(base,cls,lv,spec,opt):
    p=helper_probability(lv);groups={}
    for variant,world in base.items():
        factors=((frozenset(),(1-p)**2),(frozenset({"sccFirstAlly"}),p*(1-p)),
                 (frozenset({"sccSecondAlly"}),(1-p)*p),(frozenset({"sccFirstAlly","sccSecondAlly"}),p*p))
        if variant=="own_only":factors=((frozenset(),1.),)
        groups[variant]={s|flag:base_w*w for s,base_w in world.items() for flag,w in factors if w}
    return PreparedScopes(groups,cls,lv,spec,opt)

def revision():
    paths=[HERE/n for n in ("official_damage_barbs_actions.py","official_damage_barbs_kernel.py","official_damage_barbs_full.py","official_damage_barbs_reserved.py",
                            "official-barbs-dpr-eligibility.csv.gz")]
    return hashlib.sha256(b"\0".join(p.read_bytes() for p in paths)).hexdigest()

def one(cls,lv,only=()):
    source=archived(cls,lv);old_levels=original();specs={s.key:s for s in catalog()}
    digest=revision();folder=SCRATCH/("full-"+digest[:16]);folder.mkdir(exist_ok=True,parents=True)
    stem,physical=program();stream=Stream(stem);store=Store(cls,lv,stream,physical)
    db=sqlite3.connect(folder/f"{cls}-{lv}.sqlite3",timeout=120)
    db.execute("CREATE TABLE IF NOT EXISTS measured(k TEXT PRIMARY KEY,v BLOB NOT NULL) WITHOUT ROWID")
    init={l:engine.native(cls,lv,l) for l in LANES};total=0;new=0;pool={};donor=None
    before="bafe201038edc02119792d68561afd28d1857d1ddf307959a3d3b98c1d8506c3"
    donor_path=SCRATCH/("full-"+before[:16])/f"{cls}-{lv}.sqlite3"
    proof=OUT/"official-barbs-dpr-order-proof.json"
    retained=[k for k in source if (k,lv,LANES[0]) in old_levels]
    if donor_path.is_file() and proof.is_file() and not any(entry(k,lv)[0] for k in retained):
        attested=json.loads(proof.read_text("utf8"))
        if attested.get("dice")==physical and attested.get("oldFull")==before and attested.get("unpaidCommonForBothTestedCards"):
            donor=sqlite3.connect(donor_path.as_uri()+"?mode=ro",uri=True)
    try:
        for key,cards in source.items():
            if only and key not in only or (key,lv,LANES[0]) not in old_levels:continue
            dest=folder/(key_digest(key)[:18]+f"-{lv}.json.gz")
            if dest.is_file():continue
            spec=specs.get(key);share,payers,elig=entry(key,lv);payer=next(iter(payers),"")
            from official_damage_barbs_reserved import portfolio,applicable,receipt
            record=[];results={}
            for option,w in probabilities(cls,lv,spec).items():
                if not w:continue
                ports=portfolio(key,lv,measure.make_portfolios(cls,lv,spec,option,init))
                from dpr.retained_support import REGISTRY,registered,witnesses
                kept=registered(REGISTRY.stat().st_mtime_ns).get((cls,lv),{}) if REGISTRY.is_file() else {}
                for lane0 in LANES:
                    wanted=kept.get((key,option,lane0))
                    if wanted:ports[lane0]=[*ports[lane0],*witnesses(cls,lv,lane0,ports[lane0],wanted)]
                scope=preparation(cls,lv,spec,option);sig=measure.lane_keys(ports,scope)
                funded=funded_scopes(scope,cls,lv,spec,option)
                for own in ([False,True] if share else [False]):
                    fee=payer if own else ""
                    wanted=[];codes={}
                    for lane in LANES:
                        h=key_digest([digest,physical,cls,lv,repr(sig[lane]),"external",own,fee])
                        codes[lane]=h
                        if h not in pool:
                            old=db.execute("SELECT v FROM measured WHERE k=?",(h,)).fetchone()
                            if not old and donor is not None and not own:
                                earlier=key_digest([before,physical,cls,lv,repr(sig[lane]),"external",False,""])
                                old=donor.execute("SELECT v FROM measured WHERE k=?",(earlier,)).fetchone()
                            if old:pool[h]=json.loads(zlib.decompress(old[0]))
                            else:wanted.append(lane)
                    if wanted:
                        with patched(cls,lv,own,fee,True):
                            _,_,answer=engine.solve_class_level(cls,lv,256,8192,engine.SEED,portfolios=ports,
                                   lanes=wanted,party=True,simulation=store,deployments=funded)
                        with db:
                            for lane,v in answer.items():
                                h=codes[lane];pool[h]=v
                                db.execute("INSERT OR IGNORE INTO measured VALUES (?,?)",(h,zlib.compress(json.dumps(v,ensure_ascii=False,separators=(",",":")).encode(),3)))
                        new+=len(answer)
                    for lane,h in codes.items():
                        total+=1;weight=w*(share if own else 1-share)
                        record.append((option,own,w,weight,lane,h));results[h]=pool[h]
            write(dest,dict(who=key,cls=cls,level=lv,rules=digest,dice=physical,paidFraction=share,payer=payer,
                           eligibility=elig,sourceReaction=receipt() if applicable(key,lv) else "",
                           helperProbability=helper_probability(lv),records=record,values=results))
            if len(pool)>256:pool.clear()
    finally:
        db.close();store.close();stream.close()
        if donor is not None:donor.close()
    return cls,lv,total,new

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--classes",nargs="+");p.add_argument("--levels",nargs="+",type=int,default=list(range(1,21)))
    p.add_argument("--ids",nargs="+");p.add_argument("--workers",type=int,default=1);a=p.parse_args()
    classes=a.classes or [*CLASSES,"EldritchKnight","ValorTurret"]
    tasks=[(c,l,tuple(a.ids or ())) for l in a.levels for c in classes]
    if a.workers==1:
        for task in tasks:print(one(*task),flush=True)
    else:
        with ProcessPoolExecutor(a.workers,max_tasks_per_child=1) as pool:
            for f in as_completed([pool.submit(one,*t) for t in tasks]):print(f.result(),flush=True)
