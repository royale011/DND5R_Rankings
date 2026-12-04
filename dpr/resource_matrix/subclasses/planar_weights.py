"""Acquisition of one documented planar retainer, conditional on the campaign.

These are priors for the encounter, not frequencies of real player choices.
Conditions within each route are conditional on the preceding requirements.
"""
from functools import lru_cache
from ..model import primary, proficiency, read, spell_data


@lru_cache(None)
def creature(name):
    book="wow" if name=="Felguard" else "xmm"
    return next(m for m in read(f"bestiary/bestiary-{book}.json")["monster"] if m["name"]==name)


def binding_chance(name,dc,*,resists=True,resistances=None,willing=False):
    m=creature(name)
    if willing:return 1.
    features=[r["name"] for r in m.get("trait",[])]
    if any("Legendary Resistance" in r for r in features) and resists and resistances!=0:return 0.
    modifier=int(m.get("save",{}).get("cha",(m["cha"]-10)//2))
    fail=max(0.,min(1.,(dc-modifier-1)/20))
    return fail**2 if "Magic Resistance" in features else fail


METHODS=("binding","ally","gate")
# Encounter-conditional inputs: an appropriate real outsider; uninterrupted
# hour; a consumable 1,000 GP gem; known sponsor; one-day equivalent payment;
# agreement for two dangerous fights; specific accessible extraplanar contact.
ENVIRONMENTS={
    "scarce":  (.035,.34,.14,.17,.10,.30,0.),
    "base":    (.10,.60,.40,.35,.25,.48,0.),
    "rich":    (.24,.83,.72,.58,.62,.68,.04),
    "extreme": (.65,.96,.98,.93,.95,.85,.45),
}


@lru_cache(None)
def capabilities(cls,level,subclass=""):
    if cls not in ("Cleric","Bard","Druid","Warlock","Wizard","Sorcerer"):
        return False,False,False,False
    divine=subclass=="Divine Soul"
    wish=level>=17 and (cls in ("Bard","Sorcerer","Wizard") or (cls=="Warlock" and subclass=="The Genie"))
    def knows_planar(spell):
        owners=spell_data()[spell][1]
        return cls in owners or divine and "Cleric" in owners or cls=="Bard" and level>=10 and bool(owners&{"Cleric","Druid","Wizard"})
    return (level>=9 and knows_planar("Planar Binding"),level>=11 and knows_planar("Planar Ally"),
            level>=17 and knows_planar("Gate"),wish)


def _holding(level,cls):
    # A 5th-rank binding lasts 24h, enough to rest once with a live outsider.
    # Pact Magic slots never exceed 5; a higher Mystic Arcanum isn't an upcast slot.
    if cls=="Warlock" or level<11:return .58
    if level<13:return .74
    if level<15:return .84
    if level<17:return .91
    return .94


def planar_inputs(cls,level,spec=None,variant="base"):
    """Absolute binding probability, then conditional ally/gate if the slot is free."""
    if variant not in (*ENVIRONMENTS,"ordinary","own_only","no_build","double_build"):
        raise ValueError(f"unknown planar environment {variant!r}")
    env=variant if variant in ENVIRONMENTS else "base"
    real,safe,jewel,sponsor,payment,agrees,contact=ENVIRONMENTS[env]
    no_helpers=variant=="own_only"
    name=getattr(spec,"name","")
    native,ally,gate,wish=capabilities(cls,level,name)
    dc=8+primary(level)+proficiency(level)
    # A native prepared list needs less deliberate investment than a choice
    # from a spellbook, a small pact list, or a cross-list Bard/Sorcerer pick.
    prepare={"Cleric":.85,"Druid":.72,"Wizard":.68,"Bard":.48,"Warlock":.42,"Sorcerer":.44}.get(cls,0.)
    fast=(.62 if cls=="Cleric" and level>=10 else .24 if wish else 0.)
    if env=="scarce":fast*=.65
    if env=="rich":fast=min(.94,fast*1.28)
    if env=="extreme":fast=min(.98,fast*1.5)
    # When a faster cast is chosen it replaces the slow one, not vice versa.
    # The owner can lure a real outsider into a prelaid circle or rely on the
    # documented location. A helper is one way to contain it, never compulsory.
    own_circle=cls in ("Cleric","Warlock","Wizard") or cls=="Bard" and level>=10
    contain=(.80 if own_circle else .30 if no_helpers else .57)
    target="Felguard" if cls=="Warlock" else "Salamander"
    # DI uses the fifth-level text, not an arbitrarily high slot. The benchmark
    # also elects to duplicate the printed fifth-level spell with Wish. Both
    # must fit the same 24-hour window as Legion Summoning.
    short_hold=.58
    natural=real*(fast*.82*short_hold+(1-fast)*safe*jewel*contain*prepare*int(native)*_holding(level,cls))
    legion=0.
    if cls=="Warlock" and native:
        pick=(.05,.13,.23,.46)[list(ENVIRONMENTS).index(env)]
        if variant=="no_build":pick=0.
        elif variant=="double_build":pick=min(1.,2*pick)
        # Two invocations, printed hour and jewel, no extra spell slot/independent
        # conjurer. Only count our Felguard; other three forms are alternative picks.
        legion=pick*safe*jewel*.85*short_hold
    binding=(natural+(1-natural)*legion)*binding_chance(target,dc) if native or wish else 0.
    # The agreed service spans a previous rest and both encounters. The component
    # isn't a hard minimum bribe, but a comparable one-day fee/favor is budgeted.
    select_ally=(.83 if cls=="Cleric" else .42 if ally else .23) if ally or wish else 0.
    if not ally and wish:select_ally*=.65
    contracted=select_ally*sponsor*payment*agrees*.72*.75 if ally or wish else 0.
    # Generic wealth does not provide a true personal name or consent. The rich
    # and extreme sensitivities explicitly add a story contact in another plane.
    gate_pick=.80 if cls=="Cleric" else .48 if cls in ("Bard","Wizard","Sorcerer") else .32
    diamond={"scarce":.09,"base":.35,"rich":.70,"extreme":.97}[env]
    gated=gate_pick*contact*diamond*.65*.80*.75*.85 if gate else 0.
    return dict(binding=binding,ally=contracted,gate=gated)


def planar_weights(cls,level,spec=None,variant="base"):
    """Mutually exclusive absolute shares. Unallocated probability is the chassis."""
    condi=planar_inputs(cls,level,spec,variant)
    bound=condi["binding"]
    hire=(1.-bound)*condi["ally"]
    return {"binding":bound,"ally":hire,"gate":(1.-bound-hire)*condi["gate"]}
