"""Require bit-identical N and own against already finished, unabridged full jobs."""
import json
from pathlib import Path
from official_damage import ROOT,CACHE,bounded_dice,OPTIONAL_RULES_DICE
from official_damage_personal import evaluate
from official_damage_export import save
from dpr.resource_matrix.engine import native
from dpr.resource_matrix.model import LANES
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.deployment import preparation
from dpr.resource_matrix.subclasses import measure
TESTS=(("Fighter",1,None,"ordinary"),("Fighter",4,"Battle Master","ordinary"),("Fighter",4,None,"shadow_pact"),
       ("Ranger",4,"Hunter","ordinary"),("Paladin",4,None,"ordinary"),("Paladin",4,None,"fey_pact"),
       ("Druid",17,None,"ordinary"),("Monk",20,"Warrior of the Mystic Arts","ordinary"),
       ("EldritchKnight",19,None,"ordinary"),("Rogue",17,"Arcane Trickster","ordinary"),
       ("ValorTurret",20,None,"ordinary"))
def main():
    m=json.loads((CACHE/"active-run.json").read_text("utf8"));bounded_dice();rows=[]
    for cls,lv,name,opt in TESTS:
        file=CACHE/m["folders"][cls]/f"{cls}-{lv}-all.json"
        if not file.exists():continue
        sp=next((s for s in catalog() if s.cls==cls and s.name==name),None)
        key=sp.key if sp else cls;raw=json.loads(file.read_text("utf8"))[key][opt]
        initial={l:native(cls,lv,l) for l in LANES};ports=measure.make_portfolios(cls,lv,sp,opt,initial);s=preparation(cls,lv,sp,opt)
        dice=measure.JobCache(CACHE/("dice-"+m["dice"])/f"{cls}-{lv}.sqlite3",
            [CACHE/("dice-"+v)/f"{cls}-{lv}.sqlite3" for v in OPTIONAL_RULES_DICE if v!=m["dice"]])
        try:
            for l in LANES:
                actual=evaluate(cls,lv,l,ports,s,dice)
                expected=[raw[l][n][f] for f in ("attributed","pct") for n in ("N","own")]
                if actual!=expected:raise ValueError((key,lv,l,opt,actual,expected))
                rows.append((key,lv,l,opt,*actual))
        finally:dice.close()
        print("四列逐位相同",key,lv,opt,len(rows),flush=True)
    save("dpr-personal-validation.csv",("身份","等级","分项","配置","N可归因%","own可归因%","N有效%","own有效%"),rows)
if __name__=="__main__":main()

