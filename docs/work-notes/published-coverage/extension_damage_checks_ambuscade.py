"""One real turn, the whole opening initiative round and actual failed-precondition controls."""
from collections import defaultdict
import math
from extension_damage_sources import cohort,subjects
from extension_damage_kernel import program,Stream
from extension_damage_engine import portfolios
from extension_damage_weapons import ordinary_rows
from extension_damage_tactics import simple_arms
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import Access,auto,targets
from official_damage_export import save

HEADER=("身份","等级","距离","方案","固定卡份额","常规回合有效HP","受突袭失去特殊回合有效HP","先发攻击整轮有效HP",
        "85%开战机会整轮有效HP","先藏后正常回合有效HP","先发攻击整轮原始HP","此等级目标HP","抽样","随机种子")
def opening(pre,normal,odds):
    marker=auto([],0,triggerChance=odds,chanceFlag="sourceAmbuscade")
    useful=[dict(e,ifChanceFlag="sourceAmbuscade",offTurn=True) for e in pre if e.get("actionEconomy")!="bonus"]
    actual=list(normal)
    if actual:actual[0]=dict(actual[0],newOwnerTurn=True)
    return [[marker,*useful,*actual]]


def run():
    keys=[k for k,s in subjects().items() if s.cls=="Ranger (Ambuscade)"]
    assert len(keys)==4 and all(subjects()[k].limit==5 for k in keys)
    node=Stream(program()[0]);rows=[];cache={};seed=engine.SEED
    try:
        for lv in range(1,6):
            for key in keys:
                for lane in ("close_burst","ranged_burst"):
                    target=targets()[lv,lane];entries=[]
                    for w,s in cohort(key,lv):
                        signature=(lv,lane,s.person.mode,s.arm,s.career,tuple(sorted(s.features)))
                        if signature not in cache:
                            pack=portfolios(s)[lane]
                            ordinary=[r for r in pack if r.access==Access() and not r.deploy and not r.portable_area and
                                    not r.name.startswith("Ambuscade") and not any(e.get("pet") or e.get("offTurn") for tr in r.turns for e in tr)]
                            prior=simple_arms(ordinary_rows(s,lane))
                            if not ordinary or not prior:raise ValueError((key,lv,lane,"缺实际先行动作"))
                            pre=max(prior,key=lambda r:engine.rough(r,target)).turns[0]
                            normal=max(ordinary,key=lambda r:engine.rough(r,target)).turns[0]
                            hidden=[r for r in pack if r.name.startswith("Ambuscade先藏") and r.access==Access()]
                            hid=max(hidden,key=lambda r:engine.rough(r,target)).turns if hidden else [normal]
                            states=[[normal],opening(pre,normal,0.),opening(pre,normal,1.),opening(pre,normal,.85),hid]
                            jobs=[dict(target=target,turns=t,salt=lv*233+int(lane.startswith("close"))) for t in states]
                            answers=node(jobs,32768,seed);token=abs(answers[0][1]-answers[1][1])
                            # The p=0 marker consumes no random roll, and the
                            # regular turn resets its once-per-turn bonuses.
                            if token>1.e-9:raise ValueError(("受惊的基准回合变化",key,lv,lane,token))
                            if any(v[1]>target["hp"]+1.e-8 for v in answers):raise ValueError("满血上限")
                            cache[signature]=([v[1] for v in answers],answers[2][0])
                        hp,raw=cache[signature];entries.append((w,[*hp,raw]))
                        rows.append((key,lv,lane,s.label,w,*hp,raw,target["hp"],32768,seed))
                    sums=[math.fsum(w*v[i] for w,v in entries) for i in range(6)]
                    rows.append((key,lv,lane,"固定生涯加权",1.,*sums,target["hp"],32768,seed))
    finally:node.close()
    save("extension-damage-ambuscade-opening.csv",HEADER,rows)
    print("先发游侠固定卡及合计",len(rows),flush=True)
if __name__=="__main__":run()
