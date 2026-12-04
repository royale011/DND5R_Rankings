"""T2 四张席位卡的功能试题。分开保存达成率和借用既有量尺的显示档。"""
from collections import defaultdict
from fractions import Fraction as F
from functools import lru_cache
from itertools import product

from measure import HERE, WEIGHTS, attack_chance, check, saving_throw
from recon import missions, baseline as recon_baseline, chance
from recon_cards import NAMES, WINDOWS, SHEETS, SPELLS, prepared, wizard_book, native
from seats import Card, batteries, survive, advantage

DEV=("游荡者","法师","牧师")
HOLD="圣武士"
REF="普通替补"
AXES=("自身生存与持续行动","队友防护、救援与恢复","控场与战场分隔","魔法反制与解除","团队增益与行动支援","战术机动与投送",
      "侦察与情报","社交与交涉","环境探索与操作","制造、补给与长期准备","战役级解题")
PAL=("Bless","Cure Wounds","Command","Aid","Lesser Restoration","Shield of Faith","Warding Bond","Revivify","Dispel Magic")
LEVELS=range(5,11)


def pb(lv):return 3+int(lv>=9)
def strength(name,lv):return 4 if name==HOLD else -1
def dex(name,lv):return {"游荡者":4+int(lv>=8),"法师":3,"牧师":2,HOLD:0,REF:2}[name]
def wis(name,lv):return {"游荡者":1+int(lv==10),"法师":1,"牧师":4+int(lv>=8),HOLD:-1,REF:2}[name]
def cha(name,lv):return {"游荡者":0,"法师":-1,"牧师":0,HOLD:3+int(lv>=8),REF:0}[name]
def casting(name,lv):return cha(name,lv) if name==HOLD else 4+int(lv>=8)
def aura(name,lv):return cha(name,lv) if name==HOLD and lv>=6 else 0
def spell_level(name,lv):return (2+int(lv>=9)) if name==HOLD else (lv+1)//2 if name in ("法师","牧师") else 0


def spell(name,lv,title,window,*,intervention=False):
    cls={"法师":"Wizard","牧师":"Cleric",HOLD:"Paladin"}.get(name)
    if not cls:return False
    rank=SPELLS[title]["level"]
    if cls=="Cleric" and intervention and lv>=10 and rank<=5 and native(cls,title) and SPELLS[title]["time"][0]["unit"]!="reaction":
        return True
    if rank>spell_level(name,lv):return False
    if cls=="Paladin":
        return (title in PAL[:6+int(lv>=7)+2*int(lv>=9)] or title in ("Divine Smite","Find Steed")
                or (window==WINDOWS[3] and native(cls,title)))
    if title in prepared(cls,lv,SHEETS[0]):return True
    if cls=="Wizard":return window in WINDOWS[2:] and title in wizard_book(lv,SHEETS[0])
    return window==WINDOWS[3] and native(cls,title)


# 以下离散分布的字典键是实际伤害。攻击检定的天然 1／20 与普通豁免分别计算。
def compress(entries):
    result=defaultdict(F)
    for value,mass in entries:
        if mass:result[value]+=mass
    return tuple(sorted(result.items()))


@lru_cache(None)
def dice(number,sides,flat=0):
    counts={flat:1}
    for _ in range(number):
        nxt=defaultdict(int)
        for x,n in counts.items():
            for face in range(1,sides+1):nxt[x+face]+=n
        counts=nxt
    return tuple((x,F(n,sides**number)) for x,n in counts.items())


@lru_cache(None)
def plus(a,b):
    return compress((x+y,p*q) for x,p in a for y,q in b)


def d20_hit(bonus,edge=0,ac=16):
    h=attack_chance(ac,bonus)
    c=F(1,20)
    if edge>0:return advantage(h),advantage(c)
    if edge<0:return h*h,c*c
    return h,c


@lru_cache(None)
def attack(bonus,parts,flat=0,edge=0):
    h,c=d20_hit(bonus,edge)
    def roll(k):
        result=((flat,F(1)),)
        for n,d in parts:result=plus(result,dice(n*k,d))
        return result
    return compress([(0,1-h)]+[(x,p*(h-c)) for x,p in roll(1)]+[(x,p*c) for x,p in roll(2)])


def save_damage(dc,mod,n,d,flat=0,half=False):
    success=saving_throw(dc,mod)
    rolls=dice(n,d,flat)
    return compress([(x,p*(1-success)) for x,p in rolls]+[(x//2 if half else 0,p*success) for x,p in rolls])


def ruptures(dist):
    return sum(p*(1-saving_throw(min(30,max(10,x//2)),2)) for x,p in dist if x>0)


@lru_cache(None)
def break_concentration(name,lv):
    prof=pb(lv)
    if name=="游荡者":return ruptures(attack(dex(name,lv)+prof,((1,8),((lv+1)//2,6)),dex(name,lv),1))
    if name=="法师":return ruptures(attack(casting(name,lv)+prof,((2,8),)))
    if name=="牧师":
        flame=ruptures(save_damage(8+prof+casting(name,lv),2,2,8,wis(name,lv) if lv>=7 else 0))
        bolt=ruptures(attack(dex(name,lv)+prof,((1,8),),dex(name,lv)))
        return max(flame,bolt)
    if name==HOLD:
        once=ruptures(attack(4+prof,((1,6),),4))
        return 1-(1-once)**2
    return ruptures(attack(5,((1,6),),3))


def persuasion(name,lv,dc=15,*,guide=False,peer=2,enhanced=False):
    if name==REF:return check(dc,peer)
    trained=name in ("游荡者","牧师",HOLD)
    mod=cha(name,lv)+pb(lv)*trained
    floor=10 if name=="游荡者" and lv>=7 else 1
    def actor(add):
        v=check(dc,mod+add,floor)
        return advantage(v) if enhanced else v
    if guide:return max(sum(actor(i) for i in range(1,5))/4,chance(dc,peer,guidance=True))
    return max(actor(0),advantage(check(dc,peer)) if enhanced else check(dc,peer))


def lock(name,lv):
    if name in ("游荡者","法师"):return max(check(15,5),Card(name,lv).lock())
    if name=="牧师":return max(check(15,5),check(15,2+pb(lv)))
    return check(15,5)


def max_hp(name,lv):
    return (9*lv+4 if name==HOLD else 8*lv+3 if name in ("游荡者","牧师") else 7*lv+2)


def endurance(name,lv):
    hp=(max_hp(name,lv)+3)//4
    ac={"游荡者":12+dex(name,lv),"法师":16,"牧师":18,HOLD:20,REF:16}[name]
    if name in ("游荡者","法师"):
        weapon=survive(Card(name,lv),False,name=="法师")
    else:
        h,c=d20_hit(7,0,ac)
        weapon=1-h+sum(p*(h-c) for x,p in dice(1,10,9) if x<hp)+sum(p*c for x,p in dice(2,10,9) if x<hp)
    dex_save=saving_throw(15,dex(name,lv)+(pb(lv) if name=="游荡者" else 0)+aura(name,lv))
    evasion=name=="游荡者" and lv>=7
    blast=dex_save*int((0 if evasion else 10)<hp)+(1-dex_save)*int((10 if evasion else 20)<hp)
    mental=saving_throw(15,wis(name,lv)+(pb(lv) if name in ("法师","牧师",HOLD) else 0)+aura(name,lv))
    focus=saving_throw(10,2+aura(name,lv))
    return (weapon,blast,mental,focus)


def rescue(name,lv,w):
    # 另一半是60尺外用医药包稳定濒死者，四张卡均有可执行的路线。
    a=(1+int(name in ("牧师",HOLD)))*F(1,2)
    heat=int((name=="牧师") or (name==HOLD and (lv>=9 or spell(name,lv,"Warding Bond",w))))
    extract=int(name==HOLD or (name=="法师" and lv>=7))
    b=F(heat+extract,2)
    c=int(spell(name,lv,"Lesser Restoration",w,intervention=True))
    if name=="牧师":
        # 每名伤员缺35，六人；一人至多接受一次本题的随机治疗，无过疗。
        spark=(F(9,2)*(1+int(lv>=7))+wis(name,lv))*(2+int(lv>=6))
        recovered=3*(9+wis(name,lv))+spark
    elif name==HOLD:recovered=3*(9+cha(name,lv))+5*lv
    else:recovered=0
    return (a,b,c,F(recovered,210))


def counters(name,lv,w):
    m=casting(name,lv)
    disrupt=break_concentration(name,lv)
    dispel=spell(name,lv,"Dispel Magic",w,intervention=True)
    a=1-saving_throw(8+pb(lv)+m,2) if spell(name,lv,"Counterspell",w) else 0
    b=int(dispel)
    c=(1 if spell_level(name,lv)>=5 and spell(name,lv,"Dispel Magic",w) else check(15,m)) if dispel else 0
    # 三次分开的守夜均已耗尽有次数限制的进攻资源，只计当场能交出的打断。
    return (a,b,c,disrupt)


def support(name,lv,w):
    neutral=F(1,2)
    ac_hit=attack_chance(15,4)
    f=1-saving_throw(8+pb(lv)+casting(name,lv),2)
    if name=="法师":aim=advantage(ac_hit) # 已在场猫头鹰可赶在盟友前协助
    elif name in ("牧师",HOLD):
        aim=chance(15,4,guidance=True) # 祝福术的同分布 d4，非对攻击施展神导
        if name=="牧师" and spell(name,lv,"Guiding Bolt",w,intervention=True):
            aim=max(aim,ac_hit+(advantage(ac_hit)-ac_hit)*attack_chance(16,pb(lv)+casting(name,lv)))
        if name=="牧师" and spell(name,lv,"Hold Person",w,intervention=True):
            aim=max(aim,ac_hit+(advantage(ac_hit)-ac_hit)*f)
    else:aim=ac_hit
    mod=4+aura(name,lv)
    save=chance(15,mod,guidance=True) if name in ("牧师",HOLD) else check(15,mod)
    init=neutral
    if spell(name,lv,"Enhance Ability",w,intervention=True):
        n=min(3,spell_level(name,lv)-1) if spell(name,lv,"Enhance Ability",w) else 1
        init=neutral+(advantage(neutral)-neutral)*n/3
    skill=chance(15,4,guidance=True) if name=="牧师" else neutral
    return (aim,save,init,skill)


def social(name,lv,w):
    can_guide=name=="牧师"
    def talk(dc,ready):
        return max(persuasion(name,lv,dc,guide=can_guide and ready),
                   persuasion(name,lv,dc,enhanced=True) if ready and spell(name,lv,"Enhance Ability",w,intervention=True) else F(0))
    p=talk(15,w!=WINDOWS[0])
    # 两个相隔的会面均可作短准备；不需要用两次有环施法才能成立的虚构资源。
    two=persuasion(name,lv,15,guide=can_guide)
    enhanced=spell(name,lv,"Enhance Ability",w)
    second=talk(15,True) if enhanced else two
    first=talk(15,True) if spell(name,lv,"Enhance Ability",w,intervention=True) else two
    court=1 if spell(name,lv,"Zone of Truth",w,intervention=True) else talk(18,True)
    oral=F(0)
    if spell(name,lv,"Tongues",w,intervention=True):
        oral=persuasion(name,lv,15,guide=can_guide)
        # 若巧言术由当日神圣干预取得，剩余的强化属性须来自实际准备。
        if enhanced:oral=max(oral,persuasion(name,lv,15,enhanced=True))
    return (p,first*second,court,oral)


def supplies(name,lv,w):
    survival=wis(name,lv)+(pb(lv) if name in ("游荡者","牧师") else 0)
    floor=10 if name=="游荡者" and lv>=7 else 1
    fetch=max(check(15,survival,floor),check(15,2))
    if name=="牧师":
        fetch=max(fetch,chance(15,survival,guidance=True))
    food=spell(name,lv,"Purify Food and Drink",w,intervention=True) or spell(name,lv,"Create Food and Water",w,intervention=True)
    water=spell(name,lv,"Create or Destroy Water",w,intervention=True) or spell(name,lv,"Create Food and Water",w,intervention=True)
    scroll=F(int(name in ("法师","牧师",HOLD)),2)
    mend=name=="法师" and (lv>=10 or w==WINDOWS[3]) or name=="牧师" and lv>=10
    patch=max(check(15,dex(name,lv)),check(15,2))
    repair=1 if mend else patch
    return (1 if food else (1+3*fetch)/4,int(water),scroll,repair)


def campaign(name,lv,w):
    p=persuasion(name,lv,15,guide=name=="牧师")
    sending=spell(name,lv,"Sending",w,intervention=True)
    circle=spell(name,lv,"Teleportation Circle",w)
    revive=spell(name,lv,"Raise Dead",w,intervention=True)
    # 两处分别只需最终达成一份证物及一份自愿授权。不同日、独立成果。
    if name=="游荡者":
        mod=dex(name,lv)+pb(lv)*(1+(lv>=6))
        key=advantage(check(20,mod,10 if lv>=7 else 1))
    elif name=="法师" and spell(name,lv,"Knock",w):key=1
    elif name in ("法师","牧师"):
        key=max(check(20,dex(name,lv)+pb(lv)),check(20,5))
    else:key=check(20,5)
    authorize=persuasion(name,lv,20,guide=name=="牧师")
    return (1 if sending else p,int(circle),int(revive),(key+authorize)/2)


def ground_pal(lv,fast):
    hit=attack_chance(16,4+pb(lv))
    fail=1-saving_throw(8+pb(lv)+cha(HOLD,lv),2)
    stop=fail if fast else max(1-(1-hit)**2,fail)
    targets=3 if lv>=9 else 2
    group_stop=max(targets*fail/3,F(0) if fast else 2*hit/3)
    repeat=fail/3 if fast else 1-(1-hit)**2
    return stop,group_stop,repeat


def pal_control(lv):
    a,b,d=tuple((x+y)/2 for x,y in zip(ground_pal(lv,False),ground_pal(lv,True)))
    fail=1-saving_throw(8+pb(lv)+cha(HOLD,lv),2)
    arrow=attack_chance(16,6)
    archers=(1-arrow)+arrow*fail*(3 if lv>=9 else 2)/3
    grip=(1-saving_throw(8+pb(lv)+4,2))**2
    return ((a+fail)/2,(b+archers)/2,grip/2,(d+F(1,2)+fail/4)/2)


def movement_field(name,lv,w):
    # C的一半换为指定乘员过危险水面的限时投送，使用该任务的实际预告状态。
    water=int(name==HOLD or spell(name,lv,"Dimension Door",w) or spell(name,lv,"Water Walk",w,intervention=True))
    if name in ("法师","游荡者"):
        b=batteries(Card(name,lv),w in WINDOWS[2:],False)
        old,actual=b[0]
        return ((old,(actual[0],actual[1],F(actual[2]+water,2),actual[3])),b[3])
    base_field=batteries(Card("法师",lv),False,False)[3][0]
    # 侦察与路线均可由在场普通向导承担。共同向导的修锁加值为+5。
    leader=check(15,dex(name,lv))
    if name==HOLD and w==WINDOWS[0]:leader=leader**2
    others=check(15,0)
    route=max(check(15,2),chance(15,wis(name,lv)+pb(lv),guidance=True) if name=="牧师" else check(15,wis(name,lv)))
    tool=check(15,5)
    if name=="牧师":
        tool=max(chance(15,5,guidance=True),chance(15,dex(name,lv)+pb(lv),guidance=w!=WINDOWS[0]))
    variants=[(leader,others,others,others)]
    if name=="牧师" and w!=WINDOWS[0]:
        from itertools import combinations
        mods=(2,0,0,0)
        for i in range(4):
            variants.append(tuple(chance(15,m,guidance=j==i) for j,m in enumerate(mods)))
        if spell(name,lv,"Enhance Ability",w,intervention=True):
            for chosen in combinations(range(4),min(4,spell_level(name,lv)-1)):
                variants.append(tuple(chance(15,m,adv=j in chosen) for j,m in enumerate(mods)))
    if name==HOLD:variants.append((F(1),others,others,others))
    def team(ps,needed):
        mass=[F(1)]
        for p in ps:
            new=[F(0)]*(len(mass)+1)
            for n,v in enumerate(mass):
                new[n]+=(1-p)*v
                new[n+1]+=p*v
            mass=new
        return sum(mass[needed:])
    field=(max(team(v,2) for v in variants),max(team(v,4) for v in variants),tool,route)
    return (((0,0,0,0),(int(name==HOLD),0,F(water,2),int(name==HOLD))),(base_field,field))


def panel(name,lv,w,control_rows):
    m,e=movement_field(name,lv,w)
    if name in ("法师","牧师"):
        cls="Wizard" if name=="法师" else "Cleric"
        intel=tuple(x.p for x in missions(cls,lv,SHEETS[0],w))
    elif name=="游荡者":intel=batteries(Card(name,lv),False,False)[2][1]
    else:intel=(max(check(15,2),check(15,-1+pb(lv))),0,0,max(check(20,2),check(20,-1+pb(lv))))
    if name==HOLD:cb=(0,F(9,40),0,F(1,4));cu=pal_control(lv)
    else:
        r=control_rows[name,lv]
        cb,cu=(tuple(F(r[k+s]) for s in "ABCD") for k in ("b","u"))
    p=check(15,2)
    return ((endurance(REF,lv),endurance(name,lv)),((0,0,0,0),rescue(name,lv,w)),(cb,cu),
            ((0,0,0,break_concentration(REF,lv)),counters(name,lv,w)),((F(1,2),)*4,support(name,lv,w)),m,
            (recon_baseline(lv),intel),((p,p*p,check(18,2),0),social(name,lv,w)),e,
            (((1+3*p)/4,0,0,p),supplies(name,lv,w)),
            ((p,0,0,(check(20,5)+check(20,2))/2),campaign(name,lv,w)))
