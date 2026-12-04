"""Paladin weapon proficiencies, durable equipment and paid feat progressions (XPHB/TCE)."""
from .martial_loadouts import _heavy, _light, throw_endpoints
from ..model import Access, Route, attack, dice, proficiency


PLANS=("early_dual","heavy","shield","late12_heavy","late12_shield","late16_heavy","late16_shield")
ALIASES={"late12_core":"late12_heavy","late16_core":"late16_heavy"}
LABEL={"early_dual":"早期双持","heavy":"保留重武","shield":"保留剑盾",
       "late12_heavy":"重武12转","late12_shield":"剑盾12转","late16_heavy":"重武16转","late16_shield":"剑盾16转",
       "late12_retrain":"兼容重训12转","late16_retrain":"兼容重训16转"}


def paladin_style_sheet(level,progression,tax_level=None):
    """The competing feat consumes the specified ASI; the epic boon at 19 is reserved."""
    plan=ALIASES.get(progression,progression)
    if plan not in LABEL:raise ValueError(progression)
    if tax_level not in (None,4,8,12,16):raise ValueError(tax_level)
    shield=plan=="shield" or plan.endswith("_shield")
    initial="TWF" if plan=="early_dual" else "Dueling" if shield else "GWF"
    styles={initial} if level>=2 else set()
    if plan=="early_dual":purchases=("DW","ASI","other","other")
    elif plan.startswith("late12"):purchases=("ASI" if shield else "GWM","ASI","DW","other" if plan.endswith("retrain") else "TWF")
    elif plan.startswith("late16"):purchases=("ASI" if shield else "GWM","ASI","other" if shield else "PAM","DW")
    else:purchases=("ASI" if shield else "GWM","ASI","other" if shield else "PAM","other")
    strength=17;feats=set();paid=[]
    for at,purchase in zip((a for a in (4,8,12,16) if a!=tax_level),purchases):
        if at>level:break
        paid.append((at,purchase))
        if purchase=="ASI":strength=min(20,strength+2)
        if purchase in ("DW","GWM","PAM"):
            strength=min(20,strength+1);feats.add(purchase)
        if purchase=="TWF":styles.add("TWF")
        if purchase=="DW" and plan.endswith("retrain"):
            styles.discard("GWF");styles.add("TWF")
    return dict(progression=plan,progressions=frozenset((plan,)),styles=frozenset(styles),feats=frozenset(feats),
                strength=strength,ability_mod=(strength-10)//2,paid=tuple(paid))


def sheet_code(plans,styles,feats):
    return "|".join(",".join(sorted(group)) for group in (plans,styles,feats))


def style_commitments(route):
    for tr in route.turns:
        for e in tr:
            if not e.get("weaponSheet"):continue
            plans,styles,feats=e["weaponSheet"].split("|")
            policies=sorted(filter(None,plans.split(",")))
            return dict(progression=policies[0] if policies else None,progressions=frozenset(policies),
                        styles=frozenset(filter(None,styles.split(","))),feats=frozenset(filter(None,feats.split(","))))
    return None


def _shield(level,lane,sheet):
    close=lane.startswith("close");n=1+int(level>=5);mod=sheet["ability_mod"]
    die=8 if close else 6;duel=2*("Dueling" in sheet["styles"])
    # Dueling applies whilst the one-handed melee weapon is wielded; on a
    # thrown javelin its +2 applies (official Sage Advice Compendium).
    d=dice(1,die)+(dice(1,8) if level>=11 else [])
    hit=attack(d,mod+duel,proficiency(level)+mod,weapon="main",weaponAbilityMod=mod,usesAbilityDamage=True,
               attackAbility="str",weaponType="longsword" if close else "javelin")
    return [Route("单手长剑与盾" if close else "持盾投标枪",[[hit]*n for _ in range(3 if lane.endswith("sustained") else 1)],
                  Access(),5 if close else 30,"单手使用一把近战武器，另一手持盾。11级起每次合格命中增加1d8光耀。","单手盾")]


def _build(level,lane,sheet,plans,one_fight):
    if lane.endswith("aoe"):return []
    kit=_light("Paladin",level,lane,one_fight,sheet)
    # Shield doffing and weapon swaps are encounter loadouts selected before initiative.
    # Any sworn paladin can carry backup weapons, but only trained masteries apply;
    # the chosen two may be changed after a Long Rest, before selecting a loadout.
    kit+=_heavy("Paladin",level,lane,one_fight,sheet)
    kit+=_shield(level,lane,sheet)
    if not lane.startswith("close"):
        # STR 17, CHA 16, CON 13 and DEX 12 fit point buy with +2/+1.
        # This DEX does not satisfy the Heavy ranged-weapon requirement.
        bow=attack(dice(1,6),1,proficiency(level)+1,weapon="main",weaponType="shortbow",
                   attackAbility="dex",weaponObject="main",weaponAbilityMod=1,usesAbilityDamage=True)
        count=1+int(level>=5);rounds=3 if lane.endswith("sustained") else 1
        kit.append(Route("备用短弓",[[bow]*count for _ in range(rounds)],
                         Access(),80,"固定力量成长另有敏捷12，以短弓在60尺射击。","弓"))
        crossbow=dict(bow,dice=dice(1,8),weaponType="light crossbow")
        kit.append(Route("备用轻弩",[[crossbow] for _ in range(rounds)],Access(),80,"装填限制每次动作一击。","弩"))
        if "GWM" in sheet["feats"]:
            pb=proficiency(level)
            heavy=dict(bow,dice=dice(1,8),flat=1+pb,weaponType="longbow",gwmBonus=pb,longThrowDisadv=True)
            kit.append(Route("低敏重型长弓",[[heavy]*count for _ in range(rounds)],Access(),150,
                             "该固定力量人物敏捷12，重型长弓有劣势。攻击动作可用已支付的重武器大师。","弓"))
    sheetid=sheet_code(plans,sheet["styles"],sheet["feats"])
    from .martial_objects import identify_weapon_objects
    label=LABEL[sorted(plans)[0]]
    out=[]
    for r in identify_weapon_objects("Paladin",level,lane,kit):
        turns=[[dict(e,weaponSheet=sheetid) if e.get("weapon") else e for e in tr] for tr in r.turns]
        out.append(r.variant(name=label+"／"+r.name,turns=turns))
    return out


def paladin_fixed_weapons(level,lane,progression,tax_level=None,one_fight=False):
    sheet=paladin_style_sheet(level,progression,tax_level)
    routes=_build(level,lane,sheet,sheet["progressions"],one_fight)
    return routes if lane.startswith("close") else throw_endpoints(routes,level)

