"""Compare the reduced personal coarse pools with the actual original sampler and outcomes."""
import json
import time
from official_damage import CACHE,OPTIONAL_RULES_DICE,bounded_dice
from official_damage_export import save
from official_damage_personal import evaluate
from official_damage_personal_check import TESTS
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import LANES
from dpr.resource_matrix.subclasses import measure
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.deployment import preparation


def run():
    meta=json.loads((CACHE/"active-run.json").read_text("utf8"));rows=[]
    extra=(("Paladin",19,None,"evocation@early_dual"),("Paladin",20,None,"evocation@early_dual"),
           ("Paladin",20,"Oath of Vengeance","ordinary+simulacrum"),
           ("Paladin",17,"Oath of the Noble Genies","ordinary@early_dual"),
           ("Bard",13,None,"evocation"),("Artificer",18,None,"ordinary@elements"))
    for cls,lv,name,opt in [*TESTS,*extra]:
        bounded_dice(cls)
        spec=next((s for s in catalog() if s.cls==cls and s.name==name),None)
        start={l:engine.native(cls,lv,l) for l in LANES}
        ports=measure.make_portfolios(cls,lv,spec,opt,start);sc=preparation(cls,lv,spec,opt)
        dice=measure.JobCache(CACHE/("dice-"+meta["dice"])/f"{cls}-{lv}.sqlite3",
              [CACHE/("dice-"+v)/f"{cls}-{lv}.sqlite3" for v in OPTIONAL_RULES_DICE if v!=meta["dice"]])
        real=CACHE/meta["folders"][cls]/f"{cls}-{lv}-all.json";who=spec.key if spec else cls
        reference=json.loads(real.read_text("utf8")).get(who,{}).get(opt) if real.exists() else None
        try:
            for lane in ("close_sustained","close_burst","ranged_sustained","ranged_burst"):
                result=[]
                for reduced in (False,True):
                    counts=[];begin=time.process_time()
                    def sample(jobs,n,seed):
                        if n==256:counts.append(len(jobs))
                        return dice(jobs,n,seed)
                    value=evaluate(cls,lv,lane,ports,sc,sample,reduced=reduced)
                    result.append((sum(counts),time.process_time()-begin,value))
                if result[0][2]!=result[1][2]:raise ValueError((who,lv,opt,lane,result))
                if reference:
                    expected=[reference[lane][n][f] for f in ("attributed","pct") for n in ("N","own")]
                    if expected!=result[1][2]:raise ValueError((who,lv,opt,lane,expected,result))
                rows.append((who,lv,opt,lane,*result[0][:2],*result[1][:2],*result[1][2],bool(reference)))
        finally:dice.close()
        print("同场个人选择与四列百分比相同",who,lv,opt,flush=True)
    save("dpr-personal-group-validation.csv",("身份","等级","固定配置","lane","原初筛骰式","原Python秒","保留初筛骰式",
         "保留Python秒","N可归因%","own可归因%","N有效%","own有效%","已经另核整级原表"),rows)

if __name__=="__main__":run()
