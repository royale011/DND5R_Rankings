"""共同追缴日的少量具名当轮动作，使用本日残血而非正式DPR的平均百分比。"""
from functools import lru_cache
from day_damage import HP,OBJECTS
from mechanics import *
from trial import *

@lru_cache(None)
def strikes(hp,ac,attacks,targets,mod,die,flat,rider_n,rider_die,rider_flat,edge,crit,extra_die=0):
    h=attack_chance(ac,mod);k=F(21-crit,20)
    h=max(h,k)
    if edge>0:h=adv(h);k=adv(k)
    if edge<0:h*=h;k*=k
    def roll(n,extra):
        d=dice(n,die,flat)
        if extra_die:d=plus(d,dice(n,extra_die))
        if extra:d=plus(d,dice(n*rider_n,rider_die,rider_flat))
        return tuple((v,float(p)) for v,p in d)
    arrays=[(roll(1,extra),roll(2,extra)) for extra in (False,True)]
    def allhits(limit,special):
        state={(0,special):1.0};values=[0.]
        for _ in range(limit):
            nxt={}
            for (d,b),v in state.items():
                nxt[d,b]=nxt.get((d,b),0)+v*float(1-h)
                for prob,ds in ((float(h-k),arrays[b][0]),(float(k),arrays[b][1])):
                    for x,pr in ds:
                        key=(min(hp,d+x),False);nxt[key]=nxt.get(key,0)+v*prob*pr
            state=nxt;values.append(sum(d*p for (d,b),p in state.items()))
        return values
    simple=allhits(attacks,False);enhanced=allhits(attacks,bool(rider_n or rider_flat))
    delivered=enhanced
    for _ in range(1,targets):
        delivered=[max(delivered[j-i]+simple[i] for i in range(j+1)) for j in range(attacks+1)]
    return delivered[-1]/(targets*hp)


def action(c,near,slot):
    s=c.spec.short;l=c.lv;t=c.t-1;hp=HP[t];targets=1 if near else OBJECTS[t]
    crit=20;edge=0;extra_die=0;first=0;size=6;one=0;candidates=[]
    mod=c.stat("dex");acc=mod+c.prof;flat=mod;die=8;count=c.attacks;used=False
    if c.cls=="Barbarian":
        mod=c.stat("str");acc=mod+c.prof;flat=mod+2+(l>=9)+(l>=16);die=12 if near else 6;edge=int(near)
        if s=="Berserker":first=2+(l>=9)+(l>=16);used=True
        if s=="Zealot":first=1;one=l//2;used=True
        if s=="Giant" and l>=6:extra_die=6;used=True
        if s=="Beast" and near:count+=1;die=6;used=True
    elif c.cls=="Fighter":
        count*=2;acc+=2*(not near)
        if s=="Champion":crit=18 if l>=15 else 19;used=True
        if s=="Psi Warrior":first=1;size=parse_num(c,"psi");one=c.stat("int");used=True
        if s=="Battle Master":first=1;size=parse_num(c,"maneuver");used=True
        if s=="Samurai":edge=1;used=True
        if s=="Echo Knight" and near:count+=2;used=True
    elif c.cls=="Rogue":
        count=1;die=8 if near else 6;edge=int(l>=3);first=(l+1)//2
        if s=="Assassin":one=l;used=True
        if s=="Phantom" and not near and targets>1:used=False # second target gets a separate capped hit; formal six-item model owns it
        if s=="Thief" and l>=17:
            single=strikes(hp,AC[t],1,1,acc,die,flat,first,6,0,edge,20)
            # Two separate turns, shooting different targets when possible. A solo target gets capped just once.
            if not near:candidates.append((min(1.,single*2/targets),"盗贼两次先攻分别选两个目标"))
    elif c.cls=="Monk" and near:
        die=(6,8,10,12)[t];count+=2+(l>=10)
        if s=="Mercy":first=1;size=die;one=c.stat("wis");used=True
        if s=="Astral Self" and l>=17 and c.ready:count+=1;used=True
    elif c.cls=="Paladin":
        mod=c.stat("str");flat=mod;acc=c.prof+mod;die=8 if near else 6
        edge=0 if near else -1
        if l>=11:extra_die=8
        if s=="Devotion":acc+=max(1,c.stat("cha"));used=True
        if s=="Vengeance":edge=1 if near else 0;used=True
        if s=="Ebon Blade":
            first=max(1,slot)+1;size=8;used=True
        elif used:first=max(1,slot)+1;size=8
    elif c.cls=="Bard":
        if s in ("Swords","Valor") and l>=6:count=2;used=True
        if s=="Whispers" and near:
            first=8 if l>=15 else 5 if l>=10 else 3 if l>=5 else 2;used=True
    elif c.cls=="Artificer":
        if s=="Armorer":
            mod=c.stat("int");acc=mod+c.prof+int(l>=9);flat=mod+int(l>=9)
            if c.mode=="潜入" and not near:die=6;first=1;used=True
            if c.mode=="无畏" and near:die=10;used=True
            if c.mode=="守护" and near:die=8;used=True
    elif c.cls=="Druid" and c.spec.short=="Stars" and c.mode=="弓":
        mod=c.prime;acc=c.prof+mod;flat=mod;die=8;count=1;first=int(l>=10);size=8;used=True
    if used:
        q=strikes(hp,AC[t],count,targets,acc,die,flat,first,size,one,edge,crit,extra_die)
        candidates.append((q,"本子职当轮的武器及命中后资源"))
    return max(candidates,default=(0.,"无额外攻击方案"))
