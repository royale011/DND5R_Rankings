"""Pre-encounter Paladin weapon careers. Probabilities are scenario estimates."""
from math import fsum
from functools import lru_cache


CAREER_LABELS={
    "heavy":"沿用重武","shield":"沿用单手盾","early_dual":"起步双持",
    "late12_heavy":"九级由重武转双持","late12_shield":"九级由单手盾转双持",
    "late16_heavy":"十三级由重武转双持","late16_shield":"十三级由单手盾转双持",
}
RUNES={"blood":"鲜血","frost":"冰霜","unholy":"邪恶"}
CAREER_LABELS.update({p+"~"+r:name+"·"+label+"符文" for p,name in tuple(CAREER_LABELS.items()) for r,label in RUNES.items()})

# Each range is (central, low, high). Conversion is conditional on not having
# entered the dual-wield cohort yet. The final number is the shield share of
# the starting non-dual cohort; both original loadouts remain represented.
BASE=((.20,.10,.32),(.14,.06,.24),.48)
GUARD=((.13,.06,.23),(.08,.03,.16),.65)
PROFILES={
    "Conquest":((.16,.08,.28),(.11,.05,.20),.48),
    "Devotion":((.13,.06,.23),(.10,.04,.18),.55),
    "Glory":(BASE[0],BASE[1],.39),
    "Redemption":GUARD,"Holy":GUARD,"Crown":GUARD,
    "Vengeance":((.36,.24,.50),(.18,.08,.30),.33),
    "Ancients":(BASE[0],BASE[1],.56),"Watchers":(BASE[0],BASE[1],.54),
    "Noble Genies":((.22,.12,.35),(.12,.05,.22),.48),
    "Oathbreaker":((.28,.17,.40),(.20,.10,.32),.39),
}
EBON={
    "blood":((.15,.07,.25),(.10,.04,.18),.58),
    "frost":((.40,.26,.54),(.18,.08,.30),.40),
    "unholy":((.08,.03,.17),(.05,.01,.12),.18),
}
GENIE_CONVERSION=(.28,.15,.42)


def split_build(key):
    """Return the general/epic feat combination and the separate weapon career."""
    first,plus,epic=key.partition("+")
    general,marker,career=first.partition("@")
    if marker and career not in CAREER_LABELS and career!="elements":
        raise ValueError(("unknown Paladin career",career))
    return general+plus+epic,(career if marker else "heavy")


def encode_build(base,career):
    if career not in CAREER_LABELS and career!="elements":raise ValueError(("unknown equipment career",career))
    general,plus,epic=base.partition("+")
    return general+("" if career=="heavy" else "@"+career)+plus+epic


def reference_build(key):
    base,career=split_build(key)
    _,plus,epic=base.partition("+")
    return encode_build("ordinary"+plus+epic,career)


def career_label(career,spec=None,level=None):
    if career=="heavy" and spec and spec.short=="Ebon Blade" and level is not None and level>=3:
        return CAREER_LABELS[career]+"·邪恶符文"
    return CAREER_LABELS[career]


def decode_career_label(label):
    if label=="沿用重武·邪恶符文":return "heavy"  # the Ebon Blade's reference build
    return next(key for key,v in CAREER_LABELS.items() if v==label)


def sheet_path(career):
    return career.partition("~")[0]


def chosen_rune(career,spec,level):
    if not spec or spec.short!="Ebon Blade" or level<3:return None
    return career.partition("~")[2] or "unholy"


def career_shares(level,spec=None,variant="central"):
    """Fractions of the whole chassis at this level, fixed for every damage lane."""
    if not 1<=level<=20:raise ValueError("expected a character level between 1 and 20")
    ix={"central":0,"low":1,"high":2}[variant]
    # At levels 1–2 the public chassis is identical. At the oath level the
    # subgroup conditions on which already-trained Paladins selected that oath.
    oath=spec.short if spec and level>=3 else ""
    groups=EBON if oath=="Ebon Blade" else {None:PROFILES.get(oath,BASE)}
    result={}
    for rune,(start,at_nine,shield) in groups.items():
        early=start[ix]
        late9=(1-early)*at_nine[ix] if level>=9 else 0.
        remaining=1-early-late9
        late13=remaining*GENIE_CONVERSION[ix] if oath=="Noble Genies" and level>=13 else 0.
        keep=remaining-late13
        paths={"early_dual":early,"shield":keep*shield,"heavy":keep*(1-shield),
               "late12_heavy":late9*(1-shield),"late12_shield":late9*shield,
               "late16_heavy":late13*(1-shield),"late16_shield":late13*shield}
        for path,p in paths.items():
            if not p:continue
            key=path if not rune or (path=="heavy" and rune=="unholy") else path+"~"+rune
            result[key]=p/len(groups)
    if abs(fsum(result.values())-1)>1e-12:raise ValueError("Paladin careers must exhaust the fixed cohort")
    return result


def control_builds(level,weights):
    """Unweighted chassis counterparts to the Genie's later conversion."""
    if level<13:return ()
    bases=dict.fromkeys(split_build(key)[0] for key in weights if key not in ("shadow_pact","fey_pact"))
    return tuple(key for base in bases for path in ("late16_heavy","late16_shield")
                 if (key:=encode_build(base,path)) not in weights)


@lru_cache(maxsize=512)
def fixed_arms(level,lane,career,paid_feat):
    from ..martial import paladin_fixed_weapons, paladin_style_sheet
    from ..model import Route,attack,dice,proficiency
    path=sheet_path(career)
    tax=4 if paid_feat else None
    bare=paladin_fixed_weapons(level,lane,path,tax_level=tax)
    kit="长柄/重武器" if path=="heavy" else "单手盾" if path=="shield" else "双持"
    selected=[r for r in bare if r.loadout==kit]
    if lane.startswith("ranged") and not lane.endswith("aoe"):
        selected.extend(r.variant(name="随身短弓") for r in bare if r.loadout=="弓" and "备用短弓" in r.name)
        if path=="heavy":
            # Two mundane javelins can be thrown with Strength. Taking the
            # second attack does not grant Nick or a dual-wielding feat.
            sheet=paladin_style_sheet(level,path,tax)
            mod=sheet["ability_mod"]
            marker=next((e["weaponSheet"] for r in bare for t in r.turns for e in t if "weaponSheet" in e),"heavy")
            for distance,far in ((30,False),(120,True)):
                turns=[]
                for rnd in range(3 if lane.endswith("sustained") else 1):
                    turns.append([attack(dice(1,6)+(dice(1,8) if level>=11 else []),mod,proficiency(level)+mod,
                                         weapon="main",weaponType="javelin",weaponObject=f"throw:{rnd+1}:{n+1}",
                                         attackAbility="str",weaponAbilityMod=mod,usesAbilityDamage=True,
                                         weaponSheet=marker,longThrowDisadv=far)
                                  for n in range(1+int(level>=5))])
                name="持重武者备用标枪"+("［长投］" if far else "［近投］")
                selected.append(Route(name,turns,reach=distance,loadout="投掷",ledger="使用自身力量投掷各自携带的标枪。"))
    return tuple(selected)


@lru_cache(maxsize=512)
def fixed_weapon_spells(level,lane,career,paid_feat,free_smite):
    from .paladin_weapons import core_weapon_buffs
    return tuple(core_weapon_buffs(level,lane,fixed_arms(level,lane,career,paid_feat),free_divine_smite=free_smite))


def native_for_career(initial,level,lane,career,paid_feat,free_smite=True):
    """Replace the floating weapon packages before subclass effects are applied."""
    fixed_kits={"长柄/重武器","双持","单手盾","弓","弩","投掷","基本武器","主武器／插件／刺青"}
    common=[r for r in initial if r.loadout.split("·")[0] not in fixed_kits]
    from ..drops import pack_styles
    fixed=[*fixed_arms(level,lane,career,paid_feat),*fixed_weapon_spells(level,lane,career,paid_feat,free_smite)]
    style=[r for bonus in (1,2) for r in pack_styles("Paladin",level,lane,fixed,bonus=bonus)]
    return [*common,*fixed,*style]
