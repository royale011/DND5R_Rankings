"""Exact creation inputs and source-constrained origin choices. Ordering is STR DEX CON INT WIS CHA."""
from __future__ import annotations

from functools import lru_cache
from itertools import permutations

from .atoms import ATTR

POINTS={8:0,9:1,10:2,11:3,12:4,13:5,14:7,15:9}
STANDARD=(15,14,13,12,10,8)
BOOSTS=tuple(sorted(set(permutations((2,1,0,0,0,0)))|set(permutations((1,1,1,0,0,0)))))

def validate_allocation(method,assigned,*,rolls=None):
    assigned=tuple(assigned)
    if len(assigned)!=6 or any(type(i) is not int for i in assigned):
        raise ValueError("supply six integer scores in STR DEX CON INT WIS CHA order")
    result={"method":method,"assigned":assigned,"layer":"choice","unit":"ability score","owner":"actor"}
    if method=="point_cost":
        if any(x not in POINTS for x in assigned):raise ValueError("point buy scores run from 8 through 15")
        cost=sum(POINTS[x] for x in assigned)
        if cost>27:raise ValueError("point buy exceeds 27")
        result.update(spent=cost,unspent=27-cost)
    elif method=="standard_array":
        if sorted(assigned)!=sorted(STANDARD):raise ValueError("standard array must allocate its six printed values")
    elif method=="random_generation":
        if rolls is None:raise ValueError("six witnessed d6 pools required")
        rolls=tuple(tuple(r) for r in rolls)
        if len(rolls)!=6 or any(len(r)!=4 or any(type(v) is not int or not 1<=v<=6 for v in r) for r in rolls):
            raise ValueError("expected six pools of four d6")
        if sorted(sum(sorted(row)[1:]) for row in rolls)!=sorted(assigned):raise ValueError("assigned scores differ from the witnessed rolls")
        result["rolls"]=rolls
    else:raise KeyError(method)
    return result

def origin_scores(assigned,boost,allowed=ATTR):
    """2024 PHB background branch. A legacy species bonus and this branch cannot stack."""
    assigned=tuple(assigned);boost=tuple(boost)
    if len(assigned)!=6 or any(type(v) is not int for v in assigned):raise ValueError("invalid base allocation")
    if boost not in BOOSTS or any(b and a not in allowed for a,b in zip(ATTR,boost)):
        raise ValueError("illegal background ability distribution")
    return tuple(min(20,v+b) for v,b in zip(assigned,boost))

@lru_cache(None)
def initial_options(summed):
    # The previous fixed sheets explicitly document 27 spent and three origin
    # points, but often do not identify one particular legal decomposition.
    found=[]
    for boost in BOOSTS:
        xs=tuple(v-b for v,b in zip(summed,boost))
        if any(v not in POINTS for v in xs) or sum(POINTS[v] for v in xs)!=27:continue
        if origin_scores(xs,boost)!=tuple(summed):continue
        found.append({"point_buy":xs,"origin_boost":boost})
    return found

@lru_cache(None)
def fixed_inputs(cls,mode,presence,short):
    from cards import STATS
    from physiology import SHEETS,SIDEKICKS,side_template
    if cls in SIDEKICKS:
        from types import SimpleNamespace
        m=side_template(SimpleNamespace(cls=cls,mode=mode))
        return {"method":"sidekick_creature","monster":m["name"],"source":m["source"],"point_buy":False}
    if cls not in STATS and cls not in SHEETS:return {"method":"unspecified"}
    if cls in STATS:
        x=list(STATS[cls][0])
        if cls=="Fighter" and short in ("Psi Warrior","Arcane Archer","Eldritch Knight"):x[3],x[4]=x[4],x[3]
        src="docs/work-notes/base-class-trial/cards.py#STATS"
    else:
        x=list(SHEETS[cls][0]);src="docs/work-notes/published-coverage/physiology.py#SHEETS"
        if cls=="Gunslinger" and "兼修智力" in mode:x=[8,17,14,16,10,8]
        if cls=="Champion" and mode=="弓射":x[0],x[1]=x[1],x[0]
        if cls=="Blood Hunter" and "wis" in mode:x[3],x[4]=x[4],x[3]
        if cls=="Warlord" and presence:
            from warlord_pack import ability
            i=ATTR.index(ability(presence));x[i],x[5]=x[5],x[i];src="docs/work-notes/published-coverage/warlord_pack.py#score_array"
    legal=initial_options(tuple(x))
    if not legal:raise ValueError(("published point buy has no legal decomposition",cls,mode,x))
    return {"method":"point_cost","choices":legal,"provenance":src,
            "observation":"unique decomposition" if len(legal)==1 else "observationally compatible alternatives; no selection frequencies"}

@lru_cache(None)
def fixed_advancement(cls,lv,mode,short,presence,feat,purchase):
    """Source-declared ASI decisions and capstones have different causal roles."""
    from cards import STATS,MAIN
    from physiology import SHEETS,features,scores,casting_stat,attack_stat,SIDEKICKS
    from types import SimpleNamespace
    from warlord_pack import ability as lead_stat
    out=[]
    if cls in STATS:
        for level,points in STATS[cls][1].items():
            if level>lv:continue
            if level==20:
                # This is a granted capstone; never offer its four points for independent reallocation.
                out.append({"level":level,"layer":"rule","rule":"granted capstone","by_ability":[ATTR[i] for i in points]})
                continue
            if purchase=="Tactical Combatant" and level==4:
                picks=[1];how="paid Drops feat"
            elif feat:
                # The old role can record feat ownership without recording its exact
                # acquisition level in this packet. Keep that uncertainty.
                out.append({"level":level,"layer":"choice","printed_baseline":[ATTR[i] for i in points],
                            "condition":"replace by the actual named feat at its achieved acquisition level"})
                continue
            else:picks=list(points);how="half-feat or epic boon" if len(points)==1 else "ASI"
            if cls=="Fighter" and short in ("Psi Warrior","Arcane Archer","Eldritch Knight"):picks=[{3:4,4:3}.get(i,i) for i in picks]
            out.append({"level":level,"layer":"choice","choice":how,"by_ability":[ATTR[i] for i in picks]})
        return out
    if cls not in SHEETS and cls not in SIDEKICKS:return out
    sheet=SimpleNamespace(cls=cls,lv=lv,mode=mode)
    main=casting_stat(sheet);arm=attack_stat(sheet)
    if cls=="Warlord" and presence:
        main=lead_stat(presence);priority=tuple(dict.fromkeys(("dex",main,"con","wis")));base=[*SHEETS[cls][0]];idx=ATTR.index(main);base[idx],base[5]=base[5],base[idx]
    else:
        priority=tuple(dict.fromkeys(([main,arm] if cls in ('Psion','Mystic','Magus','Tamer','Apothecary','Kindred','Scholar','Spellcaster Sidekick') else [arm,main])+['con','wis','dex']))
        base=list(scores(cls,1,mode,0))
    gates=sorted({g for g,n in features(cls) if g<=lv and n in ("Ability Score Improvement","Epic Boon","Virtue")})
    for g in gates:
        if cls=="Warlord" and presence and feat and g==4:
            picks=[main if feat=="Helping Hand" else "dex"];cap=20;how="digital pack feat"
        elif feat:
            out.append({"level":g,"layer":"choice","priority":priority,"condition":"named feat and its actual acquisition gate displace the ordinary ASI"})
            continue
        else:
            number=1 if g==19 and cls in ('Blood Hunter','Illrigger','Mystic','Pugilist','Kindred','Monster Hunter','Gunslinger','Magus','Psion') else 2
            picks=[];cap=30 if number==1 else 20;how="epic boon" if number==1 else "ASI"
            for _ in range(number):
                nxt=next((a for a in priority if base[ATTR.index(a)]+picks.count(a)<cap),None)
                if nxt:picks.append(nxt)
        for a in picks:base[ATTR.index(a)]=min(cap,base[ATTR.index(a)]+1)
        out.append({"level":g,"layer":"choice","choice":how,"by_ability":picks})
    return out
