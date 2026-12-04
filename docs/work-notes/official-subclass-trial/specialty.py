"""同一能力存在多个触发条件时，使用具名任务的联合结果。"""
from trial import *
from extra_cases import EXTRA,extras
CASE_AXES={"elixir":(0,1,4,5),"sparewake":(1,),"healhit":(1,),"improvedjolt":(1,),
           "mapjump":(5,),"maprescue":(1,),"armorplan":(0,),"halfc":(0,4),"guardtarget":(2,),"transferlife":(0,),
           "ward-disruption":(2,3),"ward-copy":(1,),"portent":(0,4,6,7),"convfuture":(0,4,6,7),
           "prompt":(4,),"adv-own":(6,7,8),"insight-law":(6,7,8),"regen":(0,),
           "skill-reserve":(6,7,8),"inspiration-save":(4,),"skill-psychic":(6,7,8,10),
           "invocation-evasion":(0,),"mind-save":(0,),"dupe-help":(4,),"echo-avatar":(6,),
           "hunter-sense":(6,),"fey-transport":(5,),"dispelheal":(3,),"focusfree":(0,),
           "thief-item":(1,8),"temp-twilight":(0,1),"twilight-conditions":(1,4),
           "initiative-group":(4,),"redirect":(0,),"phase-walk":(5,8),
           "roll-save":(0,),"wait-reaction":(2,),"rescue-room":(1,), "skill-floor":(6,7,8),
           "sorrow-stop":(2,3),"sorrow-mantle":(0,),"sorrow-resist":(0,),"sorrow-read":(6,7)}
def case_axes(c):
    tags={tag for _,tag in c.rule("case")}
    return {axis for tag in tags for axis in CASE_AXES.get(tag,())}|{axis for axis,terms in EXTRA.items() if tags&terms}
def more(c,axis,values):
    vals=list(values);t=c.t-1
    def offer(i,p,name):
        if p>vals[i].p:vals[i]=R(p,name)
    specials={tag:name for name,tag in c.rule("case")}
    if "sorrow-mantle" in specials and axis==0:
        # The pre-positioned half has already used Surge; the surprise half
        # preserves the first unreduced attack before the Fighter's own turn.
        offer(0,(withstand(c,False).p+ONE)/2,specials["sorrow-mantle"])
        if c.ready:offer(2,(ONE+self_save(c,"wis",DC[t],"mental").p)/2,specials["sorrow-mantle"])
    if "sorrow-stop" in specials and axis==3:
        dc=8+c.prof+c.stat("wis");h=hit(c,c.prof+c.stat("dex")+2)[0]
        fail=1-check(dc,ENEMY[t])
        offer(3,any_hit(h*fail,c.attacks),specials["sorrow-stop"])
    if "elixir" in specials:
        size=2+(c.lv>=5)+(c.lv>=9)+(c.lv>=15);find=1-F(2,3)**size
        # Die faces 1 and 6 provide healing, or pay a slot before the event.
        if axis==1:
            missing=(12,35,55,90)[t]
            n=2+(c.lv>=9)+(c.lv>=15)
            elixir=sum(p*min(x,missing) for x,p in dice(n,8,c.prime))
            # One potion per separate patient; use the actual binomial count, never six ideal random potions.
            from math import comb
            low=2*c.prime
            avg_heal=sum(F(comb(size,j))*F(1,3)**j*F(2,3)**(size-j)*min(6*missing,j*elixir) for j in range(size+1))
            offer(3,avg_heal/(6*missing),specials["elixir"])
        if axis==4:
            ordinary=help_hit(c,False).p
            buff=sum(attack_chance(DC[t],DC[t]-11+j) for j in range(1,5))/4
            offer(0,ordinary+find*max(Z,buff-ordinary),specials["elixir"])
        if axis==5 and c.ready and c.lv>=15:
            d,_=fast_distance(c)
            offer(0,vals[0].p+find*max(Z,F(1,2)-vals[0].p),specials["elixir"])
    if "sparewake" in specials and axis==1:
        reach=15*2**sum(c.lv>=v for v in (5,11,17))
        dist=(10,30,30,60)[t];legs=((30,40),(40,60),(45,75),(60,90))[t]
        movement=fast_distance(c)[0]
        offer(0,(int(max(reach,5)>=dist)+F(sum(max(reach,movement)>=d for d in legs),2))/2,specials["sparewake"])
    if "healhit" in specials and axis==1:
        p=any_hit(hit(c,c.prof+c.prime)[0],max(2,c.attacks))
        offer(0,(p+F(1,2))/2,specials["healhit"])
    if "mapjump" in specials and axis==5:
        # Move half speed, jump to the far side of a holder 30 feet away; 50 feet total with normal speed.
        d=max(fast_distance(c)[0],c.speed//2+35);lo=(30,45,60,60)[t];hi=(45,60,80,100)[t]
        offer(0,(F(int(d>=lo)+int(d>=hi),2)+1)/2,specials["mapjump"])
    if "maprescue" in specials and axis==1:
        offer(1,ONE,specials["maprescue"])
    if "transferlife" in specials and axis==0:
        if c.ready:offer(0,(withstand(c,False).p+1)/2,specials["transferlife"])
    if "twilight-conditions" in specials and axis==1 and t==2:offer(2,ONE,specials["twilight-conditions"])
    if "dispelheal" in specials and axis==3:
        for i,rank in ((1,(1,3,5,7)[t]),(2,min(9,(1,3,5,7)[t]+2))):
            if c.rank and (c.base_access("Healing Word") or c.base_access("Cure Wounds")):
                offer(i,ONE if rank<=3 else check(10+rank,c.prime),specials["dispelheal"])
    if "portent" in specials or "convfuture" in specials:
        key="convfuture" if "convfuture" in specials else "portent"
        pool_count=1 if key=="convfuture" else 3 if c.lv>=14 else 2
        if axis==6 or axis==7:
            sk,ability,dc=("Perception","wis",(12,15,17,19)[t]) if axis==6 else ("Persuasion","cha",DC[t])
            sufficient=check(dc,c.mod(sk,ability));p=ONE if key=="convfuture" else any_hit(sufficient,pool_count)
            if axis==6:offer(0,vals[0].p+(1-vals[0].p)*p,specials[key])
            elif key=="convfuture":offer(0,ONE,specials[key])
        if axis==4:
            raw=F(1,2);p=ONE if key=="convfuture" else any_hit(raw,pool_count)
            offer(0,p+(1-p)*raw,specials[key])
    if "focusfree" in specials and axis==0:
        # Three checks against unrelated sources; only an actually running spell of the specified school benefits.
        p=vals[3].p
        offer(3,(ONE+p)/2,specials["focusfree"])
    return extras(c,axis,tuple(vals))
