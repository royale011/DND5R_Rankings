"""Verify ordinary/specialist and SCC-paid/unpaid order independence against the full and personal solvers."""
from contextlib import nullcontext
from pathlib import Path
import json
import math
from official_damage_barbs_inputs import OUT,save,key_digest
from official_damage_barbs_actions import patched
from official_damage_barbs_kernel import program,Stream
from official_damage_barbs_run import Store,archived,stamp
from official_damage_barbs_full import funded_scopes,revision
from official_damage_personal import evaluate
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import LANES
from dpr.resource_matrix.subclasses.adoption import probabilities
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.deployment import preparation
from dpr.resource_matrix.subclasses.measure import make_portfolios

def check():
    cls="Bard";lv=5;key="Bard/College of Eloquence/TCE";lane="ranged_sustained"
    spec=next(s for s in catalog() if s.key==key);base=archived(cls,lv)[key]
    path,physics=program();stream=Stream(path);store=Store(cls,lv,stream,physics);init={l:engine.native(cls,lv,l) for l in LANES}
    from official_damage_barbs_inputs import SCRATCH
    from official_damage_barbs_publish import load
    before="bafe201038edc02119792d68561afd28d1857d1ddf307959a3d3b98c1d8506c3"
    old_file=SCRATCH/("full-"+before[:16])/(key_digest(key)[:18]+f"-{lv}.json.gz")
    previous=load(old_file);prior={(o,on):previous["values"][h] for o,on,w,j,l,h in previous["records"] if l==lane}
    results={};rows=[]
    try:
        for order,plans in (("正",(("ordinary",False),("ordinary",True),("evocation",False),("evocation",True))),
                            ("反",(("evocation",True),("evocation",False),("ordinary",True),("ordinary",False)))):
            for option,own in plans:
                ports=make_portfolios(cls,lv,spec,option,init);scope=preparation(cls,lv,spec,option)
                if not own:
                    normal=engine.solve_class_level(cls,lv,256,8192,engine.SEED,portfolios=ports,lanes=[lane],
                              party=True,simulation=store,deployments=scope)[2][lane]
                    for v in ("N","own"):
                        assert normal[v]["attributed"]==base[option][lane][v]["attributed"]
                    h=key_digest(normal)
                    if ("original",option) in results:assert results["original",option]==h
                    results["original",option]=h
                    rows.append((order,"原求解器",option,False,normal["N"]["attributed"],normal["own"]["attributed"],
                                 normal["own"]["route"],h,"原发布逐卡值逐位相同"))
                with patched(cls,lv,own,"Dissonant Whispers" if own else "",True):
                    assert engine.solve_class_level.__globals__["extend"] is engine.extend
                    assert engine.solve_class_level.__globals__["alternatives"] is engine.alternatives
                    m=engine.solve_class_level(cls,lv,256,8192,engine.SEED,portfolios=ports,lanes=[lane],
                            party=True,simulation=store,deployments=funded_scopes(scope,cls,lv,spec,option))[2][lane]
                with patched(cls,lv,own,"Dissonant Whispers" if own else ""):
                    pv=evaluate(cls,lv,lane,ports,scope,store,reduced=False)
                for i,v in enumerate(("N","own")):
                    if not math.isclose(pv[i],m[v]["attributed"],rel_tol=0,abs_tol=2.e-10):
                        raise ValueError((order,option,own,v,pv,m[v]))
                if own and "Dissonant Whispers" in m["own"]["route"]:raise ValueError("沿用已付出的准备法术")
                if not own and m!=prior[option,False]:raise ValueError(("未备旧完整分支与活动入口不同",option))
                h=key_digest(m)
                if (option,own) in results and results[option,own]!=h:raise ValueError(("顺序污染",option,own))
                results[option,own]=h
                rows.append((order,"银光全资源",option,own,pv[0],pv[1],m["own"]["route"],h,"完整个人候选、全资源一致，实用当前全局入口"))
    finally:store.close();stream.close()
    save(OUT/"official-barbs-dpr-order-controls.csv",("次序","求解器","固定卡","已准备并付款","N可归因%","own可归因%","own实选路线","全部投影SHA256","复核"),rows)
    (OUT/"official-barbs-dpr-order-proof.json").write_text(json.dumps({"paidOnlyBug":True,"oldFull":before,"dice":physics,
        "personal":stamp(),"unpaidCommonForBothTestedCards":True,"source":"Only portfolios compiled with copied globals could hold the first extend closure. Each official queue worker handles exactly one class and level."},indent=2)+"\n","utf8")
    print("原与新、反序与正序以及独立个人入口",len(rows),stamp(),revision(),physics,flush=True)
if __name__=="__main__":check()
