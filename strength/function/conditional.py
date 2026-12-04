"""Retain the measured complete replacement worlds behind Silvery Barbs, including all teammates."""
from __future__ import annotations
import sys
from collections import defaultdict
from .core import *
from .build import DAY_SQL,FIELD_SQL


def conditional(w):
    sys.path.insert(0,str(PUB))
    from barbs_results import absolute,study_plan
    studies=(("official-confirmation",0),("published-confirmation",1),("selective-confirmation",3))
    seen=set()
    for study,default in studies:
        for group,region,lv,n in study_plan(study)["jobs"]:
            cohort={"official":0,"final-production":1,"final-shelves":2,"final-selective":3}.get(group,default)
            if (cohort,region,lv) in seen:continue
            seen.add((cohort,region,lv))
            tag={0:"official",1:"published",2:"published",3:"selective"}[cohort]
            source=w.evidence(PUB/f"barbs-{tag}-run.json",name=f"complete-scc-world.{tag}")
            resolved=w.evidence(PUB/f"barbs-{'official' if not cohort else 'published'}-resolved-run.json")
            on,fields=absolute(group,region,lv,"on",public=True)
            off,other_fields=absolute(group,region,lv,"off",public=True)
            env=w.env(region);db=w.shards[tier(lv)]
            visited=set()
            for rep,(live,closed) in enumerate(zip(on,off,strict=True)):
                for key,di,sh in live:
                    co=live[key,di,sh];so=closed[key,di,sh];a=w.actor(key)
                    seed=(870251,1208749 if cohort==0 else 431887)[rep]
                    same=co["means"]==so["means"] and co["gain"]==so["gain"] and co["policy"]==so["policy"]
                    # For derived cohorts the resolved archive supplies the six
                    # task outcomes; separate CSV rows retain actual resource and SE details.
                    for mode,row in ((0,co),(1,so)):
                        if mode and same:continue
                        vals=list(row["means"][:6])
                        prior=db.execute("SELECT success,margin FROM day WHERE cohort=? AND actor=? AND lv=? AND env=? AND di=? AND team=? AND rep=? AND mode=0",
                            (cohort,a,lv,env,di,sh,rep)).fetchone() if cohort and mode==0 else None
                        if prior is not None:
                            if abs(prior[0]-vals[0])>1e-9 or abs(prior[1]-100*row["gain"])>1e-7:
                                raise ValueError(("two certified day sources disagree",group,key,lv,di,sh,rep,prior,vals[0],row["gain"]))
                            continue
                        db.execute(DAY_SQL,(cohort,a,lv,env,di,sh,rep,mode,row["policy"],seed,n,*vals,
                                           100*row["gain"],None,None,None,source))
                    visited.add((a,"day"))
            for ix,live in fields.items():
                key,job,branch,locked=ix;a=w.actor(key)
                offrow=other_fields[ix]
                old=db.execute("SELECT a,b,policy FROM field WHERE cohort=? AND actor=? AND lv=? AND env=? AND job=? AND branch=? AND locked=? AND mode=0",
                    (cohort,a,lv,env,job,branch,locked)).fetchone() if cohort else None
                if old and any(abs(i-j)>1e-9 for i,j in zip(old[:2],live)):
                    raise ValueError(("two certified field sources disagree",group,key,lv,job,branch,locked,old,live))
                if not old:db.execute(FIELD_SQL,(cohort,a,lv,env,job,branch,locked,0,None,*live,n,source))
                if live!=offrow:db.execute(FIELD_SQL,(cohort,a,lv,env,job,branch,locked,1,None,*offrow,n,source))
                visited.add((a,"field"))
            db.executemany("INSERT OR REPLACE INTO coverage VALUES (?,?,?,?,?,?,?)",
                           [(cohort,a,lv,env,1,kind,resolved) for a,kind in visited])
            if lv%4==0:w.flush()
