"""生成逐日见证与分阶席位，不把不同日程或不同装备当作独立人物。"""
import argparse
from collections import defaultdict
from corpus import variants, raw_csv
from days import *
from gear import weights


def run(check_only):
    for lv in LEVELS:
        listed=rear_list(lv);assert len(listed)<=len(Card("Bard",lv).known)
        assert all(native("Bard",name) and SPELL[name]["level"]<=Card("Bard",lv).rank for name in listed)
    raw=[];stages=[]
    for cls,cn in CLASSES.items():
        totals=defaultdict(lambda:[0.0]*5)
        for lv in LEVELS:
            t=tier(lv)
            for w,stock in product(WINDOWS,PRIMARY):
                r=Card("Ref",lv,w,stock,plan=())
                for var,part in variants(cls,lv):
                    c=Card(cls,lv,w,stock,plan=(),variant=var)
                    wt=float(part*weights(t)[PRIMARY.index(stock)]/4)
                    for shell,day,rich in product(range(2),range(3),range(2)):
                        ref=schedules(r,shell,day,bool(rich))
                        for cw,res in schedules(c,shell,day,bool(rich)).items():
                            val,out,fight=res[:3];base=ref[cw][0]
                            if not (0<=out<=1 and 0<=fight<=1.000000001 and abs(val-(cw*fight+(100-cw)*out)/100)<1e-10):
                                raise ValueError((c,day,shell,res))
                            raw.append((cn,lv,t,w,stock,var,format(wt,".16g"),SHELLS[shell],DAYS[day],1+rich,cw,
                                        *(format(a,".16g") for a in (out,fight,val,base)),*res[3:]))
                            for key,share in (("中心",wt),("无相关配发",float(part)/4 if stock==PRIMARY[0] else 0)):
                                for schedule in ("三日等值",DAYS[day]):
                                    acc=totals[t,shell,cw,rich,key,schedule]
                                    for i,x in enumerate((out,fight,val,base,1)):acc[i]+=share*x
        for (t,shell,cw,rich,key,schedule),vals in totals.items():
            out,fight,val,base=(100*x/vals[-1] for x in vals[:4])
            stages.append([cn,t,SHELLS[shell],cw,rich+1,key,schedule,*(format(a,".12f") for a in (out,fight,val,base,val-base))])
        print(cn,flush=True)
    publish("seat-days.csv","职业 Tier 队伍 战斗权重% 起始剩余槽方案 装备 日程 战斗外% 战斗% 整队% 同队替补% 席位净增pp".split(),stages,check_only)
    print("day-decisions.csv.gz",raw_csv("day-decisions.csv.gz",
          "职业 等级 Tier 窗口 携装 路线 条件权重 队伍 日程 起始剩余槽方案 战斗权重% 晨间达成 战斗达成 整日达成 同队替补 晨间行动 晚间行动 事前改备 入夜本席位环 入夜后援位环 剩余干预".split(),raw,check_only))


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--check",action="store_true");run(p.parse_args().check)
