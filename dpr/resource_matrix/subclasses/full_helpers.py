"""Legal-turn transformations shared by the four full-caster subclass families."""
from dataclasses import replace
from functools import lru_cache

from ..model import Access, Route, attack, budget, cantrip, dice, primary, proficiency, read
from ..spells import NAMES


def own(route):
    """Only the character's own spells, class actions, and ordinary weapons."""
    return not (route.access.gear or route.access.allies or route.portable_area
                or route.loadout in ("形态", "独立物品"))


def ability(level):
    return primary(level), primary(level) + proficiency(level), 8 + primary(level) + proficiency(level)


def bard_die(level):
    return 6 + 2 * sum(level >= threshold for threshold in (5, 10, 15))


def rounds(lane):
    return 3 if lane.endswith("sustained") else 1


def count(lane):
    if lane.endswith("aoe"):
        return 2 if lane.startswith("close") else 3
    return 1


def can_spend(route, label, turns, note, *, spend=0, special=0, **kwargs):
    return route.variant(name=route.name+"／"+label, turns=turns, ledger=route.ledger+" "+note,
                         access=replace(route.access, spend=max(spend,route.access.spend),
                                        special=max(special,route.access.special)), **kwargs)


def first_event(row, condition, change):
    """Change one roll rather than every ray in a counted attack event."""
    result=[]
    for index,e in enumerate(row):
        if not condition(e):
            result.append(e)
            continue
        if e.get("count",1)>1:
            result.extend([change(dict(e,count=1)),dict(e,count=e["count"]-1)])
        else:
            result.append(change(e))
        return result+row[index+1:]
    return list(row)


def player_attack(e):
    return e["kind"]=="attack" and not e.get("pet")


def weapon(e):
    return player_attack(e) and e.get("weapon") in ("main","off","unarmed")


def ba_free(route, i):
    """Cold cast, subsequent turns, and own gear have different bonus-action costs."""
    if not own(route):
        return False
    # The historical weapon-cantrip melee plan starts with bonus-action Shillelagh.
    if i==0 and ("橡棍" in route.name or "火焰刀" in route.name):
        return False
    if i==0 and ("月火术" in route.name or "闪电环" in route.name):
        return False
    if "虚空爆发" in route.name:
        return False
    if i==0 and "八环微元素插件" in route.name:
        return False
    if "活化物体" in route.name or "灾厄之刃" in route.name:
        return False
    if i>0 and any(s in route.name for s in ("毕格比","魔手","光之泉","月光泉")):
        return False
    return True


def attach(base, label, event, note, *, limit=3, spend=0, special=0, bonus=False,
           max_reach=None, condition=None):
    """Append a separately paid effect to eligible turns of a single-target route."""
    out=[]
    for r in base:
        if not own(r) or (condition and not condition(r)):
            continue
        uses=limit
        turns=[]
        for i,src in enumerate(r.turns):
            row=list(src)
            if uses and (not bonus or ba_free(r,i)):
                row.append(event)
                uses-=1
            turns.append(row)
        if turns!=r.turns:
            reach=min(r.reach,max_reach) if max_reach else r.reach
            out.append(can_spend(r,label,turns,note,spend=spend,special=special,reach=reach))
    return out


def fallback(level, near=False):
    mod,bonus,_=ability(level)
    return attack(dice(1,8)+dice(cantrip(level)-1,6),mod,bonus,
                  weapon="main",cantrip=True)


@lru_cache(None)
def spell_names(cls,name,source,level):
    data=read("class/class-"+cls.lower()+".json")
    sub=next(s for s in data['subclass'] if s['name']==name and s['source']==source and '_copy' not in s)
    result=set()
    def collect(values):
        if isinstance(values,str):
            result.add(values.split('|')[0].split('#')[0].lower())
        elif isinstance(values,list):
            for v in values:collect(v)
        elif isinstance(values,dict) and not ("choose" in values or "all" in values):
            for v in values.values():collect(v)
    for group in sub.get("additionalSpells",[]):
        for key in ("prepared","known","innate"):
            for lv,values in group.get(key,{}).items():
                if lv.isdigit() and level>=int(lv):
                    collect(values)
    return frozenset(result)


def expanded(spec, level, lane, extra=()):
    from .shared import expanded_spells
    from ..model import spell_data
    names=spell_names(spec.cls,spec.name,spec.source,level)
    available={name for name in spell_data() if name.lower() in names}|set(extra)
    return expanded_spells(spec.cls,level,lane,available) if available else []


def spell_matches(route, names):
    """Match the main printed spell, excluding later spells in a composite route."""
    return any(route.name.startswith((s, NAMES.get(s,s))) for s in names)


def extra_value(route,label,addition,note,*,spend=0,only_first_turn=False):
    """Add dice/flat amount once to the damage roll of the spell being cast.

    A shared area damage roll applies to all its victims. Multiple attack rolls
    (rays) only get the bonus on the first candidate roll, not on every beam.
    """
    adddice,flat=addition
    def change(e):
        return dict(e,dice=e.get("dice",[])+adddice,flat=e.get("flat",0)+flat)
    turns=[first_event(t, lambda e:not e.get("pet") and not e.get("cantrip"),change)
           if not i or not only_first_turn else list(t) for i,t in enumerate(route.turns)]
    return can_spend(route,label,turns,note,spend=spend)


def circle_ongoing(cls,level,lane,name,rank0,reach,make,*,concentration=True):
    """Explicit slot-priced area/ongoing spell absent from the common blaster list."""
    if lane.startswith("close")!=(reach<=15):
        return []
    out=[]
    for spend in (0,1):
        pool=budget(cls,level,rounds(lane)==3 or not spend)
        if not pool or pool[0]<rank0:
            continue
        e=make(pool[0])
        seq=[[e]]
        if rounds(lane)==3:seq+=[[e,fallback(level)],[e,fallback(level)]]
        out.append(Route(name+f"（{pool[0]}环）",seq,Access(spend),reach,
                         "首轮动作启动；目标留在区域内每轮一次；以后两轮可用克敌先击。","施法",conc=concentration))
    return out
