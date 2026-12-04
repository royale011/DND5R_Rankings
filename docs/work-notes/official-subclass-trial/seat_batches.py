"""在晨晚共用余量的真实任务中复查子职差量，保存双方日程及交付人。"""
from pathlib import Path
from functools import lru_cache
from itertools import product
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor,as_completed
import argparse,hashlib,math
from sourcebook import HERE,BASE,SUBS,groups,write,ROOT,PARTS
from actor import Subject,available_cards,investment_choices
from registry import MODES,NOTES
from trial import career_weights
from days import Card,WINDOWS,PRIMARY,CLASSES,SHELLS,DAYS,COMBAT_WEIGHTS,schedules,LEVELS,tier,F
from gear import weights
from corpus import variants
from common import read,TIER_LEVELS
from revisions import complete,current


@lru_cache(None)
def parent_decisions(cls,lv,w,stock,variant,shell,day,rich):
    return schedules(Card(cls,lv,w,stock,plan=(),variant=variant),shell,day,rich)


def run(key):
    s=SUBS[key];modes=MODES[key];charts=groups(s)
    stages=defaultdict(lambda:[0.,0.,0.,0.,0.]);examples={};per_level=defaultdict(lambda:[0.,0.,0.])
    for lv in LEVELS:
        t=tier(lv);base=dict(variants(s.cls,lv));new=career_weights(key,lv)
        matched={k:k if k in base else k.partition("·塑能")[0] for k,_ in new}
        ratio={name:sum(m for k,m in new if matched[k]==name) for name in base}
        if lv<3 and not (s.file_class in ("deathknight","demonhunter") or s.cls=="Fighter" and s.short in ("Eldritch Knight","Psi Warrior","Arcane Archer")):continue
        for (var,p),w,kit,choice,mode,(invest,adoption) in product(new,WINDOWS,PRIMARY,range(len(charts)),modes,investment_choices(key)):
            share=float(adoption*p*weights(t)[PRIMARY.index(kit)]/(4*len(charts)*len(modes)))
            rootvar=matched[var];base_factor=float(base[rootvar]/ratio[rootvar])
            c=Subject(s.cls,lv,w,kit,plan=(),variant=var,key=key,branch=choice,mode=mode,invest=invest)
            for day,shell,rich in product(range(3),range(2),(False,True)):
                before=parent_decisions(s.cls,lv,w,kit,rootvar,shell,day,rich)
                cards=available_cards(c)
                options=[schedules(card,shell,day,rich) for card in cards]
                winner={cw:max(range(len(cards)),key=lambda i:options[i][cw][0]) for cw in COMBAT_WEIGHTS}
                after={cw:options[i][cw] for cw,i in winner.items()}
                for combat in COMBAT_WEIGHTS:
                    old=before[combat];newday=after[combat];delta=share*(newday[0]-base_factor*old[0])
                    st=stages[t,shell,combat,int(rich)+1,day]
                    for i,x in enumerate((newday[0],newday[1],newday[2],base_factor*old[0],1)):st[i]+=share*x
                    if combat==60 and not rich:
                        stage=per_level[lv,shell,day]
                        stage[0]+=share*base_factor*old[0];stage[1]+=share*newday[0];stage[2]+=share
                        if abs(newday[0]-old[0])>1e-10:
                            card=cards[winner[combat]]
                            change_mode=mode if mode==card.mode else mode+"→"+card.mode
                            candidate=(abs(newday[0]-old[0]),lv,w,kit,var,change_mode,card.branch,old[0],newday[0],*old[3:6],*newday[3:6])
                            if candidate[0]>examples.get((t,shell,day),(0,))[0]:examples[t,shell,day]=candidate
    # Prior stage values contain levels 1–2 even in subclasses which only begin at 3.
    reference={(int(r["Tier"]),SHELLS.index(r["队伍"]),int(r["战斗权重%"]),int(r["起始剩余槽方案"]),DAYS.index(r["日程"])):r
               for r in read(BASE/"seat-days.csv") if r["职业"]==CLASSES[s.cls] and r["装备"]=="中心" and r["日程"] in DAYS}
    out=[]
    for (t,sh,cw,rich,day),r in reference.items():
        a=stages[t,sh,cw,rich,day];lo,hi=TIER_LEVELS[t-1];n=hi-lo+1
        diff=100*(a[0]-a[3])/n
        st=float(r["整队%"])+diff;b=float(r["同队替补%"])
        if not -.000001<=st<=100.000001:raise ValueError((key,t,day,st))
        out.append([key,t,SHELLS[sh],cw,rich,DAYS[day],r["整队%"],f"{st:.12f}",f"{diff:.12f}",r["同队替补%"],f"{st-b:.12f}"])
    stem=hashlib.sha256(key.encode()).hexdigest()[:12]
    path=PARTS/s.cls
    path.mkdir(parents=True,exist_ok=True)
    write(path/(stem+"-days.csv"),"身份 Tier 队伍 战斗% 余位 日程 底盘整队% 子职整队% 相对底盘pp 同队替补% 相对替补pp".split(),out)
    write(path/(stem+"-decisions.csv"),"身份 Tier 队伍 日程 等级 准备 配发 构筑 形态 法表分支 底盘成功率 子职成功率 底盘早 底盘晚 底盘改备 子职早 子职晚 子职改备".split(),[
        [key,t,SHELLS[sh],DAYS[day],*rec[1:]] for (t,sh,day),rec in examples.items()])
    write(path/(stem+"-level-days.csv"),"身份 等级 队伍 日程 底盘中心成功率 子职中心成功率".split(),[
        [key,lv,SHELLS[sh],DAYS[day],f"{a/n:.14f}",f"{b/n:.14f}"] for (lv,sh,day),(a,b,n) in per_level.items()])
    complete(key,"days")
    return key,len(examples)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--classes",nargs="+");p.add_argument("--workers",type=int,default=4);p.add_argument("--force",action="store_true");a=p.parse_args()
    items=[k for k in NOTES if (not a.classes or SUBS[k].cls in a.classes) and (a.force or not current(k,"days"))]
    with ProcessPoolExecutor(a.workers,max_tasks_per_child=1) as pool:
        for f in as_completed([pool.submit(run,k) for k in items]):print(*f.result(),flush=True)
