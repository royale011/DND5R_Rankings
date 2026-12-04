"""Audit conditional scenario weights from the independent, pre-outcome frame seeds."""
from collections import Counter
from setting_damage import WORK,SEEDS,obj,tier
from library import write

MASK=2**32-1
def mix(x):
    x&=MASK
    x=((x^(x>>16))*0x85ebca6b)&MASK
    x=((x^(x>>13))*0xc2b2ae35)&MASK
    return (x^(x>>16))&MASK

def export(n,seeds=SEEDS):
    roster=obj(WORK/"roster.json");panels=obj(WORK/"panels.json");rows=[]
    for k in roster:
        s,env=k.split("/");lv=int(s);t=tier(lv)
        for w in panels[env+"/"+str(t)]:
            i,slot,brief=w["w"],w["slot"],w["brief"]
            for ri,seed in enumerate(seeds):
                salt=mix(seed^(lv+1)*36007^(i+1)*67897)
                for mode in ("G","A"):
                    a=mode=="A";modern=a and env=="modern";counts=Counter()
                    for j in range(n):
                        key=mix(salt^(j+1)*0x9e3779b1);case=(key>>4)&1;gate=(j+(mix(salt^712113)&3))&3
                        campus=(slot+case+t)%4!=0
                        statue=bool(campus and slot in (0,2,3) and brief==3) if a and env=="arcavios" else brief==3 and i in (1,4,7) and gate==0
                        sunlight=i==7 and gate<2 if a and env=="night" else i in (1,6) and gate<2
                        link=modern and (slot==1 and case==1 or slot==2 and t>=2 and case==0 or slot==3 and t>=3)
                        device=modern and slot!=4
                        risk=a and env=="night" and slot==3 and brief>0 and gate<2
                        counts.update({"雕像与已完休息":int(statue),"直射日光":int(sunlight),"自愿供血者及剩余生命骰":int(risk),
                                       "现代两端实际接通":int(link),"可用现代设备":int(device),
                                       "看得见且落点近身的接线插口":int(link and device and gate==0),
                                       "自身法术书平板可能供电":int((modern or gate!=0) and not(modern and slot==4 and gate==0))})
                    rows.append((lv,env,i,mode,"甲乙"[ri],n,*(counts[m]/n for m in GATES)))
    write("setting-damage-opportunity-priors.csv.gz",["等级","环境","窗口","版本","确认","样本",*GATES],rows)
    return len(rows)

GATES=["雕像与已完休息","直射日光","自愿供血者及剩余生命骰","现代两端实际接通","可用现代设备","看得见且落点近身的接线插口","自身法术书平板可能供电"]
