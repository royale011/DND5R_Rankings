"""Class-spell access and explicit turn builders shared by four subclass families."""
from dataclasses import replace
from functools import lru_cache
from .shared import expanded_spells
from ..model import Access, Route, attack, auto, budget, cantrip, dice, primary, proficiency, read, save, spell_data


def rounds(lane):
    return 3 if lane.endswith("sustained") else 1


def victims(lane):
    if not lane.endswith("aoe"):
        return 1
    return 2 if lane.startswith("close") else 3


def ability(cls, level):
    return 3 if cls == "Paladin" else primary(level)


def prepare(route, name, turns, note, *, spend=None, warn=False, reach=None, **kw):
    """Keep any requirements already paid by the routine."""
    access = replace(route.access, spend=max(route.access.spend, int(bool(spend))),
                     special=max(route.access.special, int(warn)))
    return route.variant(name=f"{name}／{route.name}", turns=turns, access=access,
                         ledger=note + " " + route.ledger,
                         reach=route.reach if reach is None else reach, **kw)


def native_route(name, turns, reach, note, *, spend=0, warn=False, kit="施法", **kw):
    return Route(name, turns, Access(spend, special=int(warn)), reach, note, kit, **kw)


def repeat(effects, lane):
    return [list(effects) for _ in range(rounds(lane))]


def budgets(cls, level, lane):
    """Ordinary routes reserve a second fight. Sustainable spend does as well."""
    for spend in (0, 1):
        pool = budget(cls, level, lane.endswith("sustained") or not spend)
        if pool:
            yield spend, pool


def basic(cls, level, near):
    mod = primary(level)
    prof = proficiency(level)
    if cls == "Warlock":
        if not near:
            return attack(dice(1, 10), mod, mod + prof, count=cantrip(level), cantrip=True)
        return attack(dice(1, 8), mod, mod + prof, weapon="main",
                      count=1 + int(level >= 5) + int(level >= 12))
    if cls == "Paladin":
        if not near:
            return attack(dice(1, 6), 2, prof + 2, weapon="main", count=1 + int(level >= 5))
        return attack(dice(1, 8) + (dice(1, 8) if level >= 11 else []),
                      mod + 2, prof + mod, weapon="main", count=1 + int(level >= 5))
    if near:
        return attack(dice(1, 8) + dice(cantrip(level)-1, 8), mod, prof + mod,
                      weapon="main", cantrip=True)
    return attack(dice(cantrip(level), 10), 0, prof + mod, cantrip=True)


def no_bonus_spell(route):
    """These spell/weapon itineraries spend no bonus action, even on their first turn."""
    return (route.loadout in ("施法", "职业戏法", "魔能爆", "基本武器", "弓") and
            route.access.gear == route.access.allies == 0 and
            not any(w in route.name for w in ("脆弱", "诅咒", "魂灵环绕", "火焰刀", "物体", "灾厄",
                    "之手", "魔手", "Dragon's Breath", "仆从代喷", "癫狂", "橡棍", "／护臂", "（预警）")))


def single_roll_spell(route):
    """One fresh cast per selected round. Avoid ongoing ticks or mixed fallback spells."""
    return (route.loadout in ("职业戏法", "施法") and not route.access.gear and
            "·三轮自行维持" not in route.name and "·三轮" not in route.name.split("＋")[-1]
            and all(len(t) == 1 and not t[0].get("pet") for t in route.turns))


def magic_names(spec, level):
    """Extract actual published slot-gated grant lists, keeping exclusive selections separate."""
    return _magic_names(spec.cls, spec.name, spec.source, level)


@lru_cache(None)
def _magic_names(cls, name, source, level):
    if level < 3:
        return ()
    file = "deathknight" if name == "Oath of the Ebon Blade" else cls.lower()
    options = [s for s in read(f"class/class-{file}.json")["subclass"]
               if s["source"] == source and s["name"] == name and s.get("additionalSpells")]
    if not options:
        return ()
    sc = next((s for s in options if s["classSource"] in ("XPHB","EFA")), options[0])
    names = {nm.lower(): nm for nm in spell_data()}
    groups = []
    max_slot = max(budget(cls, level, False), default=0)
    for block in sc["additionalSpells"]:
        seen = set()
        for field in ("prepared","expanded","known"):
            for gate, entries in block.get(field, {}).items():
                required = int(gate.lstrip("s")) if gate.lstrip("s").isdigit() else 0
                if required > (max_slot if gate.startswith("s") else level) or not isinstance(entries, list):
                    continue
                for entry in entries:
                    if isinstance(entry, str):
                        label = entry.split("|")[0].split("#")[0].lower()
                        seen.add(names.get(label, label.title()))
                    elif cls == "Sorcerer" and name == "Divine Soul":
                        seen.update(nm for nm,(obj,owners) in spell_data().items()
                                    if "Cleric" in owners and obj["level"] <= max_slot)
        if seen and tuple(sorted(seen)) not in groups:
            groups.append(tuple(sorted(seen)))
    return tuple(groups)


def extra_spells(spec, level, lane):
    routes = []
    seen = set()
    for group in magic_names(spec, level):
        for route in expanded_spells(spec.cls, level, lane, group):
            key = (route.name, route.access, str(route.turns))
            if key not in seen:
                seen.add(key)
                routes.append(route)
    routes.extend(_granted_actions(spec,level,lane))
    return routes


def _granted_actions(spec,level,lane):
    """Wording-dependent actions not covered by the generic blast table."""
    names={name for group in magic_names(spec,level) for name in group}
    if not names:return []
    mod,pb=ability(spec.cls,level),proficiency(level)
    dc=8+mod+pb+int(spec.cls=="Sorcerer")
    count=victims(lane)
    near=lane.startswith("close")
    num=rounds(lane)
    owner=basic(spec.cls,level,near)
    out=[]
    for spend,pool in budgets(spec.cls,level,lane):
        rank=pool[0]
        if not near and "Guardian of Faith" in names and rank>=4 and (num>1 or count>1):
            hit=save([],dc,"dex",flat=20,targets=count,castSpell="Guardian of Faith")
            # The guardian can deal at most sixty total. One activation across
            # three foes or one per round across three rounds cannot exceed it.
            seq=[[hit]]+[[hit,owner] for _ in range(num-1)]
            out.append(native_route("信仰守卫",seq,30,"敌方回合开始近守卫时每敌一次；整战预算最多60，四环起。",spend=spend))
        for english,label,minimum,stat,die in (("Wall of Fire","火墙术",4,"dex",8),
                                               ("Cloudkill","毒云术",5,"con",8)):
            if near or english not in names or rank<minimum:continue
            n=rank+int(english=="Wall of Fire")
            hit=save(dice(n,die),dc,stat,targets=count,castSpell=english)
            tick=auto(dice(n,die),targets=count,castSpell=english) if english=="Wall of Fire" else hit
            seq=[[hit]]+[[tick,owner] for _ in range(num-1)]
            out.append(native_route(label,seq,120,"首轮计成形时直接伤害；持续用固定目标暴露基准，后两轮每敌只计一次。",spend=spend,conc=True))
        if not near and count==1 and "Phantasmal Force" in names and rank>=2:
            hit=save(dice(2,8),dc,"int",half=False,castSpell="Phantasmal Force")
            # No free independent automatic damage if the initial INT save held.
            out.append(native_route("魅影之力·当场",[[hit]]+[[owner] for _ in range(num-1)],60,
                        "单次智力豁免后在幻象边缘造成2d8。敌人后续调查与离场未知，本路线只入账首轮。",spend=spend,conc=True))
        if not near and "Spiritual Weapon" in names and rank>=2 and count==1:
            strike=attack(dice(rank-1,8),mod,mod+pb,castSpell="Spiritual Weapon")
            out.append(native_route("灵体武器＋基本攻击",repeat([strike,owner],lane),60,
                   "首轮附赠创造并挥击，后两轮附赠继续；每轮完整普通武器攻击或戏法，专注。",spend=spend,conc=True))
        if count==1 and "Contagion" in names and rank>=5 and near:
            hit=save(dice(11,8),dc,"con",half=False,castSpell="Contagion")
            out.append(native_route("疫病术",[[hit]]+[[owner] for _ in range(num-1)],5,
                         "当前五环死灵版本。体质失败立即11d8，成功无伤，未将中毒折算为伤害。",spend=spend))
        if "Animate Dead" in names and rank>=3 and count==1 and not lane.endswith("burst"):
            # Off-turn minions never enter the owner's one-turn burst. Bodies,
            # an earlier summoning day and today's renewal slots are conditional.
            n=min(4,2*max(1,rank-2))
            sword=attack(dice(1,6),2+(3 if spec.short=="Oathbreaker" and near and level>=7 else 0),
                         4,count=n,pet=True)
            seq=repeat([owner,sword],lane)
            out.append(native_route("尸体供应·骷髅小队",seq,5 if near else 80,"长期准备条件：实际控制2–4具XMM骷髅，预先用一个3环以上法术位续控并下达守卫命令；行动各独立，不计个人首回合。",
                                    spend=1,warn=True))
    return out


def candidates(base, predicate=lambda _: True, limit=3, *, level, lane):
    """Keep several distinct casting/weapon patterns per resource and distance before branching."""
    from collections import defaultdict
    from ..model import targets
    from ..engine import rough
    select = defaultdict(list)
    seen = set()
    for r in base:
        if not predicate(r):
            continue
        key = (r.access, r.name, r.reach, r.loadout)
        if key in seen:
            continue
        seen.add(key)
        pattern = (r.access, r.reach >= 60, r.loadout, r.conc, len(r.turns))
        select[pattern].append(r)
    target = targets()[level, lane]
    return [r for group in select.values() for r in sorted(group, key=lambda x:rough(x,target),reverse=True)[:limit]]
