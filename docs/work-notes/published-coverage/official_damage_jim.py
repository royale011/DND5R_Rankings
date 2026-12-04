"""A real same-slot comparison of subclass-free CME attackers and the AI darts."""
import csv,gzip,itertools,math
from collections import defaultdict
from official_damage_export import HISTORY,save
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import targets,attack,dice,budget,knows,primary,proficiency,slots
def cast(spell,slot,cme,lv,adv=False):
    jim=spell=="Jim"
    return attack(dice(2,4 if jim else 6)+dice(cme-2,8),0,primary(lv)+proficiency(lv),edge=adv,
                  count=slot+(2 if jim else 1),withinFive=False,**({"jimDarts":True} if jim else {}))

def raw_bound(job):
    ac=job["target"]["ac"];answer=0.
    for t in job["turns"]:
        for e in t:
            k=2 if e["edge"] else 1;n=e["count"]
            def chance(armor):
                misses=sum(d!=20 and (d==1 or d+e["bonus"]<armor) for d in range(1,21))/20
                return 1-misses**k
            floor=math.floor(ac);frac=ac-floor
            hit=(1-frac)*chance(floor)+frac*chance(floor+1)
            crit=1-.95**k;one=.05**k;v=sum(n0*(faces+1)/2 for n0,faces,_ in e["dice"])
            if e.get("jimDarts"):
                answer+=n*((hit+crit)*v+crit*2.5)*(1-one)**(n-1)
                if job["boon"]:answer+=v*((1-one)**n-hit**n)
            else:
                answer+=n*(hit+crit)*v
                if job["boon"]:answer+=v*(1-hit**n)
    return answer/len(job["turns"])

def best(plans,jobs,select):
    candidates=sorted(((raw_bound(j),p,j) for p,j in zip(plans,jobs) if select(p)),key=lambda x:-x[0])
    win=None
    for i in range(0,len(candidates),8):
        if win and candidates[i][0]<win[1][1]-4*win[1][3]:break
        part=candidates[i:i+8];v=engine.node([x[2] for x in part],8192,7313621^142173)
        choice=max(((x[1],q) for x,q in zip(part,v)),key=lambda h:h[1][1])
        if win is None or choice[1][1]>win[1][1]:win=choice
    return win
def main():
    from official_damage import bounded_dice
    bounded_dice()
    former={}
    with gzip.open(HISTORY/"profiles.csv.gz","rt",encoding="utf-8-sig",newline="") as f:
        for row in csv.DictReader(f):
            if row["身份"] in ("Wizard","Bard","EldritchKnight") and row["配置"]=="基准配置" and row["分项"] in ("近距持续","近距爆发"):
                former[row["身份"],int(row["等级"]),row["分项"]]=row
    out=[]
    for cls in ("Wizard","Bard","EldritchKnight"):
        for lv in range(1,21):
            if not knows(cls,lv,"Jim's Magic Missile") or not knows(cls,lv,"Conjure Minor Elementals"):continue
            stock=budget(cls,lv,True)
            # Identical pair of three-round fights, real slot expenditures for
            # each one. Cast CME in R1 and use one actual spell per later turn.
            plans=[];jobs=[];t=targets()[lv,"close_sustained"]
            for cme in sorted(set(k for k in stock if k>=4)):
                rem=list(stock);rem.remove(cme)
                for s2,s3 in sorted(set(itertools.permutations(rem,2))):
                    if s2<s3:continue
                    for a,b in itertools.product(("Jim","Ray"),repeat=2):
                        if a=="Ray" and s2<2 or b=="Ray" and s3<2:continue
                        for adv in (False,True):
                            jobs.append(dict(target=t,turns=[[],[cast(a,s2,cme,lv,adv)],[cast(b,s3,cme,lv,adv)]],
                                boon=lv>=19,salt=lv*23))
                            plans.append((cme,s2,s3,a,b,adv))
            if jobs:
                for adv in (False,True):
                    for cohort in ("同槽只用灼热射线","至少一轮吉姆的魔法飞弹"):
                        win=best(plans,jobs,lambda q:q[-1]==adv and (cohort=="同槽只用灼热射线")==("Jim" not in q))
                        if not win:continue
                        p,v=win;old=former[cls,lv,"近距持续"]
                        out.append((cls,lv,"近距持续",cohort,adv,p[0],p[1],p[2],p[3]+"/"+p[4],
                            v[0],v[1],100*v[1]/t["hp"],old["own可归因%"],old["own路线"]))
            # A single high round with an earmarked previous action. Compare to
            # the same sheet's prior warning projection separately from cold N.
            stock=slots(cls,lv);t=targets()[lv,"close_burst"];jobs=[];plans=[]
            for cme in sorted(set(k for k in stock if k>=4)):
                rem=list(stock);rem.remove(cme)
                for sr in sorted(set(rem)):
                    for spell in ("Jim","Ray"):
                        if spell=="Ray" and sr<2:continue
                        for adv in (False,True):
                            jobs.append(dict(target=t,turns=[[cast(spell,sr,cme,lv,adv)]],boon=lv>=19,salt=lv*23+2))
                            plans.append((cme,sr,spell,adv))
            if jobs:
                for spell,adv in itertools.product(("Jim","Ray"),(False,True)):
                    win=best(plans,jobs,lambda p:p[2:]==(spell,adv))
                    if not win:continue
                    p,v=win;old=former[cls,lv,"近距爆发"]
                    view="Xt" if adv else "Xs"
                    out.append((cls,lv,"近距爆发／已预启",spell,adv,p[0],p[1],"",spell,v[0],v[1],100*v[1]/t["hp"],
                        old[view+"可归因%"],old[view+"路线"]))
    save("dpr-jim-cme.csv",("身份","等级","分项","搭配","全攻击已有优势","CME环级","下一枚位","第三枚位","施法序列","原始HP","有效HP","削血%",
         "上版同卡该机会%","上版该机会动作"),out)
    print(len(out))
if __name__=="__main__":main()

