"""Representative self-copy itineraries with independent, finite resource ledgers."""
from dataclasses import dataclass
from ..model import attack, auto, cantrip, dice, knows, primary, proficiency, save, spell_data, targets
from ..spells import AREAS, SINGLE, NAMES
from .adoption import mod_for
from .simulacrum_sources import THREE,copy_budget,subclass_name


@dataclass
class CopyPlan:
    name: str
    turns: list
    reach: int
    stage: str
    slots: tuple = ()
    concentration: str = ""
    note: str = ""
    warning: bool = False
    build: int = 0
    unit_override: float | None = None
    arcanum: tuple = ()  # ranks in the expenditure ledger paid by Mystic Arcanum, not pact slots
    conditions: str = ""  # actual selection/terrain required by this actor


CHOICES=frozenset(("ring_arcanum","ring_other_arcanum","ring_mastery","ring_other_mastery"))


def requirements(plan):
    return getattr(plan,"conditions","")


def combine_requirements(*parts):
    tags={tag for text in parts for tag in text.split("+") if tag}
    if {"ring_arcanum","ring_other_arcanum"}<=tags or {"ring_mastery","ring_other_mastery"}<=tags:
        return None
    return "+".join(sorted(tags))


def as_copy(e):
    # Native events are deliberately built without the living caster's personal
    # Vex, luck, armor, attunement or per-turn dice. Target-side conditions work.
    return dict(e,simulacrumActor=True,pet=True,ownTurn=True)


def slot_class(cls,spec):
    if cls=="EldritchKnight" or subclass_name(spec) in THREE:return "EldritchKnight"
    return cls


def extra_list(spec,level):
    names=set()
    if not spec:return names
    for group in spec.record.get("additionalSpells",[]):
        for label in ("prepared","known","expanded"):
            for k,items in group.get(label,{}).items():
                if str(k).isdigit() and int(k)>level:continue
                if not isinstance(items,list):continue
                for obj in items:
                    if isinstance(obj,str):names.add(obj.split("|")[0].split("#")[0].lower())
    return names


def known(cls,spec,level,option,name):
    data=spell_data()
    if name not in data:return False
    from .paladin_paths import split_build
    general=split_build(option)[0].partition("+")[0]
    if general=="evocation" and name in ("Chromatic Orb","Shatter","Fireball","Vitriolic Sphere"):return True
    if general=="conjuration" and name in ("Conjure Animals","Conjure Elemental"):return True
    sub=subclass_name(spec)
    if sub=="Arcana Domain" and level>=17 and data[name][0]["level"] in (6,7,8,9) and "Wizard" in data[name][1]:
        # This is eligibility for one pick from this level; the fixed sheet is
        # validated against the maker and the whole three-round copy schedule.
        return True
    if cls=="EldritchKnight" or sub in ("Eldritch Knight","Arcane Trickster","Warrior of the Mystic Arts"):
        return ("Sorcerer" if sub=="Warrior of the Mystic Arts" else "Wizard") in data[name][1]
    if name.lower() in extra_list(spec,level):return True
    return knows(cls,level,name)


def evaluation(events,target):
    """Screen legal candidate schedules with expected on-target damage; final dice are simulated."""
    total=0.
    for e in events:
        weight=1/e["tableSides"] if e.get("tableKey")=="闪电之环两场" else 1.
        mean=sum(n*sum(max(i,tail[0] if tail else 1) for i in range(1,s+1))/s for n,s,*tail in e.get("dice",()))
        flat=e.get("flat",0)
        if e["kind"]=="attack":
            p=max(.05,min(.95,(21+e["bonus"]-target["ac"])/20));crit=.05
            if e.get("edge"):p=1-(1-p)**(3 if e.get("elf") else 2);crit=1-.95**(3 if e.get("elf") else 2)
            total+=weight*(e.get("count",1)*(p*(mean+flat)+crit*mean))
            riders=e.get("onceBonus",())
            for r in ([riders] if isinstance(riders,dict) else riders):
                rd=sum(n*(s+1)/2 for n,s,*_ in r.get("dice",()))+r.get("flat",0)
                total+=weight*(p*rd)
        elif e["kind"]=="save":
            p=max(0.,min(1.,(e["dc"]-target["saves"][e["stat"]]-1)/20))
            total+=weight*((mean+flat)*(p+int(e["half"])*(1-p)*.5)*e.get("targets",1))
        else:total+=weight*((mean+flat)*e.get("targets",1))
    return total


def _propose(name,events,reach,rounds,stage="empty",**kw):
    seq=[as_copy(e) for e in events]
    return CopyPlan(name,[list(seq) for _ in range(rounds)],reach,stage,**kw)


def free_plans(cls,level,lane,spec,option):
    near=lane.startswith("close");aoe=lane.endswith("aoe");n=3 if lane.endswith("sustained") else 1
    count=(2 if near else 3) if aoe else 1
    prof=proficiency(level);cast=mod_for(cls,level,spec);tohit=prof+cast;dc=8+tohit
    scaling=cantrip(level);sub=subclass_name(spec);out=[]
    def can(sp):return known(cls,spec,level,option,sp)
    if aoe:
        for sp,dist,stat in (("Thunderclap",5,"con"),("Word of Radiance",5,"con"),("Sword Burst",5,"dex"),("Acid Splash",60,"dex")):
            if near==(dist<=15) and can(sp):
                out.append(_propose(sp,[save(dice(scaling,6),dc,stat,half=False,targets=count,castSpell=sp)],dist,n))
        return out
    physical=primary(level)
    chassis="Fighter" if cls=="EldritchKnight" else cls
    if chassis in ("Fighter","Ranger","Paladin","Monk","Rogue"):
        if chassis=="Monk":
            physical+=2*int(level==20)
            face=6+2*sum(level>=x for x in (5,11,17))
            if near:
                out.append(_propose("徒手武艺",[attack(dice(1,face),physical,prof+physical,weapon="copyUnarmed",count=3)],5,n))
                if level>=15:
                    out.append(_propose("先攻完美专注·疾风",[attack(dice(1,face),physical,prof+physical,weapon="copyUnarmed",count=5)],5,n,
                                        note="每场先攻时若不足4功力可补足至4。三回合各付1点疾风，不借短休。"))
            else:
                out.append(_propose("短弓两击",[attack(dice(1,6),physical,prof+physical,weapon="copyWeapon",count=2)],80,n))
        elif chassis=="Rogue":
            sneak=(level+1)//2
            shot=attack(dice(1,8 if near else 6),physical,prof+physical,weapon="copyWeapon",edge=True,
                        onceBonus={"key":"拟像独立偷袭","dice":dice(sneak,6),"requiresAdvantage":True})
            out.append(_propose("稳定瞄准＋偷袭",[shot],5 if near else 80,n,note="副本在本回合攻击前不移动，自己支付瞄准的附赠。"))
        else:
            attacks=1+int(level>=5)+int(chassis=="Fighter" and level>=11)+int(chassis=="Fighter" and level==20)
            ranged_style=2*int(not near and chassis in ("Fighter","Ranger"))
            if chassis=="Paladin" and not near:physical=2
            # A longbow is not a Melee weapon; the Paladin's Radiant Strikes do not travel with it.
            damage=dice(1,10 if near else 8)+(dice(1,8) if chassis=="Paladin" and near and level>=11 else [])
            shot=attack(damage,physical,prof+physical+ranged_style,count=attacks,weapon="copyWeapon")
            out.append(_propose("普通长柄／弓",[shot],10 if near else 150,n))
    if not near and cls=="Warlock":
        out.append(_propose("魔能爆＋苦痛魔爆",[attack(dice(1,10),cast,tohit,count=scaling,cantrip=True,castSpell="Eldritch Blast")],120,n))
    for sp,die,dist,stat in (("Fire Bolt",10,120,None),("Poison Spray",12,30,None),("Starry Wisp",8,60,None),
                            ("Sacred Flame",8,60,"dex"),("Mind Sliver",6,60,"int"),
                            ("Shocking Grasp",8,5,None),("Chill Touch",10,5,None)):
        if near!=(dist<=15) or not can(sp):continue
        e=save(dice(scaling,die),dc,stat,half=False,castSpell=sp) if stat else attack(dice(scaling,die),0,tohit,castSpell=sp)
        out.append(_propose(sp,[e],dist,n))
    if can("True Strike"):
        e=attack(dice(1,8)+dice(scaling-1,6),cast,tohit,weapon="copyWeapon",castSpell="True Strike")
        out.append(_propose("克敌先击",[e],5 if near else 80,n))
    fallback=attack(dice(1,6),2,prof+2,weapon="copyWeapon")
    out.append(_propose("另给寻常武器",[fallback],5 if near else 80,n))
    return out


# These fields deliver one occurrence during their owner's move or on a later
# hostile turn. For a cold *single-turn* burst include only owner-movable
# emanations; delayed hostile turns are not bookkept as first-turn damage.
ONGOING={"Spirit Guardians","Conjure Woodland Beings","Conjure Celestial","Moonbeam","Cacophonic Shield",
         "Conjure Animals","Jallarzi's Storm of Radiance","Insect Plague","Spellfire Storm"}
COLD_FIELDS={"Spirit Guardians","Conjure Woodland Beings","Cacophonic Shield"}
# Chosen across the official lists. No delayed damage is represented as a
# successful instantaneous blast. Use cheap/no-cost material requirements.
ADDITIONAL=(
    ("Frost Nova","con",2,6,1,15),("Holy Nova","con",5,6,1,30),
    ("Wail of the Banshee","con",12,10,0,60),("Collapsing Star","con",4,12,0,60),
)


def _spells(cls,spec,level,lane,option,rank,arcanum=False,*,use_channel=False):
    near=lane.startswith("close");area=lane.endswith("aoe");sus=lane.endswith("sustained")
    count=(2 if near else 3) if area else 1
    dc=8+proficiency(level)+mod_for(cls,level,spec); atk=dc-8
    candidates=[];data=spell_data()
    for name,stat,number,die,grow,reach in (*AREAS,*ADDITIONAL,*(SINGLE if not area else ())):
        if name not in data or near!=(reach<=15):continue
        if not known(cls,spec,level,option,name):continue
        obj=data[name][0];base=obj["level"]
        if rank<base or arcanum and base!=rank:continue
        material=obj.get("components",{}).get("m",{})
        if isinstance(material,dict) and material.get("cost"):continue
        # These two terrain spells require the duplicate's own real movement,
        # weapon/slot schedule, and field position. The generic save shortcut cannot supply them.
        if name in ("Dragon's Breath","Tasha's Caustic Brew","Lightning Ring","Spike Growth"):continue
        if not sus and not area and name in ONGOING-COLD_FIELDS:continue
        half=name not in ("Disintegrate","Conjure Animals")
        flat=40 if name=="Disintegrate" else 30 if name=="Finger of Death" else 0
        rolled=dice(number+(rank-base)*grow,die)
        sub=subclass_name(spec)
        if sub=="Evoker" and obj["school"]=="V" and "Wizard" in spell_data()[name][1]:
            flat+=mod_for(cls,level,spec)
        if use_channel and sub=="Tempest Domain" and name in ("Thunderwave","Shatter","Lightning Bolt","Chain Lightning","Destructive Wave"):
            # One use of the replica's own Channel Divinity for this damage roll.
            # Destructive Wave contains another damage type so omit that case.
            if name!="Destructive Wave":rolled=dice(number+(rank-base)*grow,die,minimum=die)
        e=save(rolled,dc,stat,half=half,targets=count,flat=flat,castSpell=name)
        candidates.append((name,reach,[as_copy(e)],name if name in ONGOING else ""))
    if not near and not area and not arcanum:
        for name in ("Scorching Ray","Guiding Bolt","Magic Missile","Spellfire Flare"):
            if not known(cls,spec,level,option,name):continue
            row=data[name][0];minimum=row["level"]
            if rank<minimum:continue
            if name=="Magic Missile":
                es=[auto(dice(1,4),flat=1,castSpell=name) for _ in range(rank+2)]
            elif name=="Scorching Ray":
                es=[attack(dice(2,6),0,atk,count=rank+1,castSpell=name)]
            elif name=="Guiding Bolt":
                es=[attack(dice(rank+3,6),0,atk,castSpell=name)]
            else:es=[attack(dice(2,10),0,atk,count=rank,castSpell=name)]
            candidates.append((name,120 if name!="Spellfire Flare" else 60,[as_copy(e) for e in es],""))
    return candidates


def limited_plans(cls,level,lane,spec,option,way,stage,free,*,accept_spells=None,signature=None):
    near=lane.startswith("close");sus=lane.endswith("sustained");area=lane.endswith("aoe")
    num=3 if sus else 1
    target=targets()[level,lane];stock=copy_budget(cls,level,spec,way,stage,sus)
    if not stock:return []
    rank=stock[0]
    choices=_spells(cls,spec,level,lane,option,rank,use_channel=True)
    # Each arcanum is one spell, not an upcast pact slot. A Wish-created
    # genie copy has already spent the 9th-level arcanum for that casting.
    if cls=="Warlock" and stage=="fresh" and not sus:
        for arc in range(6,min(9,(level+1)//2)+1):
            if arc==9 and way=="wish":continue
            for name,reach,es,conc in _spells(cls,spec,level,lane,option,arc,True):
                choices.append((name,reach,es,conc))
    # Keep one legal high-damage spell at each actual endpoint; exclude spells
    # needing a freshly reproduced or separately attuned costly focus.
    out=[]
    fallback=sorted(free,key=lambda p:evaluation(p.turns[0],target),reverse=True)
    follow=fallback[0] if fallback else None
    # Group Arcana openings by their actual foreign pick before choosing the
    # strongest. A weaker first spell can leave a better legal later action.
    allowed=lambda picks:accept_spells is None or accept_spells(picks)
    for close_only in ((True,False) if not near else (True,)):
        subset=[s for s in choices if (close_only or s[1]>=60) and allowed((s[0],))]
        if not subset:continue
        by_signature={}
        for candidate in subset:
            key=signature((candidate[0],)) if signature else ()
            by_signature.setdefault(key,[]).append(candidate)
        for competitors in by_signature.values():
            name,reach,first,conc=max(competitors,key=lambda r:evaluation(r[2],target))
            uses=[max(rank,spell_data()[name][0]["level"])]
            arcanum=(uses[0],) if cls=="Warlock" and uses[0]>5 else ()
            selected=[name]
            turns=[first]
            if sus:
                for remaining in stock[1:3]:
                    subchoices=[v for v in _spells(cls,spec,level,lane,option,remaining)
                                if not v[3] and (close_only or v[1]>=60) and allowed([*selected,v[0]])]
                    if not subchoices:break
                    other,dist,events,_=max(subchoices,key=lambda v:evaluation(v[2],target))
                    selected.append(other)
                    turns.append((first if conc else [])+events);uses.append(remaining);reach=min(reach,dist)
                while len(turns)<3:
                    turns.append((first if conc else [])+(follow.turns[0] if follow else []))
                    if follow:reach=min(reach,follow.reach)
            out.append(CopyPlan(NAMES.get(name,name),turns,reach,stage,tuple(uses),conc,arcanum=arcanum))
            if sus:
                aura=[s for s in competitors if s[3]]
                if aura:
                    name,reach,first,conc=max(aura,key=lambda r:evaluation(r[2],target))
                    filler=follow.turns[0] if follow else []
                    out.append(CopyPlan(NAMES.get(name,name)+"＋两轮无位", [first,first+filler,first+filler],
                                        min(reach,follow.reach) if follow else reach,stage,(rank,),conc))
    if near and not area and len(stock)>=2 and rank>=4 and known(cls,spec,level,option,"Conjure Minor Elementals") and known(cls,spec,level,option,"Scorching Ray"):
        # The errata scales CME by 1d8 per slot. The beneficiary is this copy:
        # its attacks carry its own aura, without gaining the owner's aura.
        dmg=dice(2,6)+dice(rank-2,8);atk=proficiency(level)+mod_for(cls,level,spec)
        def ray(rr):return as_copy(attack(dmg,0,atk,count=rr+1,castSpell="Scorching Ray"))
        if sus and len(stock)>=3 and stock[2]>=2:
            out.append(CopyPlan("拟像自行咒唤微元素群＋灼热射线",[[],[ray(stock[1])],[ray(stock[2])]],15,stage,
                                tuple(stock[:3]),"Conjure Minor Elementals","第一回合用动作启动自己的专注，此后两轮才发射。"))
        if stage=="fresh" and stock[1]>=2 and not sus:
            out.append(CopyPlan("拟像预施咒唤微元素群＋灼热射线",[[ray(stock[1])]],15,stage,
                                tuple(stock[:2]),"Conjure Minor Elementals","副本已在先前真实轮次花动作及法术位启动。",warning=True))
    if not area and cls=="Paladin" and near:
        mod=primary(level);bonus=proficiency(level)+mod
        t=[]
        for i in range(num):
            strike=attack(dice(1,8)+dice(1,8),mod,bonus,weapon="copyWeapon",count=2)
            if i<len(stock):strike["onceBonus"]={"key":"拟像至圣斩","dice":dice(1+stock[i],8)}
            t.append([as_copy(strike)])
        out.append(CopyPlan("普通长剑＋至圣斩",t,5,stage,stock[:num],note="每轮一次自己的附赠与真实法术位。"))
    if not area and cls=="Ranger":
        mod=primary(level);pc=proficiency(level);d=10 if level==20 else 6
        e=attack(dice(1,6 if near else 8)+dice(1,d),mod,pc+mod+(0 if near else 2),weapon="copyWeapon",
                 count=2,edge=level>=17)
        out.append(CopyPlan("猎人印记＋两击",[[as_copy(e)] for _ in range(num)],5 if near else 90,stage,(1,),"Hunter's Mark"))
    if not area and (cls=="EldritchKnight" or subclass_name(spec) in THREE):
        name=subclass_name(spec)
        if name=="Warrior of the Mystic Arts" and near:
            face=12;mod=primary(level)+2*int(level==20)
            e=attack(dice(1,face),mod,proficiency(level)+mod,count=5,weapon="copyUnarmed")
            out.append(CopyPlan("独立功力·疾风攻击",[[as_copy(e)] for _ in range(num)],5,stage,
                                note=f"快照从剩余功力中支付{num}点，不计短休恢复。"))
        elif cls=="EldritchKnight" or name=="Eldritch Knight":
            e=attack(dice(1,10 if near else 8),primary(level),proficiency(level)+primary(level)+(0 if near else 2),
                     weapon="copyWeapon",count=4 if level==20 else 3)
            turns=[[as_copy(dict(e,count=2*e["count"]))]]+[[as_copy(e)] for _ in range(num-1)]
            out.append(CopyPlan("独立动作如潮",turns,10 if near else 150,stage,note="每场一用，持续两场只在快照有两次动作如潮时入选。"))
    return out
