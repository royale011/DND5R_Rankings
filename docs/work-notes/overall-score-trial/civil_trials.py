"""一人持印的两道核验，以及须逐站签收的本地／远地接力。"""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from functools import lru_cache
from math import comb
from shared import *
from field_trials import career_cards
from gear import PRIMARY,weights,native_items
from mechanics import check
from recon_cards import WINDOWS


@lru_cache(None)
def checks(dc,mod,floor,edge,boost,fix):
    out=spare=0.
    for d in range(1,21):
        p=((d/20)**2-((d-1)/20)**2) if edge else .05
        values=range(1,boost+1) if boost else (0,)
        for v in values:
            diff=dc-mod-max(floor,d)-v;w=p/len(values)
            if diff<=0:out+=w
            elif fix=="force":spare+=w
            elif fix=="reroll":spare+=w*max(0,min(1,(21-(dc-mod-v))/20))
            elif isinstance(fix,tuple):spare+=w*max(0,min(1,(fix[0]+1-diff)/fix[0]))
            elif diff<=fix:spare+=w
    return out,spare


def seal_signature(c):
    short=getattr(getattr(c,"spec",None),"short","") if c.lv>=3 else ""
    dc=(12,15,17,19)[c.t-1];cha=c.mod("Deception","cha");dex=c.stat("dex")
    floor=10 if (short=="Eloquence" or c.cls=="Rogue" and c.lv>=7 and c.trained("Deception")) else 1
    fix=c.genius or 0
    if c.cls=="Fighter" and c.lv>=2:fix=(10,)
    if short=="Chronurgy":fix="force" if c.lv>=14 else "reroll"
    if c.cls=="Rogue" and c.lv==20:fix="force"
    high_dice=(3 if c.lv>=14 else 2) if short=="Diviner" else 0
    row=(dc,dex,cha,floor,fix,high_dice,short=="Assassin" and c.lv>=9 and c.window in WINDOWS[2:],bool(c.ready and c.access("Enhance Ability")),bool(c.ready and c.access("Foresight")))
    paid=getattr(c,"paid","")
    return (*row,paid,c.window==WINDOWS[-1]) if paid else row


@lru_cache(None)
def verified_signature(params,demand):
    if len(params)>9:
        from official_paid_choices import paid_seal
        return paid_seal(params,demand)
    dc,dex,cha,floor,fix,portents,studied,enhance,foresight=params
    # The handwriting check uses plain Dexterity and supplied writing materials.
    # A living clerk still checks the inconsistent testimony after a perfect copy.
    dc+=demand
    def run(first,second):
        a,x=(1.,0.) if studied else checks(dc,dex,1,first,0,fix)
        b,y=checks(dc,cha,floor,second,0,fix)
        if portents:
            # Pre-rolled high dice spent before each check. Count high enough to guarantee either.
            p=float(check(dc,min(dex,cha)));value=0.
            for n in range(portents+1):
                prob=comb(portents,n)*p**n*(1-p)**(portents-n)
                value+=prob*(1. if n>=2 else max(a,b) if n else a*b)
            return value
        return a*b+x*b+a*y
    if foresight:return run(True,True)
    if enhance:return max(run(True,False),run(False,True))
    return run(False,False)


def transport_signature(c):
    short=getattr(getattr(c,"spec",None),"short","") if c.lv>=3 else ""
    slots=sorted([i for i,n in enumerate(c.slots,1) for _ in range(n)],reverse=True)
    highest=slots[0] if slots else 0
    low=next((v for v in slots[1:] if v<=3),0)
    spells=("Teleport","Transport via Plants","Word of Recall","Dimension Door","Misty Step","Rescue","Longstrider","Expeditious Retreat","Haste","Wish")
    access=tuple(c.base_access(n) for n in spells)
    unlimited=c.cls in ("Rogue","Monk") and c.lv>=2
    import combat
    if combat.ROUTE_RULES:
        unlimited |= c.cls in ("Treasure Hunter","Expert Sidekick") and c.lv>=2 or c.cls=="Ranger (Revised)" and c.lv>=8
    natural=c.speed*(5 if unlimited else 3)
    helm="helm" in c.gear
    replicate=helm and "helm" in native_items(c.cls,c.lv,c.variant)
    free_steps=(max(1,c.stat("cha")) if short=="Archfey" and c.lv>=3 else
                max(1,c.stat("wis")) if short=="Fey Wanderer" and c.lv>=15 else
                16 if access[4]=="精通" else int(access[4] in ("子职免槽","招牌")))
    return (c.t,natural,c.speed,unlimited,short,c.lv,highest,low,access,helm,replicate,c.ready,
            c.greater,short=="Thief" and c.lv>=13,c.window,c.cls,len(c.known),free_steps)


@lru_cache(None)
def relay(params,route):
    t,normal,speed,dash,short,lv,hi,low,access,helm,replica,ready,greater,thief,window,cls,nknown,free_steps=params
    n=(2,3,5,8)[t-1];local=route<2;trees=route==3;shade=route==1
    distances=tuple(((55,70,80,90)[t-1] if i%2==0 else (110,130,150,170)[t-1]) for i in range(n))
    # A chosen swap is locked for the whole journey. Full-list casters can really replace more than one.
    spells={i for i,v in enumerate(access) if v and i<9}
    can_swap=3 if cls in ("Wizard","Cleric","Druid","Artificer") and window==WINDOWS[-1] else 1
    from itertools import combinations
    missing=sorted(i for i in spells if access[i]=="换备")
    fixed=spells-set(missing)
    # Limit to relevant routes before constructing fixed alternatives.
    relevant={3,4,5,6,7,8} if local else {0,1,2}
    missing=[i for i in missing if i in relevant];fixed=fixed&relevant
    alternatives=[fixed|set(s) for s in combinations(missing,min(len(missing),can_swap,nknown))]
    uses_wish=access[9]=="秘奥" or greater

    def best_for(selected):
        @lru_cache(None)
        def step(i,charges,highest,spare,free,boost,misty,tired=False):
            if i>=n:return 0.
            choices=[0.];required=distances[i]
            def rest(c=charges,h=highest,l=spare,f=free,b=boost,m=misty):
                return 1+step(i+1,c,h,l,f,b,m)
            leg=(speed*(1+int(dash)) if tired else boost)
            # A bonus teleport replaces one bonus Dash on routes already using it.
            added_cost=speed if dash or boost==5*speed else 0
            if local and leg>=required:choices.append(rest())
            # Both printed Middle-earth stages have a single long corridor.
            # Spend the sole short-rest burst there and keep one action to sign.
            if local and cls=="Champion" and n<=3 and i==1 and leg<required<=leg+speed:
                import combat
                if combat.ROUTE_RULES:choices.append(rest())
            if local:
                # Normal movement can accompany a bonus teleport; a main spell leaves
                # a second action for the stamp. Haste lasts at most ten turns.
                ranks=[]
                if 3 in selected and not tired:ranks.append(4)
                if 5 in selected and leg+120-added_cost>=required:ranks.append(5)
                if 4 in selected and leg+30-added_cost>=required:ranks.append(2)
                if misty and leg+30-added_cost>=required:choices.append(rest(m=misty-1))
                if 8 in selected and not tired:
                    length=min(n-i,5)
                    for h,l in ((0,spare),(highest,0)):
                        if (h==0 and highest>=3 or l==0 and spare>=3) and max(distances[i:i+length])<=6*speed:
                            choices.append(length+step(i+length,charges,h,l,free,normal,misty,True))
                need=min(ranks,default=20)
            else:
                ranks=([7] if 0 in selected else [])+([6] if trees and 1 in selected else [])+([6] if i==n-1 and 2 in selected else [])
                need=min(ranks,default=20)
            if highest>=need:choices.append(rest(h=0))
            if spare>=need:choices.append(rest(l=0))
            if access[9] and highest>=9 and not tired:choices.append(rest(h=0))
            if free and not tired:choices.append(rest(f=False))
            if helm and not tired:
                loads=[(charges,highest,spare)]
                if replica and charges<3:
                    if highest:loads.append((min(3,charges+highest),0,spare))
                    if spare:loads.append((min(3,charges+spare),highest,0))
                for c,h,l in loads:
                    if not c:continue
                    used=rest(c-1,h,l)
                    choices.append((5*used+rest(c,h,l))/6 if thief else used)
            return max(choices)
        actual=[(normal,hi,low)]
        for idx,v in ((6,normal+(50 if dash else 30)),(7,5*speed)):
            if local and ready and idx in selected:
                if low:actual.append((v,hi,0))
                elif hi:actual.append((v,0,0))
        if local and cls=="Monk" and short=="Shadow" and lv>=6 and shade:actual.append((max(normal,3*speed+120),hi,low))
        if local and short=="World Tree" and lv>=14:actual.append((max(normal,3*speed+60),hi,low))
        return max(step(0,3 if helm else 0,h,l,uses_wish,v,free_steps) for v,h,l in actual)/n
    return max(best_for(selected) for selected in alternatives)


def one(key,levels=None,career_deck=None):
    data=[]
    for lv in (range(1,21) if levels is None else levels):
        t=tier(lv);total=[0.]*6
        for weight,cards in (career_deck or career_cards)(key,lv):
            sigs=[seal_signature(c) for c in cards]
            for i,dc in enumerate((0,3)):total[i]+=weight*max(verified_signature(s,dc) for s in sigs)
            for kit,w in zip(PRIMARY,weights(t)):
                if not w:continue
                signatures=[transport_signature(replace(c,stock=kit)) for c in cards]
                for i in range(4):total[2+i]+=weight*float(w)*max(relay(s,i) for s in signatures)
        for kind,p in zip(("普通验签","严格验签","明亮走廊","昏暗走廊","远地无树","远地配树"),total):
            data.append([key,lv,t,kind,p])
    return data


def build(workers=4):
    with ProcessPoolExecutor(workers) as pool:
        out=[r for group in pool.map(one,["Ref",*SUBJECTS],chunksize=2) for r in group]
    write("civil-levels.csv.gz","身份 等级 Tier 任务条件 整件达成".split(),out)
    print(len(out),"逐级验签与接力条件")


if __name__=="__main__":build()
