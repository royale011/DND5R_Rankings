"""Certify a changed spell menu when every new die job loses the original coarse screen."""
import argparse
import json
import sqlite3
import time

from official_damage import CACHE,OPTIONAL_RULES_DICE,ROOT,bounded_dice
from official_damage_personal import frontier
from dpr.area_routing import with_free_area
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import LANES,Route,targets
from dpr.resource_matrix.subclasses import actor_origins,measure
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.deployment import preparation

SPELL="Searing Orb"
RANGED=("ranged_burst","ranged_sustained")
def uses_orb(r):
    return any(e.get("castSpell")==SPELL for turn in r.turns for e in turn)

def excluded_count(cls,level,lane,before,after,store):
    """Return the increase in candidate count if none can survive; otherwise decline."""
    target=targets()[level,lane]
    old=engine.extend(cls,level,lane,before,target)
    current=engine.extend(cls,level,lane,after,target)
    clean=[];extras=[]
    for r in current:
        if SPELL in r.name:
            if not uses_orb(r) or "［长投］" in r.name or "［近投］" in r.name:return None
            extras.append(r)
        else:
            clean.append(r)
    # Verify all old gear, ally, ledger, and near/far schedules survive in exactly
    # the same order. castSpell also distinguishes every new probability job.
    if not extras or old!=clean or any(uses_orb(r) for r in clean):return None
    affected={(r.access,r.deploy) for r in extras}
    eligible=actor_origins.mark_origins(cls,level,lane,[r for r in current
                            if (r.access,r.deploy) in affected or r.name=="随身短弓"])
    zero=Route("无有效路线",[[] for _ in range(3 if lane.endswith("sustained") else 1)],
        reach=120,ledger="已检索的候选在该情形没有可用伤害。",loadout="无")
    # access and deployment are both part of the original duplicate test, every
    # screening group and the long-throw pairing. Groups outside this subset
    # cannot affect an entrant. The actual 60 ft fallback is present as well.
    pairs=[];jobs=[];idx={};seen=set();new_ids=set();new_rows=0
    for r in [zero,*eligible]:
        job=engine.route_job(cls,level,lane,r,target)
        h=json.dumps(job,sort_keys=True,separators=(",",":"))
        if h not in idx:idx[h]=len(jobs);jobs.append(job)
        i=idx[h]
        alias=r.name if "［长投］" in r.name or "［近投］" in r.name else ""
        tag=(i,r.access,r.reach,r.loadout,r.occupied,r.portable_area,r.deploy,r.unit_opportunity,alias)
        if tag in seen:continue
        seen.add(tag);pairs.append((r,i))
        if SPELL in r.name:new_ids.add(i);new_rows+=1
    if not any(r.name=="随身短弓" for r,_ in pairs):return None
    def sample(work,n,seed):return with_free_area(work,n,seed,store)
    kept=frontier(lane,pairs,sample,jobs)
    return None if kept&new_ids else new_rows

def run(levels,limit,check,only_spec=None,only_option=None,paired=False,readonly=False):
    cls="Paladin";bounded_dice(cls)
    m=json.loads((CACHE/"active-run.json").read_text("utf8"));work=CACHE/m["folders"][cls]
    for lv in levels:
        dbpath=work/f"{cls}-{lv}-lanes.sqlite3"
        if not dbpath.exists():continue
        db=sqlite3.connect(dbpath,timeout=90)
        db.execute("CREATE TABLE IF NOT EXISTS orb_screens(k TEXT PRIMARY KEY,prior TEXT,entrants INTEGER,checked INTEGER) WITHOUT ROWID")
        from official_damage_policy import Stored,Missing
        present=CACHE/("dice-"+m["dice"])/f"{cls}-{lv}.sqlite3"
        donors=[CACHE/("dice-"+v)/f"{cls}-{lv}.sqlite3" for v in OPTIONAL_RULES_DICE if v!=m["dice"]]
        samples=Stored([present,*donors]) if readonly else measure.JobCache(present,donors)
        initial={l:engine.native(cls,lv,l) for l in LANES}
        tried=signed=witnessed=declined=0;start=time.process_time();visited=set();cached={}
        def decision(k,l,p,sc):
            from official_damage_decisions import decisions
            if k not in cached:cached[k]=decisions(cls,lv,l,p,sc,samples)
            return cached[k]
        try:
            for s in [None,*[s for s in catalog() if s.cls==cls]]:
                if only_spec is not None and (s.name if s else "")!=only_spec:continue
                for o in measure.options(cls,lv,s):
                    if only_option and o!=only_option:continue
                    ports=measure.make_portfolios(cls,lv,s,o,initial);sc=preparation(cls,lv,s,o)
                    keys=measure.lane_keys(ports,sc)
                    pruned={l:([r for r in data if SPELL not in r.name] if l in RANGED else data) for l,data in ports.items()}
                    oldkeys=measure.lane_keys(pruned,sc)
                    for lane in RANGED:
                        k=repr(keys[lane]);old=repr(oldkeys[lane])
                        if k in visited or k==old:continue
                        visited.add(k)
                        have=db.execute("SELECT value FROM result WHERE key=?",(k,)).fetchone()
                        if have and not check:continue
                        if db.execute("SELECT 1 FROM orb_screens WHERE k=?",(k,)).fetchone() and not check:continue
                        prior=db.execute("SELECT value FROM result WHERE key=?",(old,)).fetchone()
                        if not prior:continue
                        tried+=1
                        updated_final=None
                        try:
                            if paired:
                                old_sig,old_count,old_final=decision(old,lane,pruned,sc)
                                sig,new_count,new_final=decision(k,lane,ports,sc)
                                original=json.loads(prior[0])
                                if original["routes"]!=old_count or original["finalists"]!=old_final:
                                    raise ValueError((cls,lv,o,lane,"已发布的原菜单初筛数不合"))
                                count=new_count-old_count if sig==old_sig else None
                                updated_final=new_final
                            else:count=excluded_count(cls,lv,lane,pruned[lane],ports[lane],samples)
                        except Missing:count=None
                        if count is not None:
                            out=json.loads(prior[0]);out["routes"]+=count
                            if updated_final is not None:out["finalists"]=updated_final
                            if check or witnessed==0 and db.execute("SELECT 1 FROM orb_screens WHERE checked=1").fetchone() is None:
                                if have:real=json.loads(have[0])
                                else:
                                    _,_,full=engine.solve_class_level(cls,lv,256,8192,engine.SEED,portfolios=ports,
                                        simulation=samples,lanes=[lane],party=True,deployments=sc)
                                    real=full[lane]
                                if real!=out:
                                    raise ValueError((cls,lv,o,lane,"未通过完整投影",
                                        [(z,str(real.get(z))[:65],str(out.get(z))[:65]) for z in real if real.get(z)!=out.get(z)][:8]))
                                witnessed+=1
                                tested=True
                            else:tested=False
                            with db:
                                db.execute("INSERT OR IGNORE INTO result VALUES (?,?)",(k,json.dumps(out,ensure_ascii=False,separators=(",",":"))))
                                db.execute("INSERT OR REPLACE INTO orb_screens VALUES (?,?,?,?)",(k,old,count,int(tested)))
                            signed+=1
                        else:declined+=1
                        if limit and tried>=limit:break
                    if limit and tried>=limit:break
                if limit and tried>=limit:break
        finally:samples.close();db.close()
        print("施法路线逐组初筛",lv,tried,signed,witnessed,declined,round(time.process_time()-start,2),flush=True)

if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--levels",type=int,nargs="+",default=[20]);a.add_argument("--limit",type=int)
    a.add_argument("--check",action="store_true");a.add_argument("--spec");a.add_argument("--option")
    a.add_argument("--read-only-dice",action="store_true",help="Decline whenever a physical outcome is absent from the archives.")
    a.add_argument("--paired",action="store_true",help="Compare observed regular choices and all partner inputs after both full screens.")
    v=a.parse_args();run(v.levels,v.limit,v.check,v.spec,v.option,v.paired,v.read_only_dice)
