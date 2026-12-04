"""A rare attunement trade on a real Cleric guard card, with exact dice."""
from collections import Counter
from fractions import Fraction as F
from functools import cache
import json
from official_func_controls import HERE,ROOT,source,export
from official_func_nova import dist
from cards import Card
from actor import Subject
from gear import PRIMARY,legal

@cache
def roll(n,s):
    p=Counter({0:F(1)})
    for _ in range(n):
        out=Counter()
        for k,v in p.items():
            for j in range(1,s+1):out[k+j]+=v/s
        p=out
    return p
def packet(q,ac,save,save_case):
    chance=Counter()
    if save_case and q["saveDice"][0]:
        n,f=q["saveDice"][:2]
        for r in range(1,21):
            for damage,p in roll(n,f).items():chance[damage//2 if r+save>=q["dc"] else damage]+=p/20
    else:
        n,f,flat=q["roll"]
        for r in range(1,21):
            if r==1 or r!=20 and r+q["hit"]<ac:chance[0]+=F(1,20);continue
            for d,p in roll(n*(1+(r==20)),f).items():chance[d+flat]+=p/20
    two=Counter()
    for a,p in chance.items():
        for b,w in chance.items():two[a+b]+=p*w
    return two
def run():
    from dpr.published_sources import drops
    item=next(x for x in drops()["item"] if x["name"]=="Amulet of Retributive Healing")
    assert item["charges"]==3 and item["recharge"]=="dawn" and item["reqAttune"] and item["rarity"]=="rare"
    settings=json.loads((HERE.parent/"tier-adventure-days/field-trial/field-settings.json").read_text())
    result=[]
    for lv in (11,17,20):
        for who,short in (("Cleric",""),("Cleric/Discipline Domain/WoW","Discipline"),("Cleric/Life Domain/XPHB","Life")):
            c=Card("Cleric",lv,stock=PRIMARY[1]) if not short else Subject("Cleric",lv,stock=PRIMARY[1],key=who,mode="常规")
            assert "ring" in c.gear and legal(c.cls,lv,c.gear)
            for s,q in enumerate(settings["threats"][c.t-1]):
                start=(c.hp*(38 if s else 55)+99)//100;save=c.save_mod(q["attr"])
                for n in (1,4,12):
                    for how in ("防护戒指","护符只认单个其他受疗者","护符逐人触发"):
                        ring=how=="防护戒指"
                        incoming=packet(q,c.ac-int(not ring),save-int(not ring),bool(s))
                        healed=extra=spend=alive=F(0)
                        for rolled,p in dist(3):
                            v=(18 if short=="Life" and lv>=17 else rolled)+(6 if short=="Life" else 0)
                            own=min(c.hp-start,v+(6 if short=="Life" else 0))
                            depleted=0;add=0
                            charges=(min(n,3) if how=="护符逐人触发" else 1 if n==1 and not ring else 0)
                            for _ in range(charges):
                                if start+own+add>=c.hp:break
                                add+=min(v,c.hp-start-own-add);depleted+=1
                            healed+=p*own;extra+=p*add;spend+=p*depleted
                            alive+=p*sum(x for d,x in incoming.items() if d<start+own+add)
                        threat=q["reason"]+"（"+q["saveSite"]+"）" if s and q["saveDice"][0] else q["name"]
                        result.append([who,lv,threat,s,n,how,c.hp,start,c.ac-int(not ring),save-int(not ring),
                                       float(healed),float(extra),float(spend),float(100*alive)])
    export("nova-amulet.csv","身份 等级 威胁 岗位现场 圈内其他伤员数 同调选择 满生命 起始生命 AC 对应豁免 本人原治疗HP 护符追加实疗HP 消耗充能 两次真实危险后存活百分比".split(),result)
if __name__=="__main__":run()
