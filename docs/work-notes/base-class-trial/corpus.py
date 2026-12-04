"""分项主分导出。保留每道题、条件权重与未舍入分子分母，DPR 逐项继承。"""
import argparse
import gzip
import itertools
from collections import defaultdict
from fractions import Fraction as F
from common import *
from panels import AXES, Card, all_panels
from cards import validate, attributes
from gear import PRIMARY,weights
from dpr.resource_matrix.subclasses.adoption import weight as feat_share

HEAD=["职业","Tier","分项","单位","替补达成%","整卡达成%","绝对增益pp","实值","显示值","试读档","证据"]


def careers(cls,lv):
    if cls=="Barbarian" and lv>=3:return (("标准",F(7,8)),("图腾",F(1,8)))
    if cls in FULL:
        phases=(("标准",F(1,2)),("进阶干预就绪",F(1,10)),("干预冷却",F(2,5))) if cls=="Cleric" and lv==20 else (("标准",F(1)),)
        return tuple((label+suffix,p*q) for label,p in phases for suffix,q in (("",F(3,4)),("·侦察",F(1,4))))
    if cls=="Artificer" and lv>=6:
        return (("标准",F(1,2)),("充能工程",F(1,3)),("元素部署",F(1,6))) if lv>=10 else (("标准",F(2,3)),("充能工程",F(1,3)))
    return (("标准",F(1)),)


@lru_cache(None)
def variants(cls,lv):
    prev=F(0);feats=[]
    for gate in (4,8,12,16):
        if lv<gate:break
        cumulative=F(str(feat_share(cls,gate)))
        if cumulative>prev:feats.append(("·塑能"+str(gate),cumulative-prev))
        prev=cumulative
    return tuple((tag+suffix,share*p) for tag,share in careers(cls,lv) for suffix,p in [("",1-prev),*feats])


def raw_csv(name,header,rows,verify):
    buf=io.StringIO(newline="");wr=csv.writer(buf,lineterminator="\n");wr.writerow(header);wr.writerows(rows)
    content=buf.getvalue().encode("utf-8-sig");path=HERE/name
    if verify:
        with gzip.open(path,"rb") as f:
            if f.read()!=content:raise ValueError(name)
    else:
        with path.open("wb") as binfile:
            with gzip.GzipFile(fileobj=binfile,filename="",mtime=0,mode="wb",compresslevel=6) as gz:gz.write(content)
    return len(rows)


def main(verify):
    validate()
    src=read(DPR/"tiers.csv");dpr=read(DPR/"levels.csv")
    damage=[[r["职业"],r["等级"],r["Tier"],r["分项"],r["查档用未舍入%"],r["DPR评级"],r["条件EX见证"]] for r in dpr if r["范围"]=="底盘"]
    stages=[];allrows=[];sensitivity=[];loadouts=[];builds=[]
    for cls,cn in CLASSES.items():
        weighted=defaultdict(lambda:[F(0),F(0),F(0)])
        for lv in LEVELS:
            t=tier(lv);regular=Card(cls,lv)
            loadouts.append([cn,lv,t,"/".join(map(str,attributes(cls,lv))),regular.hp,regular.ac,regular.attacks,regular.speed,regular.dc,
                             " / ".join(regular.known)," / ".join(regular.stored() for _ in range(1) if regular.stored())])
            for w,mode in itertools.product(WINDOWS,PRIMARY):
                ref=all_panels(Card("Ref",lv,w,mode))
                for variant,share in variants(cls,lv):
                    c=Card(cls,lv,w,mode,variant=variant)
                    result=all_panels(c)
                    weight=share*weights(t)[PRIMARY.index(mode)]/4
                    for ax,b,u in zip(AXES,ref,result):
                        bp=[r.p for r in b];up=[r.p for r in u]
                        if any(not 0<=x<=1 for x in (*bp,*up)):raise ValueError((cls,lv,w,mode,ax,bp,up))
                        bmean=sum(x*y for x,y in zip(WEIGHTS,bp));umean=sum(x*y for x,y in zip(WEIGHTS,up))
                        for label,wt in (("中心",weight),("装备："+mode,share/4),("准备："+w,share*weights(t)[PRIMARY.index(mode)])):
                            cell=weighted[t,ax,label];cell[0]+=bmean*wt;cell[1]+=umean*wt;cell[2]+=wt
                        cell=weighted[t,ax,"路线："+variant];cell[0]+=bmean*weight;cell[1]+=umean*weight;cell[2]+=weight
                        allrows.append([cn,lv,t,w,mode,variant,weight,ax,*bp,*up,*[r.why for r in u]])
        for t in range(1,5):
            for r in src:
                if (r["身份"],r["范围"],r["Tier"])==(cls,"底盘",str(t)):
                    v=r["查档用未舍入%"];stages.append([cn,t,r["分项"],"有效削血%","","","",v,f"{float(v):.2f}",r["DPR评级"],r["条件EX见证"]])
            for ax in AXES:
                for (stage,key,label),(b,u,n) in weighted.items():
                    if stage==t and key==ax and label.startswith("路线："):
                        score=100*(u-b)/(100*n-b) if 100*n!=b else ""
                        builds.append([cn,t,ax,label[3:],n/(TIER_LEVELS[t-1][1]-TIER_LEVELS[t-1][0]+1),b/n,u/n,score])
                for label in ("中心",*("装备："+m for m in PRIMARY),*("准备："+w for w in WINDOWS)):
                    b,u,n=weighted[t,ax,label]
                    b/=n;u/=n;g=100*(u-b)/(100-b) if b!=100 else None
                    if g is None:
                        sensitivity.append([cn,t,ax,label,b,u,u-b,"","对照已满"])
                        if label=="中心":raise ValueError((cn,t,ax,"整个分母已满"))
                        continue
                    grade=band(g) if g else "本组零增量"
                    sensitivity.append([cn,t,ax,label,b,u,u-b,g,grade])
                    if label=="中心":stages.append([cn,t,ax,"缺口补足分",b,u,u-b,g,f"{float(g):.2f}",grade,""])
    assert len(stages)==884 and len(damage)==1560 and len(set(tuple(r[:3]) for r in stages))==884
    publish("base-scores.csv",HEAD,stages,verify)
    publish("base-sensitivity.csv","职业 Tier 分项 条件 替补% 整卡% 净增pp 实值 试读".split(),sensitivity,verify)
    publish("base-builds.csv","职业 Tier 分项 成长路线 阶段占比 同条件替补% 同条件整卡% 缺口分".split(),builds,verify)
    publish("dpr-levels.csv","职业 等级 Tier 分项 既有有效削血% DPR档 条件EX".split(),damage,verify)
    publish("loadouts.csv","职业 等级 Tier 力敏体智感魅 HP AC（无外物） 攻击动作攻击数 地速 资源DC 常备法术 默认储法".split(),loadouts,verify)
    print("probes.csv.gz",raw_csv("probes.csv.gz",["职业","等级","Tier","准备","装备","构筑","条件权重","分项",
                           *"bA bB bC bD uA uB uC uD".split(),"A选择","B选择","C选择","D选择"],allrows,verify))


if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--check",action="store_true");main(parser.parse_args().check)
