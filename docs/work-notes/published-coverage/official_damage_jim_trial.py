"""Test Jim and Scorching Ray with the same paid slots, preparation and actual party distributions."""
import argparse,csv,json
from official_damage import CACHE,HERE,bounded_dice,OPTIONAL_RULES_DICE
from official_damage_export import save
from official_damage_jim import cast
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import Access,Route,LANES
from dpr.resource_matrix.model import targets
from dpr.resource_matrix.subclasses import measure
from dpr.resource_matrix.subclasses.deployment import preparation

def candidates(cls,lv,lane):
    target="近距持续" if lane.endswith("sustained") else "近距爆发／已预启"
    out={}
    with (HERE/"dpr-jim-cme.csv").open(encoding="utf-8-sig",newline="") as fp:
        for r in csv.DictReader(fp):
            if (r["身份"],int(r["等级"]),r["分项"])!=(cls,lv,target):continue
            c=int(r["CME环级"]);a=int(r["下一枚位"]);names=r["施法序列"].split("/")
            # The conditional study supplies the itinerary. The new route gets
            # no free advantage when it enters the weighted opportunity lattice.
            first=cast(names[0],a,c,lv,False)
            if len(names)==2:
                b=int(r["第三枚位"]);second=cast(names[1],b,c,lv,False)
                turns=[[],[first],[second]];access=Access(spend=1);label=f"{c}/{a}/{b}"
            else:
                turns=[[first]];access=Access(spend=1,special=1);label=f"{c}/{a}"
            tag="CME实际支出／"+label+"／"+r["施法序列"]
            out[tag]=Route(tag,turns,access,15,"本人动作启动并专注；真实法术位，一回合一个带位法术，吉姆每环1GP。预启仅在有真实一轮预警时。","施法",conc=True)
    return out

def run(cls,lv):
    bounded_dice();m=json.loads((CACHE/"active-run.json").read_text("utf8"));scope=preparation(cls,lv,None,"ordinary")
    initial={l:engine.native(cls,lv,l) for l in LANES};base=measure.make_portfolios(cls,lv,None,"ordinary",initial)
    cache=measure.JobCache(CACHE/("dice-"+m["dice"])/f"{cls}-{lv}.sqlite3",[CACHE/("dice-"+v)/f"{cls}-{lv}.sqlite3" for v in OPTIONAL_RULES_DICE if v!=m["dice"]])
    rows=[]
    try:
        for l in ("close_sustained","close_burst"):
            added=candidates(cls,lv,l)
            if not added:continue
            normal_extend=engine.extend
            prior=normal_extend(cls,lv,l,base[l],targets()[lv,l])
            for stage in ("旧已测菜单","补严格匹配成本的灼热射线","同卡加入吉姆"):
                extra=[] if stage=="旧已测菜单" else [r for n,r in added.items() if stage=="同卡加入吉姆" or "Jim" not in n]
                ps={**base,l:[*base[l],*extra]}
                current=normal_extend(cls,lv,l,ps[l],targets()[lv,l])
                # The same spell/item/buff schedules remain legal after learning
                # another spell. Keep them even if two approximate seed slots
                # in a family have now been occupied by the new contender.
                all_routes={};key=lambda r:(repr(r),r.deploy,r.conditions,r.unit_opportunity)
                for r in [*prior,*current]:all_routes.setdefault(key(r),r)
                engine.extend=lambda c,v,ln,b,t:list(all_routes.values())
                try:_,_,table=engine.solve_class_level(cls,lv,256,8192,engine.SEED,portfolios=ps,lanes=[l],party=True,simulation=cache,deployments=scope)
                finally:engine.extend=normal_extend
                prior=list(all_routes.values())
                v=table[l]
                rows.append((cls,lv,l,stage,v["base"],v["N"]["attributed"],v["own"]["attributed"],v["A"]["attributed"],v["Xt"]["attributed"],v["N"]["route"],v["own"]["route"],v["A"]["route"],v["Xt"]["route"]))
    finally:cache.close()
    return rows
if __name__=="__main__":
    cli=argparse.ArgumentParser();cli.add_argument("--classes",nargs="+",default=["Wizard","Bard"]);cli.add_argument("--levels",type=int,nargs="+",default=[12])
    args=cli.parse_args();allrows=[]
    for c in args.classes:
        for lv in args.levels:
            allrows+=run(c,lv);print(c,lv,flush=True)
            save("dpr-jim-actual-choices.csv",("身份","等级","分项","对照","加权%","N可归因%","own可归因%","A可归因%","Xt可归因%","N路线","own路线","A路线","Xt路线"),allrows)

