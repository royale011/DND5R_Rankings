"""Route construction shared by the five martial-family registries."""
from dataclasses import replace

from ..model import Access, Route, attack, dice, primary, proficiency, repeated


def key_route(route):
    return route.loadout in {"弓", "弩", "双持", "投掷", "长柄/重武器", "匕首／徒手", "短弓", "刺剑", "轻弩／短弓", "基本武器"}


def variant(route, name, turns, *, spend=None, setup=False, reach=None, note="", **kw):
    access = replace(route.access,
                     spend=route.access.spend if spend is None else max(route.access.spend, int(spend)),
                     special=max(route.access.special, int(setup)))
    return route.variant(name=name+"／"+route.name, turns=turns, access=access,
                         reach=route.reach if reach is None else reach,
                         ledger=(note+" "+route.ledger).strip(), **kw)


def transform(base, name, fn, *, accepts=key_route, **kwargs):
    result = []
    for route in base:
        if not accepts(route):
            continue
        turns = [fn(list(turn), i, route) for i,turn in enumerate(route.turns)]
        if turns != route.turns:
            result.append(variant(route, name, turns, **kwargs))
    return result


def attacks(turn, fn):
    return [fn(e) if e.get("weapon") and e["kind"]=="attack" and not e.get("pet") else e for e in turn]


def with_rider(event, **fields):
    old=event.get("onceBonus", [])
    return dict(event,onceBonus=[*(old if isinstance(old,list) else [old]),fields])


def one_rider(base, name, pool, *, flat=0, crit=True, eligible=None, accepts=key_route,
              rounds=3, **opts):
    def edit(turn,i,r):
        if i>=rounds:
            return turn
        return attacks(turn,lambda e:with_rider(e,key=name,dice=pool,flat=flat,crit=crit,**opts)
                       if eligible is None or eligible(e) else e)
    return transform(base,name,edit,accepts=accepts)


def without_ba(turn, i, route, level, cls):
    """Remove the additional attack actually bought by this rotation's bonus action."""
    if any(e.get("actionEconomy")=="bonus" for e in turn):
        return [e for e in turn if e.get("actionEconomy")!="bonus"]
    if any(e.get("lightAttack")=="nick" for e in turn):
        return turn  # a labeled Nick already belongs to the main action
    if route.loadout=="双持" and sum(e.get("weapon")=="off" for e in turn)>1:
        return turn[:-1]
    if route.loadout=="长柄/重武器" and turn and (turn[-1].get("whenCrit")
            or turn[-1].get("dice",[[]])[0][1]==4):
        return turn[:-1]
    if route.loadout=="匕首／徒手":
        if any(e.get("weapon")=="unarmed" for e in turn):
            return [e for e in turn if e.get("weapon")!="unarmed"]
        if level>=12 and len(turn)>2+int(level>=5):
            return turn[:-1]
    return turn


def actual_extra_attack(turn,action,flat=0,**conditions):
    """A separate BA/reaction with the held weapon does not earn Attack-action GWM."""
    lead=next((e for e in turn if e.get("weapon")=="main" and e.get("actionEconomy")!="bonus" and not e.get("cantrip")),None)
    if lead is None:return None
    out=dict(lead,count=1,actionEconomy=action,gwmBonus=0,
             flat=lead["flat"]-lead.get("gwmBonus",0)+flat,**conditions)
    for once in ("whenCrit","first","onceBonus","lightAttack","hewDice","noAdv"):
        out.pop(once,None)
    return out


def reach_for(route, maximum):
    return min(route.reach, maximum)


def route(name, turns, reach, note, *, spend=False, setup=False, occupied=1, kit="子职", conc=False, gear=0):
    return Route(name,turns,Access(spend=int(spend),gear=gear,special=int(setup)),reach,note,kit,
                 occupied=occupied,conc=conc)


def weapon(level, sides=8, *, count=1, ability=None, **kw):
    mod=primary(level) if ability is None else ability
    return attack(dice(1,sides),mod,proficiency(level)+mod,weapon="main",count=count,**kw)


def partyless_only(r):
    return key_route(r) and r.access==Access()


def aoe_targets(lane):
    return 2 if lane.startswith("close") else 3


def mface(level):
    return 6+2*sum(level>=n for n in (5,11,17))
