"""T2 试评的发布入口。默认只跑开发席位，--holdout 独立跑留出席位。"""
import argparse
import csv
from fractions import Fraction as F
from statistics import mean
from pathlib import Path
from collections import defaultdict

from complete_aspects import HERE, DEV, HOLD, REF, AXES, LEVELS, WINDOWS, WEIGHTS, panel
from complete_days import DAYS, SHELLS, schedule
from measure import band as previous_band
from seats import csvdata

OUT=HERE/"complete"
OFFICIAL=HERE.parent/"dpr-class-matrix"/"official"
EN={"游荡者":"Rogue","法师":"Wizard","牧师":"Cleric",HOLD:"Paladin"}
WEIGHT_CASES=(60,40,75)


def read(path):
    with path.open(encoding="utf-8-sig",newline="") as stream:return list(csv.DictReader(stream))


def prefix(held):
    return "holdout" if held else "development"


def weighted(row):
    return sum(w*F(x) for w,x in zip(WEIGHTS,row))


def serialize(header,rows):
    return csvdata(header,rows).encode("utf-8-sig")


def output(names):
    header=["职业","等级","准备时机","功能",*"bA bB bC bD uA uB uC uD".split(),"替补达成%","整卡达成%","绝对增益pp"]
    lvrows=[]
    stages=[]
    controls={(r["人物"],int(r["等级"])):r for r in read(HERE/"control-paired-levels.csv") if r["题组"]=="等值配对"}
    published=read(OFFICIAL/"tiers.csv")
    dprlevels=read(OFFICIAL/"levels.csv")
    damage=[]
    for name in names:
        raw=defaultdict(list)
        for lv in LEVELS:
            for win in WINDOWS:
                pairs=panel(name,lv,win,controls)
                assert len(pairs)==len(AXES)
                for axis,(b,u) in zip(AXES,pairs):
                    b,u=tuple(map(F,b)),tuple(map(F,u))
                    assert len(b)==len(u)==4 and all(0<=p<=1 for p in (*b,*u)),(name,lv,win,axis,b,u)
                    x,y=weighted(b),weighted(u)
                    lvrows.append([name,lv,win,axis,*b,*u,x,y,y-x])
                    raw[axis].append((x,y))
        for row in dprlevels:
            if row["身份"]==EN[name] and row["Tier"]=="2":
                damage.append([name,row["等级"],row["分项"],row["查档用未舍入%"],row["DPR量尺版本"]])
        selection=[r for r in published if r["身份"]==EN[name] and r["Tier"]=="2"]
        assert len(selection)==6
        for row in selection:
            stages.append([name,"T2",row["分项"],"有效削血%","","","",row["查档用未舍入%"],row["DPR评级"],row["条件EX见证"]])
        for axis in AXES:
            b,u=(mean(c) for c in zip(*raw[axis]))
            g=100*(u-b)/(100-b)
            stages.append([name,"T2",axis,"缺口补足分",b,u,u-b,g,"",""])
    dayrows=[]
    totals=defaultdict(list)
    for name in names:
        for lv in LEVELS:
            for shell in SHELLS:
                for win in WINDOWS:
                    for day in DAYS:
                        for wc in WEIGHT_CASES:
                            # 重现11月29日的已发布样本。当前扩展版同时结算后援反迷惑。
                            v,n,c,early,late,remaining=schedule(name,lv,day,win,shell,wc,countercharm=False)
                            baseline=schedule(REF,lv,day,win,shell,wc,countercharm=False)[0]
                            assert 0<=v<=1 and v==(wc*c+(100-wc)*n)/100
                            dayrows.append([name,lv,shell,win,day,wc,n,c,v,baseline,100*(v-baseline),early,remaining,late])
                            totals[name,shell,wc,day].append((n,c,v,baseline))
    summary=[]
    for name in names:
        for shell in SHELLS:
            for wc in WEIGHT_CASES:
                for omit in ("",*DAYS):
                    entries=[v for d in DAYS if d!=omit for v in totals[name,shell,wc,d]]
                    outside,fight,absolute,base=(100*mean(col) for col in zip(*entries))
                    summary.append([name,"T2",shell,wc,("去掉"+omit) if omit else "三日等值",
                                    outside,fight,absolute,base,absolute-base])
    return {"functional-levels.csv":serialize(header,lvrows),
            "dpr-levels.csv":serialize(["职业","等级","分项","有效削血%","来源版本"],damage),
            "raw.csv":serialize(["职业","Tier","分项","单位","替补达成%","整卡达成%","绝对增益pp","实值","正式DPR显示","条件EX见证"],stages),
            "days.csv":serialize(["职业","等级","队伍","准备时机","冒险日","战斗权重%","战斗外达成","战斗达成","全日达成","同队替补达成","净增pp","日间决策","入夜余量","晚间策略"],dayrows),
            "teams.csv":serialize(["职业","Tier","队伍","战斗权重%","日程","战斗外%","战斗%","全队%","同队替补%","席位净增pp"],summary)}


def display(path,custom=None):
    if custom:
        cuts=[(row["档"],F(row["下界"])) for row in read(custom)]
        if not cuts or any(x<=0 for _,x in cuts) or len({k for k,_ in cuts})!=len(cuts) or any(a<=b for (_,a),(_,b) in zip(cuts,cuts[1:])):
            raise ValueError("备选表应按正下界严格递减，每档一行；零、负值单列")
        def classify(value):
            if value<=0:return "净拖累" if value<0 else "F"
            return next((grade for grade,lower in cuts if value>=lower),"E-")
    else:classify=previous_band
    rows=[]
    for r in read(path):
        value=F(r["实值"])
        grade=r["正式DPR显示"] or classify(value)
        if value==0 and not r["正式DPR显示"]:grade="本组零增量"
        rows.append([r["职业"],r["Tier"],r["分项"],r["单位"],r["实值"],f"{float(value):.3f}",grade,
                     "沿用 dpr-v2.3" if r["正式DPR显示"] else "备选映射" if custom else "试读，待官方分布",r["条件EX见证"]])
    return serialize(["职业","Tier","分项","单位","实值","显示数值","显示档","状态","条件EX见证"],rows)


def write(path,content,check_only):
    if check_only:
        if path.read_bytes()!=content:raise SystemExit(f"与原始实测不一致 {path}")
    else:path.write_bytes(content)
    print(path.name,len(content.splitlines())-1)


def check_export(destination,bands):
    regular=("functional-levels","dpr-levels","raw","days","teams","display")
    reserved={OUT/f"{phase}-{name}.csv" for phase in ("development","holdout") for name in regular}
    reserved.update(OUT/(n+".csv") for n in ("two-encounters","witnesses","weighted-aspects",
                                               "weighted-display","paired-conditions","condition-weights"))
    if bands:reserved.add(bands)
    if destination.resolve() in {p.resolve() for p in reserved}:
        raise ValueError("备选显示不能覆盖来源或已发布表")


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--holdout",action="store_true")
    cli.add_argument("--check",action="store_true")
    cli.add_argument("--redisplay",action="store_true")
    cli.add_argument("--bands",type=Path)
    cli.add_argument("--to",type=Path)
    args=cli.parse_args()
    pre=prefix(args.holdout)
    if (args.bands or args.to) and not args.redisplay:cli.error("--bands 和 --to 仅用于 --redisplay")
    if args.bands and not args.to:cli.error("请用 --to 指定备选显示文件")
    if not args.check:OUT.mkdir(exist_ok=True)
    if not args.redisplay:
        for filename,body in output((HOLD,) if args.holdout else DEV).items():
            write(OUT/(pre+"-"+filename),body,args.check)
    raw=OUT/(pre+"-raw.csv")
    target=args.to or OUT/(pre+"-display.csv")
    if args.to:
        try:check_export(target,args.bands)
        except ValueError as err:cli.error(str(err))
    write(target,display(raw,args.bands),args.check)
