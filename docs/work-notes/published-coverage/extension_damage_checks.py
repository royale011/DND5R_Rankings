"""Independent controls for the shared solver, printed resources and the expansion-only dice states."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from extension_damage_sources import ROOT,HERE,cohort,subjects
from extension_damage_kernel import program,Stream,Cache,WORK,MATRIX
from extension_damage_engine import character_context,portfolios,scopes
from official_damage_export import save
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import Access,LANES,Route,attack,auto,dice,save as saved,targets
from dpr.resource_matrix.subclasses import measure
from dpr.resource_matrix.subclasses.deployment import preparation


def controls():
    path,sha=program();live=Stream(path);reference=Stream(MATRIX/"simulate.mjs");out=[]
    try:
        for lv,lane in ((1,"close_burst"),(5,"ranged_aoe"),(11,"ranged_sustained"),(20,"close_burst")):
            t=targets()[lv,lane];n=3 if lane.endswith("sustained") else 1
            variants=[attack(dice(2,6),5,9,count=2),saved(dice(6,6),17,"dex",targets=t["count"]),
                      attack(dice(1,8),3,8,first=dice(3,6),edge=True),auto(dice(3,6),targets=t["count"])]
            jobs=[dict(target=t,turns=[[q] for _ in range(n)],salt=lv*23+LANES.index(lane),boon=lv>=19) for q in variants]
            jobs.append(dict(target=t,turns=[[variants[0],dict(variants[0],pet=True,deployedActor=True)] for _ in range(n)],salt=lv*23,actorReport=True))
            for size,seed in ((256,engine.SEED),(8192,engine.SEED^142173),(8192,394221)):
                expected=reference(jobs,size,seed);actual=live(jobs,size,seed)
                if expected!=actual:raise ValueError(("官方与扩展事件核不等",lv,lane,size))
                out.append(("官方事件核逐项相等",lv,lane,size,seed,len(jobs),hashlib.sha256(json.dumps(actual).encode()).hexdigest()))
        t=dict(targets()[20,"close_burst"],hp=1000,ac=20)
        hit=attack(dice(1,8),0,8,rollFloor=20,extHay=True,extMoxie=1)
        missed=attack(dice(1,8),0,-100,crit=21,extHay=True,extMoxie=1)
        cases=[[[hit,hit,hit]],[[missed,hit]],[[dict(hit,rollFloor=19,bonus=100,extTripleCrit=True,extForceCrit=1)]],
               [[dict(hit,rollFloor=19,bonus=100,extForceCrit=1)]],
               [[auto([],30),auto([],10,extFeed=True)]],[[auto([],30),auto([],45,extFeed=True)]]]
        values=live([dict(target=t,turns=q,salt=31) for q in cases],32768,99117)
        raw=[v[0] for v in values]
        if raw[0]!=48 or not 8.6<raw[1]<9.4 or raw[2:4]!=[24,16] or raw[4:]!=[30,45]:raise ValueError(("真实资源边界",raw))
        out.append(("Haymaker退款/落空/三倍暴击/Feed上限",20,"近距",32768,99117,len(cases),json.dumps(raw)))
        hunger=dict(stock=0,cost=1,control=0,dc=15,eligible=0.,near=False,pool=dice(1,6),flat=3)
        flat_hit=attack([],10,100,rollFloor=19,crit=21)
        miss=attack([],10,-100,crit=21)
        picked=attack(dice(1,6)+dice(1,8),0,100,rollFloor=19,crit=21,count=2,extBeastChoice=2)
        hunger_jobs=[[[dict(miss,extHunger={**hunger,"stock":v})],[dict(flat_hit,extHunger=hunger)],[dict(flat_hit,extHunger=hunger)]] for v in (0,1)]
        seq=[[[picked]],*hunger_jobs,[[dict(flat_hit,damageMultiplier=2,extSeparatePoison=4)]],
             [[saved(dice(2,4),50,"dex",targets=3,half=False,extPoisonWeb=True)],
              [auto(dice(2,4),targets=3,dc=50,stat="str",extPoisonTick=True)]]]
        values=live([dict(target=dict(t,count=3),turns=q,salt=1009) for q in seq],32768,99117)
        hp=[v[0] for v in values]
        if abs(hp[0]-(3.5+4.5+4.4722222222+4.5))>.14 or hp[1]!=0 or hp[2]!=20/3 or hp[3]!=24 or abs(hp[4]-15)>.13:
            raise ValueError(("武器本骰、饥渴、物理易伤及毒网",hp))
        out.append(("血族本骰择高/饥渴付款/物理与毒分离/毒网",20,"直接规则",32768,99117,len(seq),json.dumps(hp)))
        worm=dict(flat_hit,extBloodWorm=5,extWormDC=-20,extDystrophy=True)
        alternates=[[[auto([],20,extFormulaFight=1),auto([],100,extFormulaFight=2)]],
                    [[worm,worm,dict(worm,extWormBorrowed=True)]],
                    [[saved(dice(3,6),50,"con",half=False,targets=2,extPestilence=True)]]]
        hp=[v[0] for v in live([dict(target=dict(t,count=2),turns=q,salt=8831) for q in alternates],32768,61103)]
        if abs(hp[0]-60)>.65 or abs(hp[1]-47.5)>.15 or abs(hp[2]-21)>.15:raise ValueError(("两场配方或具名疾病",hp))
        out.append(("独立配方互斥两场/血虫一次即止/复数敌方豁免",20,"直接规则",32768,61103,len(alternates),json.dumps(hp)))
        helper=auto(dice(1,8),5,extHelpDelta=11,extHelpMod=5,extHelpDie=8)
        hp=[v[0] for v in live([dict(target=dict(t,ac=23),turns=[[e]],salt=9190) for e in (helper,dict(helper,edge=True))],32768,61103)]
        if abs(hp[0]-2.565)>.09 or hp[1]!=0:raise ValueError(("战术协助重复计算盟友攻击或已有优势",hp))
        out.append(("同级盟友援助净增/无法叠加优势",20,"10尺协助",32768,61103,2,json.dumps(hp)))
        graze=attack(dice(1,8),0,-100,crit=21,count=4,extGrazingBudget=1,extGrazingDie=8,extGrazingMod=5)
        cases=[[[graze]],[[graze],[graze],[graze]],[[dict(graze,extGrazingBudget=3)] for _ in range(3)]]
        hp=[v[0] for v in live([dict(target=t,turns=seq,salt=49) for seq in cases],32768,1935)]
        if max(abs(x-y) for x,y in zip(hp,(9.5,9.5/3,9.5)))>.08:raise ValueError(("枪手真失手、每回合一次与Risk总池",hp))
        out.append(("枪手失手附伤／回合及骰池上限",20,"四击与三回合",32768,1935,3,json.dumps(hp)))
        for cls,level in (("Blood Hunter",5),("Illrigger",20),("Pugilist",20),("Psion",20)):
            key=next(k for k,s in subjects().items() if s.base and s.cls==cls)
            standard=[(w,s) for w,s in cohort(key,level) if s.career=="ordinary"]
            if cls=="Blood Hunter":
                for _,s in standard:
                    w=s.printed_weapons[False]
                    if s.person.mode.endswith("弓"):assert w["name"]=="Longbow" and w["hit"]==s.pb+s.stat("dex")+2
                    else:assert w["name"]=="Dagger" and w["range"]==20
            elif cls=="Illrigger":
                for _,s in standard:
                    fixed=portfolios(s)["ranged_aoe"];storms=[r for r in fixed if "Master of Hell" in r.name]
                    assert len(storms)==3 and all(r.reach==150 and r.access.spend and r.turns[0][0]["targets"]==3 for r in storms)
            elif cls=="Pugilist":
                for _,s in standard:
                    fixed=portfolios(s)["close_burst"];assert s.data["fists"]==[2,6]
                    assert any("Haymaker" in r.name for r in fixed)
                    assert all(r.access.gear for r in fixed if "Yggdrasil" in r.name or "Mage Mashers" in r.name)
            else:
                picks=[(s.person.mode,[n for n in ("Foresight","Power Word Heal","Psychic Scream","Shapechange","Power Word Kill") if n in s.known]) for _,s in standard]
                assert len(picks)==5 and all(len(n)==1 for _,n in picks)
            out.append(("出版取得与限制",level,cls,0,0,len(standard),"符合独立源文断言"))
    finally:reference.close();live.close()
    save("extension-damage-kernel-controls.csv",("对照","等级","场合","样本","种子","状态数","结果或原始数值SHA256"),out)
    print("通过",len(out),flush=True)

if __name__=="__main__":controls()
