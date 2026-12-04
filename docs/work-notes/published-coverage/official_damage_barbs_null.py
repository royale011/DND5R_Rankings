"""Certify whole fixed-card projections when the new SCC catalogue cannot produce an eligible enemy d20."""
from concurrent.futures import ProcessPoolExecutor
from functools import cache
import argparse
import json
import sqlite3
import zlib
from official_damage import CACHE
from official_damage_barbs_inputs import SCRATCH,OUT,entry,key_digest,original
from official_damage_barbs_run import archived
from official_damage_barbs_full import revision
from official_damage_barbs_kernel import program
from official_damage_barbs_actions import has_save,burning,present
from official_damage_barbs_reserved import portfolio
from official_damage_retention import current_raw,changes,combine
from dpr.retained_support import REGISTRY,registered,witnesses
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import LANES,CLASSES,targets
from dpr.resource_matrix.subclasses import measure
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.adoption import probabilities
from dpr.resource_matrix.subclasses.deployment import preparation

def observed(routes):
    return any(has_save(e) or burning(e) for r in routes for tr in r.turns for e in tr)

def one(cls):
    specs={s.key:s for s in catalog()};rel=revision();physical=program()[1];scope=original();signed=inspected=0
    live=CACHE/'active-run.json'
    if not live.is_file():return cls,0,0
    meta=json.loads(live.read_text('utf8'))
    if (meta.get('rules'),meta.get('dice'))!=('52ca0263c602ca2e','0cd4cb57a7bde991'):return cls,0,0
    folder=SCRATCH/("full-"+rel[:16]);folder.mkdir(exist_ok=True,parents=True)
    for lv in (9,10,11,12,13,14,15,16,17,18,19,20,8,7,6,5,4,3,2,1):
        base={l:engine.native(cls,lv,l) for l in LANES};old=None;physical_scan={};batch=archived(cls,lv)
        retained=registered(REGISTRY.stat().st_mtime_ns).get((cls,lv),{}) if REGISTRY.is_file() else {}
        db=sqlite3.connect(folder/f"{cls}-{lv}.sqlite3",timeout=120)
        db.execute("CREATE TABLE IF NOT EXISTS measured(k TEXT PRIMARY KEY,v BLOB NOT NULL) WITHOUT ROWID")
        try:
            for key in batch:
                if (key,lv,LANES[0]) not in scope or key.startswith("Fighter/Eldritch Knight/") or (folder/(key_digest(key)[:18]+f"-{lv}.json.gz")).exists():continue
                spec=specs.get(key);share,refund,_=entry(key,lv);payer=next(iter(refund),"")
                for opt,w in probabilities(cls,lv,spec).items():
                    if not w:continue
                    ports=portfolio(key,lv,measure.make_portfolios(cls,lv,spec,opt,base))
                    for lane in LANES:
                        wanted=retained.get((key,opt,lane))
                        if wanted:ports[lane]=[*ports[lane],*witnesses(cls,lv,lane,ports[lane],wanted)]
                    keys=measure.lane_keys(ports,preparation(cls,lv,spec,opt))
                    for lane in LANES:
                        if lane.startswith("ranged"):continue  # The standard item shelf offers a real ranged save.
                        if observed(ports[lane]):continue
                        for self_scc in ([False,True] if share else [False]):
                            fee=payer if self_scc else ""
                            h=key_digest([rel,physical,cls,lv,repr(keys[lane]),"external",self_scc,fee])
                            if db.execute("SELECT 1 FROM measured WHERE k=?",(h,)).fetchone():continue
                            if h not in physical_scan:
                                expanded=engine.extend(cls,lv,lane,ports[lane],targets()[lv,lane]);inspected+=1
                                same=not observed(expanded) and not any(present(r,fee) for r in expanded)
                                if same and self_scc and lane.endswith("aoe"):
                                    other=ports[lane.replace("aoe","burst")]
                                    compared=engine.alternatives("Fighter" if cls=="EldritchKnight" else cls,lv,lane,other)
                                    same=not observed([r for r,_ in compared]) and not any(present(r,fee) for r in other)
                                physical_scan[h]=same
                            if not physical_scan[h]:continue
                            if old is None:
                                raw,_=current_raw(cls,lv,CACHE/meta["folders"][cls]);old=combine(raw,changes(cls,lv,meta))
                            v=old[key][opt][lane]
                            with db:db.execute("INSERT OR IGNORE INTO measured VALUES (?,?)",(h,zlib.compress(json.dumps(v,ensure_ascii=False,separators=(",",":")).encode(),3)))
                            signed+=1
        finally:db.close()
    return cls,inspected,signed
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--classes",nargs="+",default=[*CLASSES,"EldritchKnight","ValorTurret"]);o=p.parse_args()
    with ProcessPoolExecutor(1,max_tasks_per_child=1) as pool:
        for f in [pool.submit(one,c) for c in o.classes]:print("无敌方成功触发的完整菜单",f.result(),flush=True)
