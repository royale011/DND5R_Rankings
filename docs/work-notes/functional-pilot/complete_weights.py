"""将同一功能的常见互斥任务合为唯一主分，原始数据与备选分档独立。"""
import argparse
from fractions import Fraction as F
from pathlib import Path
from statistics import mean

from complete_trial import OUT, DEV, HOLD, LEVELS, WINDOWS, read, serialize, display, write, check_export
from complete_aspects import attack_chance, advantage, check, dex, pb, saving_throw, spell
from measure import WEIGHTS

PAIRS={"团队增益与行动支援":("A","远程盟友攻击","近战盟友攻击"),
       "社交与交涉":("D","只接受双方口答","也接受书面陈情")}
FIELDS=("职业","Tier","分项","单位","替补达成%","整卡达成%","绝对增益pp","实值","正式DPR显示","条件EX见证")


def task_pair(name,lv,window,axis,ordinary):
    if axis=="团队增益与行动支援":
        ranged=ordinary
        if name==HOLD and spell(name,lv,"Shining Smite",window):
            # 栅道相隔20尺，标枪属于近战武器。两击共用一次附赠施法与专注。
            h=attack_chance(16,4+pb(lv))
            ranged=max(ranged,F(1,2)+(1-(1-h)**2)*F(1,4))
        melee=ranged
        if name=="游荡者":
            h=advantage(attack_chance(16,dex(name,lv)+pb(lv)))
            prone=1-saving_throw(8+pb(lv)+dex(name,lv),2)
            melee=max(melee,F(1,2)+h*prone*F(1,4))
        return ranged,melee
    translation=(name=="法师" and (window!=WINDOWS[0] or spell(name,lv,"Comprehend Languages",window)))
    signed=max(ordinary,check(15,2)*translation)
    return ordinary,signed


def products():
    details=[]
    variant=[]
    central=[]
    for name in (*DEV,HOLD):
        pre="holdout" if name==HOLD else "development"
        original=[r for r in read(OUT/(pre+"-raw.csv")) if r["职业"]==name]
        lvrows=[r for r in read(OUT/(pre+"-functional-levels.csv")) if r["职业"]==name]
        for stage in original:
            axis=stage["分项"]
            if axis not in PAIRS:
                central.append([stage[k] for k in FIELDS])
                continue
            letter,first,second=PAIRS[axis]
            weight=WEIGHTS["ABCD".index(letter)]
            trials=[]
            for r in lvrows:
                if r["功能"]!=axis:continue
                lv=int(r["等级"]);window=r["准备时机"]
                previous=F(r["u"+letter])
                left,right=task_pair(name,lv,window,axis,previous)
                b=F(r["替补达成%"]);u=F(r["整卡达成%"])
                # 两种情况下普通席位都是同一名文员或相同命中率的射手／近战同伴。
                trials.append((b,u,previous,left,right))
                details.append([name,lv,window,axis,letter,weight,first,second,r["b"+letter],
                                previous,left,right,(left+right)/2])
            assert len(trials)==len(LEVELS)*len(WINDOWS)
            for share in (F(0),F(1,4),F(1,2),F(3,4),F(1)):
                b=mean(x[0] for x in trials)
                u=mean(raw+weight*((1-share)*a+share*c-old) for _,raw,old,a,c in trials)
                gain=100*(u-b)/(100-b)
                variant.append([name,"T2",axis,second,share,b,u,u-b,gain])
                if share==F(1,2):
                    central.append([name,"T2",axis,"缺口补足分",b,u,u-b,gain,"",""])
    return {
        "weighted-aspects.csv":serialize(FIELDS,central),
        "paired-conditions.csv":serialize(["职业","等级","准备时机","分项","原题","原题权重%","第一种","第二种","共同替补","原题实值","第一种实值","第二种实值","等值配对后"],details),
        "condition-weights.csv":serialize(["职业","Tier","分项","被改变份额的条件","该条件份额","替补达成%","整卡达成%","绝对增益pp","缺口补足分"],variant)}


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check",action="store_true")
    cli.add_argument("--redisplay",action="store_true")
    cli.add_argument("--bands",type=Path)
    cli.add_argument("--to",type=Path)
    args=cli.parse_args()
    if args.bands or args.to:
        if not (args.redisplay and args.to):cli.error("另读档须使用 --redisplay --to；可另给 --bands")
        try:check_export(args.to,args.bands)
        except ValueError as err:cli.error(str(err))
    if not args.redisplay:
        for filename,raw in products().items():write(OUT/filename,raw,args.check)
    write(args.to or OUT/"weighted-display.csv",display(OUT/"weighted-aspects.csv",args.bands),args.check)
