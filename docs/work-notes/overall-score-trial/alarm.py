"""三名值守者必须同时达标。共同先攻骰与每轮唯一反应分别结算。"""
from functools import lru_cache
from itertools import product
from math import prod
from day_damage import payments


def signature(c):
    short=c.spec.short if hasattr(c,"spec") and c.lv>=3 else ""
    rule=c.rule if hasattr(c,"rule") else (lambda op: ())
    tags={v for _,v in rule("case")}
    terrain=tuple(v for _,v in rule("initiative"))
    if short=="Chronurgy" and c.ready and c.base_access("Gift of Alacrity"):
        terrain+=("1/gift",)
    may=c.intervention or c.base_access("Wish")=="秘奥"
    def rank(spell):
        return max((p[0] for p in payments(c,spell,c.rank,may)),default=0)
    return (c.t,c.ready,c.prof,c.stat("dex"),c.aura,30 if c.cls=="Paladin" and c.lv>=18 else 10,
            c.bi,max(0,c.genius),c.cls in ("Fighter","Artificer"),terrain,
            rank("Enhance Ability"),bool(rank("Bless")),bool(rank("Foresight")),
            short=="Peace",short=="Watchers",c.stat("cha"),c.lv>=10 and short=="Zealot",
            (3 if c.lv>=14 else 2) if "portent" in tags else 0,short=="Chronurgy",
            "convfuture" in tags,c.cls=="Sorcerer" and short=="Wild Magic" and c.lv>=6)


@lru_cache(None)
def initiative(person,spread,locked):
    t,ready,pb,dex,aura,radius,bi,genius,alert,terrain,enhance,bless,foresee,*_=person
    dist=(5,25,55) if spread else (5,8,9)
    strategies=[(False,0)]
    if ready and not locked and enhance:strategies.append((False,min(3,enhance-1)))
    if ready and foresee:strategies.append((True,1))
    if ready and "1/adv" in terrain:strategies.append((False,1))
    flats=tuple(pb if "3/pb" in terrain and d<=radius else 0 for d in dist)
    maps="3/d4" in terrain
    dance=bi if "3/bard" in terrain else 0
    def estimate(adv_count,gift=False):
        total=0.
        for enemy in range(1,21):
            for shared in range(1,dance+1) if dance else (0,):
                ps=[]
                for i,d in enumerate(dist):
                    bonus=flats[i]+(shared if d<=30 else 0)
                    dice=range(1,5) if maps else (0,)
                    gifts=range(1,9) if gift and i==0 else (0,)
                    ps.append(sum(init_win(enemy+3-2-bonus-extra-g,i<adv_count) for extra in dice for g in gifts)/(len(dice)*len(gifts)))
                chance=prod(ps)
                if alert:
                    self_map=range(1,5) if maps else (0,)
                    ours=sum(init_win(enemy+3-dex-pb-(shared if dance else 0)-v,False) for v in self_map)/len(self_map)
                    # Swap once with a willing ally, after seeing all initiative rolls.
                    chance+=ours*sum((1-ps[i])*prod(ps[j] for j in range(3) if j!=i) for i in range(3))
                total+=chance/(20*max(1,dance))
        return total
    outcomes=[estimate(n) for _,n in set(strategies)]
    if ready and "1/gift" in terrain:outcomes.append(estimate(0,True))
    return max(outcomes)


@lru_cache(None)
def init_win(threshold,edge):
    # Half of exact ties put this operator ahead, including independent ally tie-breaks.
    below=max(0,min(20,threshold-1))/20
    upto=max(0,min(20,threshold))/20
    return 1-(below**(1+edge)+upto**(1+edge))/2


@lru_cache(None)
def save_parts(dc,mod,edge,bless,bond,inspire,reaction):
    bonuses=[0]
    for sides in (4 if bless else 0,4 if bond else 0,inspire):
        if sides:bonuses=[a+b for a in bonuses for b in range(1,sides+1)]
    p=q=0.
    for v in bonuses:
        need=dc-mod-v
        fail=(min(20,max(0,need-1))/20)**(1+edge)
        p+=(1-fail)/len(bonuses)
        if reaction=="force":extra=fail
        elif reaction=="reroll":
            # Reroll one d20. Keep the result even if it fails.
            extra=fail*(1-min(20,max(0,need-1))/20)
        else:
            faces=range(1,5) if reaction=="d4" else (reaction,)
            extra=sum(fail-(min(20,max(0,need-b-1))/20)**(1+edge) for b in faces)/len(faces)
        q+=extra/len(bonuses)
    return p,q


@lru_cache(None)
def saves(person,spread,locked,single=False):
    t,ready,pb,dex,aura,radius,bi,genius,alert,terrain,enhance,bless,foresee,peace,watch,cha,zeal,port,chrono,force,bend=person
    dist=(5,25,55) if spread else (5,8,9)
    actions=int(ready)+int(not locked);dc=(12,15,17,19)[t-1]
    best=0.
    for use_bless,use_bond,use_will,use_foresight in product((False,True),repeat=4):
        if use_bless and (not bless or locked) or use_bond and not peace or use_will and not watch or use_foresight and not (foresee and ready):continue
        if sum((use_bless,use_bond,use_will,use_foresight))>actions or use_bless and use_foresight:continue
        parts=[]
        for j,d in enumerate(dist):
            mod=2+(aura if d<=radius else 0)
            edge=(use_will and j<max(1,cha) and (ready or d<=30)) or (use_foresight and j==0) or zeal
            reactions=[0]
            if genius and d<=30:reactions.append(genius)
            if force and d<=60:reactions.append("force")
            elif chrono and d<=30:reactions.append("reroll")
            if bend and d<=60:reactions.append("d4")
            inspiring=bi if bi and j<1+int(ready) else 0
            # Bond and Bless can be distributed to the group before they disperse.
            bonded=use_bond and j<pb and (not spread or j<2 or pb>=3)
            blessed=use_bless and (ready or d<=30)
            variants=[save_parts(dc,mod,bool(edge),blessed,bonded,inspiring,re) for re in reactions]
            parts.append(max(variants,key=lambda pair:pair[1]))
        def all_pass(fixed):
            x=[(1.,0.) if i in fixed else part for i,part in enumerate(parts)]
            return prod(p for p,q in x)+sum(q*prod(x[j][0] for j in range(3) if j!=i) for i,(p,q) in enumerate(x))
        if single:
            # One signalled operator, chosen uniformly. An after-failure reaction can
            # change this one D20 test; pre-rolled Portent must be committed before it.
            value=0.
            for i,(p,q) in enumerate(parts):
                guarantee=max(0,min(20,21-(dc-2-(aura if dist[i]<=radius else 0))))/20
                supplied=1-(1-guarantee)**port
                value+=(supplied+(1-supplied)*(p+q))/3
        elif port:
            from math import comb
            # Only dice that guarantee even the unbuffed +2 save are promised in advance.
            high=max(0,min(20,21-(dc-2)))/20;order=sorted(range(3),key=lambda i:parts[i][0])
            value=sum(comb(port,k)*high**k*(1-high)**(port-k)*all_pass(order[:k]) for k in range(port+1))
        else:value=all_pass(())
        best=max(best,value)
    return best


def passive_signature(person,allow_swap=True):
    """Retain the standing aura, issued maps and the actual Alert swap if the job permits it."""
    t,ready,pb,dex,aura,radius,bi,genius,alert,terrain,*_=person
    tags=tuple(v for v in terrain if v in ("3/pb","3/d4"))
    return (t,False,pb,dex,aura,radius,0,0,alert and allow_swap,tags,0,False,False,False,False,0,False,0,False,False,False)
