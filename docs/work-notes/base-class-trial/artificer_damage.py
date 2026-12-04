"""用已发布近距爆发靶子直接检验宝石身体。当轮只记部署，不和旧加权表作加法。"""
import argparse
from functools import lru_cache
from mechanics import *
from dpr.resource_matrix.model import targets

FORMS={"气":("Air Elemental","thunder",8,2,8,5),"水":("Water Elemental","bludgeoning",7,2,8,4),
       "火":("Fire Elemental","fire",6,2,6,3),"土":("Earth Elemental","bludgeoning",8,2,8,5)}


@lru_cache(None)
def roll(form,ac,resist,immune):
    name,kind,bonus,n,face,flat=FORMS[form]
    if kind in immune:return ((0,ONE),)
    h=attack_chance(ac,bonus);k=F(1,20)
    def adjust(x):return x//2 if kind in resist else x
    return compress([(0,1-h)]+[(adjust(x),p*(h-k)) for x,p in dice(n,face,flat)]+[(adjust(x),p*k) for x,p in dice(2*n,face,flat)])


def cases():
    out=[]
    mm=js("bestiary/bestiary-xmm.json")["monster"];boss=next(x for x in mm if x["name"]=="Tarrasque")
    for lv in range(10,21):
        ref=targets()[lv,"close_burst"]
        exams=[("已发布近距爆发靶，按中位AC与HP",ref["ac"],ref["hp"],(),())]
        if lv==20:exams.append(("XMM 泰拉斯奎，具名抗性",boss["ac"][0],boss["hp"]["average"],tuple(boss["resist"]),tuple(boss["immune"])))
        direct=list("气水火土"[:min(4,lv-8)])+(["火"] if lv>=14 else [])+(["气"] if lv>=18 else [])
        extra=lv in (10,11) or lv>=14
        for label,ac,hp,res,imm in exams:
            for policy,team,act in (("冷启动打一颗",["气"],1),("一次预警直接造物",direct,len(direct)),("预警且用转变",direct+(["气"] if extra else []),len(direct)+2*extra)):
                state={0:1.0}
                for form in team:
                    for _ in range(2):
                        nxt={}
                        for dealt,share in state.items():
                            for points,p in roll(form,ac,res,imm):
                                key=min(hp,dealt+points);nxt[key]=nxt.get(key,0.0)+share*float(p)
                        state=nxt
                assert abs(sum(state.values())-1)<1e-10
                effective=sum(k*p for k,p in state.items())
                out.append([lv,label,ac,hp,policy,"".join(team),act,len(team)*2,f"{effective:.10f}",f"{100*effective/hp:.10f}",f"{state.get(hp,0):.12g}"])
    return out


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--check",action="store_true")
    publish("artificer-elemental-damage.csv","等级 靶子 AC HP 场景 部署 本人总启动动作 本轮部署攻击数 部署实际削血HP 本轮削血% 一轮击倒概率".split(),cases(),p.parse_args().check)
