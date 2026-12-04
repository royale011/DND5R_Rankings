"""Character build probabilities, fixed before a fight and independent of its lane."""
from ..model import CLASSES, turret_levels

# Cumulative adoption at successive actual ASI opportunities. Conditional on
# allowing AU, not survey results. No retroactive selection at spell unlock.
CURVES = {
    "Cleric": (.22,.36,.43,.48), "Druid": (.17,.30,.38,.43),
    "Bard": (.18,.31,.34,.37), "Sorcerer": (.16,.29,.38,.43),
    "Warlock": (.14,.27,.34,.38), "Wizard": (.07,.14,.20,.24),
    "Artificer": (.10,.19,.27,.35), "Paladin": (.025,.06,.10,.15),
    "Ranger": (.02,.05,.09,.12), "EldritchKnight": (.035,.075,.12,.16),
    "Arcane Trickster": (.03,.065,.11,.15), "Warrior of the Mystic Arts": (.025,.05,.08,.11),
    "ValorTurret": (0,0,0,0),
}
# At most one featured alternative general feat in the comparison's reserved
# slot. Other classes can already learn Conjure Animals or have stronger damage.
CONJURATION = {"Cleric": (.08,.14,.18,.20), "Artificer": (.04,.08,.12,.14),
               "Warlock": (.04,.08,.12,.15), "Sorcerer": (.04,.09,.12,.15),
               "Paladin": (.01,.025,.04,.05), "EldritchKnight": (.01,.025,.04,.06),
               "Arcane Trickster": (.01,.025,.04,.06)}

def profile(cls, spec=None):
    name = spec.name if spec else ""
    if name == "Eldritch Knight":
        return "EldritchKnight"
    if name in ("Arcane Trickster", "Warrior of the Mystic Arts"):
        return name
    return cls

def weight(cls, level, spec=None, option="evocation"):
    if option in ("shadow_pact","fey_pact"):
        return probabilities(cls,level,spec).get(option,0.)
    if "@" in option:
        from .paladin_paths import career_shares, split_build
        base,career=split_build(option)
        if career=="elements":
            from .artificer_elements import SHARE
            return weight(cls,level,spec,base)*SHARE if cls=="Artificer" and level>=10 else 0.
        return weight(cls,level,spec,base)*career_shares(level,spec).get(career,0.)
    if "+" in option:
        name,_=option.split("+")
        from .simulacrum import sim_boon_weight
        from .magen import boon_weight
        epic=(sim_boon_weight(cls,level,spec) if option.endswith("+simulacrum") else
              boon_weight(cls,level,spec) if option.endswith("+magen") else epic_weight(cls,level))
        return weight(cls,level,spec,name)*epic
    if option == "transmutation":
        from .transmutation_adept import transmutation_weight
        remaining=1-sum(weight(cls,level,spec,k) for k in ("evocation","conjuration","spellfire","fury"))
        return max(0.,remaining)*transmutation_weight(cls,level,spec)
    if option == "ordinary":
        return 1-sum(weight(cls,level,spec,k) for k in ("evocation","conjuration","spellfire","fury","transmutation"))
    p = profile(cls, spec)
    levels = (4,6,8,12) if p == "EldritchKnight" else (4,8,10,12) if p == "Arcane Trickster" else (4,8,12,16)
    if option == "fury":
        return ((.15,.27,.33,.36)[sum(level>=x for x in (4,8,12,16))-1] * (1.15 if spec and spec.short=="Mystic Brews" and level>=12 else .75 if spec and spec.short=="Kensei" else 1)
                if cls=="Monk" and level>=4 else 0.)
    if option == "spellfire":
        curves={"Cleric":(.06,.10,.14,.16),"Paladin":(.025,.055,.09,.12),
                "Bard":(.025,.04,.05,.06),"Artificer":(.015,.03,.04,.05)}
        if spec and spec.name in ("Celestial Patron","The Celestial","Spellfire Sorcery","Order of Scribes"):
            curves[p]=(.06,.10,.14,.18)
        curve=curves.get(p)
    else:
        curve = (CURVES if option == "evocation" else CONJURATION).get(p)
    if not curve or level < levels[0]:
        return 0.
    index = sum(level >= x for x in levels)-1
    value = curve[index]
    name = spec.name if spec else ""
    if option == "evocation":
        # Permanently known access or a class selection with a genuinely lower cost.
        if name == "Artillerist": value *= .45
        if name in ("Armorer","Oath of Redemption","Clockwork Sorcery"): value *= .72
        if name in ("Light Domain","Fiend Patron","College of Lore"): value *= .82
        if name in ("Tempest Domain","Circle of Wildfire"): value *= 1.12
    return value

def slot_owner(cls, spec=None):
    key = profile(cls, spec)
    return "EldritchKnight" if key in ("Arcane Trickster","Warrior of the Mystic Arts","EldritchKnight") else cls

def mod_for(cls, level, spec=None):
    key = profile(cls, spec)
    if key in ("EldritchKnight","Arcane Trickster"):
        return 3 + (level >= 12) + (level >= 16)
    if key in ("Ranger","Paladin","Warrior of the Mystic Arts"):
        return 3
    if cls == "ValorTurret":
        return 3 + (level >= 7) + (level >= 11)
    return 3 + (level >= 4) + (level >= 8)

def dice_size(cls):
    if cls in ("Paladin","Ranger","Fighter","EldritchKnight"): return 10
    if cls in ("Wizard","Sorcerer"): return 6
    return 8


def epic_weight(cls,level):
    if level<19:return 0.
    return {"Sorcerer":.22,"Wizard":.18,"Cleric":.15,"Druid":.15,
            "Bard":.13,"Warlock":.10,"Artificer":.06}.get(cls,0.)

def probabilities(cls,level,spec=None):
    selects={k:weight(cls,level,spec,k) for k in ("evocation","conjuration","spellfire","fury","transmutation")}
    selects["ordinary"]=1-sum(selects.values())
    epic=epic_weight(cls,level)
    from .simulacrum import sim_boon_weight
    from .magen import boon_weight
    illusion=sim_boon_weight(cls,level,spec)
    construct=boon_weight(cls,level,spec)
    values={k:v*(1-epic-illusion-construct) for k,v in selects.items() if v}
    if illusion:values.update({k+"+simulacrum":v*illusion for k,v in selects.items() if v})
    if construct:values.update({k+"+magen":v*construct for k,v in selects.items() if v})
    if epic:values.update({k+"+overload":v*epic for k,v in selects.items() if v})
    if cls=="Paladin":
        from .paladin_paths import career_shares, encode_build
        paths=career_shares(level,spec)
        values={encode_build(k,path):v*p for k,v in values.items() for path,p in paths.items()}
    if cls=="Artificer" and level>=10:
        from .artificer_elements import SHARE
        from .paladin_paths import encode_build
        values={**{k:v*(1-SHARE) for k,v in values.items()},
                **{encode_build(k,"elements"):v*SHARE for k,v in values.items()}}
    from dpr.drop_pacts import mix
    values=mix(cls,level,spec,values)
    assert all(0<=v<=1 for v in values.values()) and abs(sum(values.values())-1)<1e-12
    return values
