"""One available teammate, one declared support action, one named focus target.

Turn masks contain the recipient's zero-based turns. 'guiding' and 'stun_next'
apply to the next attack only. 'stun_next' is a marginal view of the same paid
Stunning Strike as 'stun' and is not an additional teammate choice.
"""
from collections import Counter
from functools import lru_cache
from itertools import permutations
from re import search

from ..model import primary, proficiency, read


LEVEL = {"shining":5,"faerie":1,"entangle":1,"web":3,"wolf":3,"guiding":1,
         "blinding":9,"hold":3,"stun":5,"stun_next":5,"grave":3}
SAVE = {"faerie":"dex","entangle":"str","web":"dex","blinding":"con","hold":"wis","stun":"con"}
CONDITION = {"entangle":"restrained","web":"restrained","blinding":"blinded",
             "hold":"paralyzed","stun":"stunned"}
LR_USE = {"faerie":.20,"entangle":.40,"web":.40,"blinding":.50,"hold":.85,"stun":.80}
CASTERS={"Cleric","Bard","Druid","Ranger","Artificer","Sorcerer","Wizard","Warlock","Paladin"}
ALL=tuple(sorted(CASTERS|{"Barbarian","Fighter","Monk","Rogue"}))
MULTIPLIER={"scarce":.65, "rich":1.45, "base":1.0}


def support_mix(level,lane,target,variant="base"):
    """Composition conditional on a teammate prepared to invest the opportunity.

    Each of the 13 potential teammate chassis is given equal prior representation.
    A single chassis trades competing support methods against one another. Methods
    with no eligible chassis have zero mass. 'conventional' retains the ordinary
    ally projection; Haste and Holy Weapon keep their own legal thresholds there.
    """
    if not 1<=level<=20:raise ValueError("character level must be 1–20")
    multiple=lane.endswith("aoe")
    key_target=lane.endswith("burst")
    multiplier=MULTIPLIER.get(variant,1.0)
    result=Counter()
    for cls in ALL:
        weights={}
        if cls in ("Bard","Druid","Artificer"):
            weights["faerie"]=.35 if multiple else .20 if key_target else .15
        if cls in ("Druid","Ranger"):
            weights["entangle"]=(.35 if multiple else .20 if key_target else .15)*(.7 if cls=="Ranger" else 1)
        if (cls in ("Wizard","Sorcerer") and level>=3 or cls=="Artificer" and level>=5):
            weights["web"]=.42 if multiple else .21 if key_target else .16
        if cls=="Cleric" or (cls=="Druid" and level>=3) or (cls=="Artificer" and level>=3):
            # Cleric list; Stars Druid / Cartographer are subclass-only entries.
            weights["guiding"]=(.24 if not multiple else .10)*(1 if cls=="Cleric" else .12)
        if cls=="Paladin" and level>=5:
            weights["shining"]=.50 if key_target else .25 if not multiple else .16
            if level>=9:weights["blinding"]=.24 if key_target else .12
        if cls=="Barbarian" and level>=3:
            # Conditional choices of subclass (.12) and Wolf for this Rage (.60).
            weights["wolf"]=.12*.60
        if cls=="Monk" and level>=5:
            weights["stun"]=.54 if key_target else .28 if not multiple else .18
        has_hold=(cls in ("Bard","Sorcerer","Warlock","Wizard") or
                  cls in ("Druid","Cleric") and level<9)
        if has_hold and level>=3:
            # The 9+ curve represents a provider with Hold Monster. A generic
            # Druid/Cleric is not presumed able to paralyze a dragon with Hold Person.
            weights["hold"]=(.24 if key_target else .12 if not multiple else .16)
            if level<9:weights["hold"]*=.7
        if cls=="Cleric" and level>=3:
            # A Grave cleric using Channel Divinity for ally saves rather than
            # cashing out the optional after-hit damage. PHB-only tables can set zero.
            weights["grave"]=.08*(.50 if multiple else .22)
        # Reserve finite probability for a different support, even where several
        # legal spells compete. Rich-supply sensitivity changes allocation, not DC.
        weights={method:value*multiplier for method,value in weights.items()}
        total=sum(weights.values())
        if total>.90:
            weights={m:v*.90/total for m,v in weights.items()}
        result.update(weights)
        result["conventional"]+=1-sum(weights.values())
    return {method:mass/len(ALL) for method,mass in result.items()}


def clamp(value):
    return min(1.,max(0.,value))


@lru_cache(maxsize=64)
def cr_records(cr):
    def rating(m):
        value=m.get("cr","?")
        return str(value.get("cr","?") if isinstance(value,dict) else value)
    return tuple(m for m in read("bestiary/bestiary-xmm.json")["monster"]
                 if m.get("source")=="XMM" and rating(m)==cr)


def properties(monster):
    kind=monster.get("type","")
    if isinstance(kind,dict):kind=kind.get("type","")
    immune=tuple(sorted(v for v in monster.get("conditionImmune",()) if isinstance(v,str)))
    traits=monster.get("trait",())
    magic=any("magic resistance" in x.get("name","").lower() for x in traits)
    lr=next((x.get("name","") for x in traits if x.get("name","").startswith("Legendary Resistance")),"")
    n=search(r"(\d+)\s*/\s*Day",lr)
    athletic=monster.get("skill",{}).get("athletics")
    if athletic is None:athletic=(monster.get("str",10)-10)//2
    return kind=="humanoid",immune,magic,int(n.group(1)) if n else int(bool(lr)),int(athletic)


@lru_cache(maxsize=80)
def population(cr):
    entries=cr_records(cr)
    if not entries:return ()
    counts=Counter(properties(m) for m in entries)
    return tuple((v/len(entries),k) for k,v in counts.items())


def target_population(target):
    cr=str(target.get("cr","?"))
    if "conditionImmune" in target or "type" in target:
        found=((1.,properties(target)),)
    elif target.get("name"):
        named=next((m for m in cr_records(cr) if m["name"]==target["name"]),None)
        found=((1.,properties(named)),) if named else population(cr)
    else:found=population(cr)
    if not found:
        found=((1.,(True,(),False,0,int(target.get("athletics",target.get("saves",{}).get("str",0))))),)
    # A concrete encounter may have spent legendary resistances already. This
    # override concerns the control gate only; the subsequent damaging spell
    # has a distinct save and cannot inherit a waiver of further resistances.
    return tuple((p,(target.get("humanoid",person),conditions,target.get("magicResistance",magic),
                     int(target.get("lr",lr)),int(target.get("athletics",athletic))))
                 for p,(person,conditions,magic,lr,athletic) in found)


def concentration(level):
    # 50% of encounter intervals feature one DC10 check. Model CON +2; at
    # levels 9/17 one advancement improves the provider's assumed save by one.
    con=2+int(level>=9)+int(level>=17)
    return 1-.5*(1-clamp((21+con-10)/20))


def roles_for(method):
    return tuple(permutations("PDAOB")) if method in ("guiding","stun_next") else tuple(permutations("PDA"))


@lru_cache(maxsize=32768)
def _timeline(method,level,h,fail,escape,lr,immune,mr,eligible):
    """Enumerate correlated event histories. P provider, D dealer, A adversary.

    O/B are the two other allies and each has a 50% chance to consume a
    next-attack token on its turn. State is status, LR remaining, turn mask.
    """
    if not eligible or method!="stun" and method!="stun_next" and immune:
        return ((1.,()),)
    stun=method in ("stun","stun_next")
    procedure="stun" if stun else method
    fail=fail**2 if mr and not stun else fail
    retain=concentration(level)
    hit_any=1-(1-h)**(2 if method in ("shining","blinding") or stun else 1)
    results=Counter()
    orders=roles_for(method)
    for order in orders:
        states={("ready",lr,0):1.}
        for turn in range(3):
            for who in order:
                following=Counter()
                for (status,left,mask),pr in states.items():
                    def emit(s,p=1.,res=None,marked=mask):
                        if p:following[s,left if res is None else res,marked]+=pr*p
                    def saves(on_fail,on_success):
                        use=LR_USE.get(procedure,0.) if left else 0.
                        emit(on_success,1-fail)
                        emit(on_fail,fail*(1-use))
                        emit(on_success,fail*use,left-1 if left else 0)
                    if who=="D":
                        hard=status in ("marked","bound","blind","held","stunned","wolf","grave")
                        token=status=="token"
                        active=(token if method in ("guiding","stun_next") else hard)
                        emit("ended" if token else status,marked=mask|(1<<turn) if active else mask)
                    elif who in ("O","B"):
                        if status=="token":
                            emit("ended",.5);emit("token",.5)
                        else:emit(status)
                    elif who=="A":
                        if status=="web":saves("web_new","web_miss")
                        elif status=="bound":
                            emit("ended",.5*escape);emit(status,1-.5*escape)
                        elif status=="web_bound":
                            emit("web_miss",.5*escape);emit(status,1-.5*escape)
                        elif status in ("blind","held"):
                            saves(status,"ended")
                        else:emit(status)
                    elif status=="ready":
                        if method in ("shining","blinding"):
                            # No slot spent on misses. A still-free BA may try next round.
                            emit("marked" if method=="shining" else "blind",hit_any)
                            emit("ready",1-hit_any)
                        elif method=="guiding":
                            emit("token",h);emit("ended",1-h)
                        elif method=="wolf":
                            emit("wolf",.75);emit("wolf_out",.25)
                        elif method=="grave":emit("grave")
                        elif stun:
                            # One focus point and one actual once/turn attempt is
                            # reserved. A successful save still yields its one token.
                            p=fail;use=LR_USE["stun"] if left else 0.
                            emit("ended",1-hit_any)
                            emit("ended" if immune else "stunned",hit_any*p*(1-use))
                            emit("token",hit_any*(1-p))
                            emit("token",hit_any*p*use,left-1 if left else 0)
                        elif method=="web":emit("web")
                        else:
                            saves({"faerie":"marked","entangle":"bound","hold":"held"}[method],"ended")
                    elif status in ("stunned","token","grave"):
                        # Every designated dealer has had a turn before this
                        # provider's next turn completes; remove the expired token.
                        emit("ended")
                    elif status in ("wolf","wolf_out"):
                        position=.80 if status=="wolf" else .55
                        emit("wolf",position);emit("wolf_out",1-position)
                    else:emit(status)
                # A creature newly restrained by a start-of-turn web save can
                # spend its action escaping immediately, even before D in round 1.
                states=Counter()
                for (s,k,mask),pr in following.items():
                    if s=="web_new":
                        states["web",k,mask]+=pr*.5*escape*.45
                        states["ended",k,mask]+=pr*.5*escape*.55
                        states["web_bound",k,mask]+=pr*(1-.5*escape)
                    elif s=="web_miss":
                        # Once free, the enemy has a meaningful chance to leave
                        # the patch. Remaining inside can trigger the next save.
                        states["web",k,mask]+=pr*.45;states["ended",k,mask]+=pr*.55
                    else:states[s,k,mask]+=pr
                if who=="D" and method=="web":
                    # D's generic hard-state set does not include the web's
                    # persistent re-entry state; award only actual restraint.
                    fixed=Counter()
                    for (s,k,mask),pr in states.items():
                        fixed[s,k,mask|(1<<turn) if s=="web_bound" else mask]+=pr
                    states=fixed
            if turn<2 and method in ("faerie","entangle","web","shining","hold"):
                next_round=Counter()
                for (s,k,m),pr in states.items():
                    if s in ("marked","bound","web","web_bound","held"):
                        next_round[s,k,m]+=pr*retain;next_round["ended",k,m]+=pr*(1-retain)
                    else:next_round[s,k,m]+=pr
                states=next_round
        weight=1/len(orders)
        if method=="wolf" and level>=7:
            # Feral Instinct initiative advantage; equal unknown base initiative.
            # Max of two exchangeable ranks, with random tie breaking.
            weight*=2*(len(order)-order.index("P"))/(len(order)+1)
        for (_,_,mask),p in states.items():results[mask]+=p*weight
    return tuple((p,tuple(i for i in range(3) if mask&(1<<i))) for mask,p in sorted(results.items()))


def windows(method,level,lane,target):
    """Joint masks, including all ways a declared intervention fails to pay."""
    if method=="conventional":return ((1.,()),)
    if method not in LEVEL:raise ValueError(("unknown support method",method))
    if level<LEVEL[method]:return ((1.,()),)
    mod=primary(level);pb=proficiency(level);dc=8+pb+mod
    h=min(.95,max(.05,(21+mod+pb-target["ac"])/20))
    attr=SAVE.get(method,"con")
    f=clamp((dc-1-target["saves"].get(attr,0))/20)
    out=Counter()
    samples=target_population(target)
    if method in ("guiding","wolf","shining","grave"):
        samples=((1.,(True,(),False,0,0)),)
    for p,(humanoid,conditions,magic,lr,athletic) in samples:
        # Below level nine only Hold Person is available. At level nine the
        # source is a Bard/Sorcerer/Warlock/Wizard able to choose Hold Monster.
        eligible=method!="hold" or level>=9 or humanoid
        immune=CONDITION.get("stun" if method=="stun_next" else method,"") in conditions
        escape=clamp((21+athletic-dc)/20) if method in ("entangle","web") else 0.
        for chance,mask in _timeline(method,level,h,f,escape,lr,immune,magic,eligible):
            out[mask]+=p*chance
    scale=sum(out.values())
    if abs(scale-1)>1e-8:raise ValueError(("support probabilities",method,scale))
    return tuple((v/scale,k) for k,v in sorted(out.items()))
