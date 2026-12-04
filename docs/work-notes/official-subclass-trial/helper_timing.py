"""队友交出真实行动帮忙启动的成对复核，不重新掷正式六项。"""
from collections import defaultdict
from sourcebook import write
from mechanics import F,ONE,dice,compress,attack_chance
from dpr.resource_matrix.model import targets

def attack(ac,bonus,n,faces,flat):
    h=attack_chance(ac,bonus);crit=F(1,20)
    return compress([(0,1-h)]+[(x,q*(h-crit)) for x,q in dice(n,faces,flat)]+[(x,q*crit) for x,q in dice(2*n,faces,flat)])

def value(hp,events):
    states={0:1.};raw=0.
    for row in events:
        nxt=defaultdict(float);raw+=sum(float(p)*x for x,p in row)
        for prior,share in states.items():
            for x,p in row:nxt[min(hp,prior+x)]+=share*float(p)
        states=nxt
    return raw,sum(h*p for h,p in states.items()),states.get(hp,0.)

def run():
    lv=12;ref=targets()[lv,"close_burst"];hp,ac=ref["hp"],ref["ac"]
    air=attack(ac,8,2,8,5);water=attack(ac,7,2,8,4);caster=attack(ac,9,3,10,0)
    rows=[]
    for shots in (1,2,3):
        ally=attack(ac,11,1,8,5)
        own=[[ally]*shots+[air]*2,[ally]*shots+[air]*2+[water]*2,[ally]*shots+[caster]+[air]*2+[water]*2]
        shared=[[water]*2+[air]*2,[ally]*shots+[caster]+[water]*2+[air]*2,[ally]*shots+[caster]+[water]*2+[air]*2]
        a,b=(value(hp,sum(plan,[])) for plan in (own,shared))
        rows.append([lv,ref["cr"],hp,ac,shots,*(f"{v:.9f}" for v in (a[0],b[0],a[1],b[1],b[1]-a[1],100*(b[1]-a[1])/hp))])
    write("elemental-paid-helper.csv","等级 CR HP AC 队友放弃射击数 独启动三轮原始HP 分担三轮原始HP 独启动三轮有效HP 分担三轮有效HP 全队净变HP 全队净变pp".split(),rows)
    return rows
if __name__=="__main__":print(*run(),sep="\n")
