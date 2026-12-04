"""Queue all official SCC level cohorts; jointly bound high-tier work with the expanded classes."""
from concurrent.futures import ProcessPoolExecutor,as_completed
import argparse
import time
from official_damage_barbs_inputs import SCRATCH,entry,key_digest,original
from extension_damage_audit_queue import launch,physical_free
from dpr.resource_matrix.model import CLASSES

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=("full","personal","extension"));p.add_argument("--classes",nargs="+")
    p.add_argument("--ids",nargs="+")
    p.add_argument("--levels",type=int,nargs="+",default=list(range(1,21)));p.add_argument("--workers",type=int,default=1)
    v=p.parse_args();classes=v.classes or (["Bard","Sorcerer","Wizard"] if v.mode=="personal" else [*CLASSES,"EldritchKnight","ValorTurret"])
    from extension_damage_sources import subjects
    if v.mode=="extension" and not v.classes:classes=sorted({s.cls for s in subjects().values()})
    if v.mode=="personal":
        from official_damage_barbs_run import stamp
        folder=SCRATCH/("personal-"+stamp()[:16])
    elif v.mode=="extension":
        from official_damage_barbs_extension import revision as extension_revision
        folder=SCRATCH/("extension-full-"+extension_revision()[:16])
    else:
        from official_damage_barbs_full import revision
        folder=SCRATCH/("full-"+revision()[:16])
    signed={p.name for p in folder.glob("*.json.gz")}
    base={k for k,_,_ in original()}
    def ready(cls,lv):
        if v.mode=="extension":ids=[k for k,s in subjects().items() if s.cls==cls and s.limit>=lv]
        else:
            ids=[k for k in base if k.split("/")[0]==cls and not k.startswith("Fighter/Eldritch Knight/")]
            if v.mode=="personal":ids=[k for k in ids if entry(k,lv)[0]]
        if v.ids:ids=[k for k in ids if k in v.ids]
        for k in ids:
            fname=key_digest(k)[:18]+f"-{lv}.json.gz"
            if fname not in signed:return False
            if v.mode=="personal":
                from official_damage_barbs_reserved import applicable,receipt
                from official_damage_barbs_publish import load
                if applicable(k,lv) and load(folder/fname).get("sourceReaction")!=receipt():return False
        return True
    tasks=[("Official SCC "+v.mode+" - "+cls,lv,tuple(v.ids or ()),"") for lv in v.levels for cls in classes
           if not ready(cls,lv)]
    print("队列",v.mode,"待办职业等级",len(tasks),"实际工位",v.workers,flush=True)
    with ProcessPoolExecutor(v.workers,max_tasks_per_child=1) as pool:
        fs={pool.submit(launch,j):j for j in tasks};bad=[]
        for f in as_completed(fs):
            try:print("签收",f.result(),flush=True)
            except Exception as e:bad.append(fs[f][:2]);print("待修复",fs[f][:2],repr(e),flush=True)
    if bad:raise SystemExit(str(bad))
