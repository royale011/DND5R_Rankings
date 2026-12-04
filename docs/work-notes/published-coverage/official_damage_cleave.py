"""Geometry and damage witnesses for every printed native Cleave career."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from dpr.cleave import geometry,official_routes,weapon_shares
from dpr.resource_matrix.engine import node,route_job,SEED
from dpr.resource_matrix.model import targets,CN
from dpr.resource_matrix.subclasses.catalog import catalog
from official_damage_export import save
def main():
    spec={s.name:s for s in catalog()}
    owners=[(c,None) for c in ("Barbarian","Fighter","Paladin","Ranger","Warlock")]
    owners += [(spec[n].cls,spec[n]) for n in ("Sorrow Knight","Battle Master","Hunter","Fey Wanderer",
        "Path of the Giant","Path of the World Tree","Echo Knight","Battle Smith","College of Valor")]
    queries=[];ids=[]
    for lv in range(1,21):
        for cls,s in owners:
            for lane in ("close_aoe","ranged_aoe"):
                t=targets()[lv,lane];a,b=weapon_shares(cls,lv,s,"ordinary")
                for r in official_routes(cls,lv,lane,s):
                    j=route_job(cls,lv,lane,r,t)
                    # The bounds differ only over whether a triggered Cleave
                    # belongs to the triggering Attack action for GWM's PB.
                    alt={**j,"turns":[[dict(e,flat=e["flat"]-e.get("gwmBonus",0)) if e.get("cleaveSecond") else e for e in tr] for tr in j["turns"]]}
                    queries.extend([j,{**j,"countWeapons":True},alt])
                    flags=set(r.conditions.split("+"));weapon="Halberd" if "cleave_pole" in flags else "Greataxe"
                    g=geometry();shape=(g[2]*.70 if "cleave_pair20far" in flags else g[0] if "cleave_pair5" in flags else g[1] if "cleave_pair10" in flags else g[2])
                    ids.append((s.key if s else cls,lv,CN[lane],r.name,weapon,b if weapon=="Halberd" else a,shape,1 if lane.startswith("close") else .65,t["hp"],t["count"]))
    answer=[]
    for i in range(0,len(queries),1000):answer+=node(queries[i:i+1000],8192,SEED^142173)
    rows=[]
    for i,k in enumerate(ids):
        net,group,without=answer[3*i:3*i+3];den=k[-2]*k[-1]
        rows.append((*k,group[0],group[1],net[0],net[1],100*net[1]/den,without[1],net[1]-without[1]))
    save("dpr-cleave-witness.csv",("身份","等级","分项","路线","武器","中央训练武器份额","该阵形中央兑现率","距离可达份额",
         "单目标HP","目标数","触发武器及额外效果原始HP","含触发击实际削血HP","可归因原始HP","可归因有效HP","条件净削血%",
         "次击不含GWM的对照HP","GWM次击差HP"),rows)
    print("横扫具名情景",len(rows))
if __name__=="__main__":main()

