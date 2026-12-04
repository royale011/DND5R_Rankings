"""单战的两道门。元素自己行动，按伤害落到的每个目标结算；晨间施放不会持续至夜间。"""
from functools import lru_cache
from mechanics import AC,ENEMY,dice,compress,attack_chance,check,F,ONE
from day_damage import HP,OBJECTS
from dpr.resource_matrix.subclasses.artificer_elements import inventory

@lru_cache(None)
def strikes(kind,t,distant):
    ac=AC[t-1];adjacent=not distant
    bonus,n,face,flat={"气":(8,2,8,5),"水":(7,2,8,4),"火":(6,2,6,3),"土":(8,1 if distant else 2,6 if distant else 8,5)}[kind]
    h=attack_chance(ac,bonus);crit=F(1,20)
    return compress([(0,1-h),*((x,p*(h-crit)) for x,p in dice(n,face,flat)),*((x,p*crit) for x,p in dice(2*n,face,flat))])

@lru_cache(None)
def capped(t,attackers,distant):
    hp=HP[t-1];cnt=OBJECTS[t-1] if distant else 1
    events=[[] for _ in range(cnt)]
    for i,kind in enumerate(attackers):
        # Near door 5 ft; distant enemies 60 ft down the path, clustered within
        # ten feet of a common point. The fire elemental can reach aura distance
        # at 50 feet, but cannot enter their spaces or make a melee attack.
        if kind=="水" and distant:continue
        if kind=="火":
            for a in events:a.append(dice(1,10))
            if distant:continue
            events[0].append(dice(1,10))
        attacks=strikes(kind,t,distant)
        for j in range(2):events[(2*i+j)%cnt].append(attacks)
    def per(group):
        state={0:1.}
        for roll in group:
            new={}
            for d,p in state.items():
                for x,q in roll:
                    k=min(hp,d+x);new[k]=new.get(k,0.)+p*float(q)
            state=new
        return sum(d*p for d,p in state.items())
    return sum(per(group) for group in events)/(hp*cnt)


@lru_cache(None)
def assignments(t,bodies,owner_near,owner_far,rear_near,rear_far,cold):
    # Enumerate the distinct partitions; each body belongs to at most one door.
    opts=set()
    for mask in range(1<<len(bodies)):
        near=tuple(sorted(x for i,x in enumerate(bodies) if mask&(1<<i)))
        far=tuple(sorted(x for i,x in enumerate(bodies) if not mask&(1<<i)))
        opts.add((near,far))
    best=(-1.,"")
    for near,far in sorted(opts):
        nq,fq=capped(t,near,False),capped(t,far,True)
        pairs=[(max(rear_near,nq),fq),(nq,max(rear_far,fq))] if cold else [
            (max(owner_near,nq),max(rear_far,fq)),(max(rear_near,nq),max(owner_far,fq))]
        score=max((a+b)/2 for a,b in pairs)
        if score>best[0]:best=score,"近"+("".join(near) or "无")+"／远"+("".join(far) or "无")
    return best


def at_gates(c,near,far,rear_near,rear_far):
    # The neutral functional character sheet owns the brazier, and later the
    # censer. The official damage ecosystem also measures three other careers.
    choices=(("火",1.),)
    value=0.;examples=[]
    for vessel,p in choices:
        armor=getattr(getattr(c,"spec",None),"short","")=="Armorer"
        kinds=[k for k,_ in inventory(c.lv,vessel,armor)]
        if c.ready:
            q,note=assignments(c.t,tuple(kinds),near,far,rear_near,rear_far,False)
        else:
            # One real Utilize/Magic action now, no free Transmute-and-activate.
            estate=inventory(c.lv,vessel,armor)
            q,note=max(assignments(c.t,(g,),0,0,rear_near,rear_far,True) for g,way in estate if way!="转变")
        value+=p*q;examples.append(note)
    return value,"单战实际启用与分门："+ "、".join(dict.fromkeys(examples))
