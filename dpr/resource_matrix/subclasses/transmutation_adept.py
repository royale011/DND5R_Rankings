"""AU p.32 Transmutation Adept: a fixed general-feat choice, not free spells."""
from ..model import Access, Route, attack, auto, budget, cantrip, dice, primary, proficiency, save, slots, spell_data
from .adoption import mod_for, profile, slot_owner
from .crossbook import available
from .transformation import self_form


# Conditional on this source book AND the remaining share after the already
# calibrated alternative general feats. Cumulative at actual feat opportunities.
CURVES={
    "Cleric":    (.065,.12,.17,.21),
    "Druid":     (.030,.055,.075,.09),
    "Warlock":   (.055,.10,.14,.17),
    "Artificer": (.025,.055,.085,.11),
    "Paladin":   (.010,.020,.035,.050),
    "Ranger":    (.015,.030,.050,.070),
}


def transmutation_weight(cls,lv,spec=None):
    """Selection inclination conditional on the unallocated general-feat share.

    An eligible half caster can choose it before its 4th/5th-level spells
    unlock. The build's competing feat is already paid for at that earlier ASI.
    """
    if not 1<=lv<=20:raise ValueError("character level must be 1–20")
    if lv<4 or cls=="ValorTurret":return 0.
    p=profile(cls,spec)
    if p not in CURVES:return 0.
    if not slots(slot_owner(cls,spec),lv):return 0.
    polymorph=available(cls,20,spec,"Polymorph")
    objects=available(cls,20,spec,"Animate Objects")
    if polymorph and objects:return 0.
    i=sum(lv>=n for n in (4,8,12,16))-1
    value=CURVES[p][i]
    # A Forge cleric already has one of the two useful cross-list spells.
    if p=="Cleric" and objects:value*=.65
    return value


def speed_bonus(spell,slot,*,own_turn=True):
    """Unmodified Speed gain in feet, expiring at the end of this turn."""
    if not own_turn or slot<=0:return 0
    printed=spell_data()[spell][0]
    if not 1<=printed["level"]<=slot<=9:return 0
    return 5*slot if printed["school"]=="T" else 0


def drag_damage_dice(speed,bonus,available_path):
    """Marginal 2d4/5 ft from an actual edge drag through Spike Growth.

    Caster on normal ground, already holding a creature that costs double
    movement to drag; the target's path, not hypothetical open floor, limits it.
    Returns the additional d4 count, leaving all baseline damage separate.
    """
    before=min(available_path,speed//2)//5
    after=min(available_path,(speed+bonus)//2)//5
    return 2*max(0,after-before)


def owner_action(cls,level,near,mod):
    pb=proficiency(level)
    if cls=="Warlock" and not near:
        return attack(dice(1,10),mod,mod+pb,count=cantrip(level),cantrip=True,castSpell="Eldritch Blast")
    if cls=="Cleric":
        return save(dice(cantrip(level),6 if near else 8),8+mod+pb,"con" if near else "dex",
                    half=False,castSpell="Word of Radiance" if near else "Sacred Flame")
    if cls=="Druid" and not near:
        return attack(dice(cantrip(level),8),0,mod+pb,cantrip=True,castSpell="Starry Wisp")
    martial=cls in ("Paladin","Ranger")
    stat=primary(level) if martial and (near or cls=="Ranger") else 2
    rider=dice(1,8) if near and cls=="Paladin" and level>=11 else []
    return attack(dice(1,8)+rider,stat,pb+stat,weapon="main",count=1+int(martial and level>=5))


def group_attacks(rank,capacity,large,huge,mod,pb):
    """Medium or smaller costs one point, Large two, Huge three."""
    small=capacity-2*large-3*huge
    if small<0:raise ValueError("animated objects exceed the ability-modifier limit")
    out=[]
    for amount,number,face,flat in ((small,rank-4,4,3),(large,rank-3,6,3+mod),(huge,rank-3,12,3+mod)):
        if amount:
            out.append(attack(dice(number,face),flat,mod+pb,count=amount,pet=True,deployedActor=True))
    return out


def objects(cls,level,lane,spec):
    if not lane.endswith("sustained"):return []  # distinct creature turns, individual Slams
    caster=slot_owner(cls,spec);near=lane.startswith("close")
    full=slots(caster,level);paired=budget(caster,level,True)
    if not full or full[0]<5:return []
    repeat=bool(paired and paired[0]>=5)
    # The lone fifth-level slot at a half-caster's level 17/18 can pay one
    # encounter. One minute of concentration is not automatically two encounters.
    rank=paired[0] if repeat else full[0]
    mod=mod_for(cls,level,spec);pb=proficiency(level)
    own=owner_action(cls,level,near,mod)
    results=[]
    for huge in range(mod//3+1):
        for large in range((mod-3*huge)//2+1):
            small=mod-2*large-3*huge
            units=group_attacks(rank,mod,large,huge,mod,pb)
            condition=int(bool(large or huge))
            for prepared in (False,True):
                # If no prop is waiting at the target, dropped small objects
                # moving 30ft cannot strike a foe 60ft away on their first turn.
                for distant in ((False,True) if not near and not condition and not prepared else (False,)):
                    reach=5 if near else 60 if condition or prepared or distant else 35
                    rows=[]
                    for turn in range(3):
                        owner=[own] if turn or prepared else []
                        row=owner+(units if turn or not distant else [])
                        rows.append(row)
                    profile=f"{small}小／{large}大／{huge}巨"
                    timing="已活化" if prepared else "远端首轮赶路" if distant else "冷启"
                    special=max(condition,int(prepared),2*int(not repeat))
                    results.append(Route(f"变化专家·活化物件（{profile}，{timing}）", rows,
                              Access(spend=int(not repeat),special=special),reach,
                              f"以{rank}环和一个专注活化未穿戴、未持用、未固定的非魔法物件，至多{mod}点。"
                              "首轮施法需完整动作，每轮花附赠共同命令；构装体只在自己紧随的回合挥击。"
                              +("大型或巨型道具必须在现场。" if condition else "小物件可由本人预先放开。")
                              +("两场均有实际可用法位。" if repeat else "仅有一枚合格法位，单场压力见证，正式两战权重为零。"),
                              "施法",conc=True))
    return results


def spike_drag(cls,level,lane,spec=None,*,augmented=True):
    """Explicit conditional sensitivity for movement turned into HP loss."""
    if lane!="close_sustained" or not available(cls,level,spec,"Spike Growth"):return []
    pool=budget(slot_owner(cls,spec),level,True)
    if not pool or pool[0]<2:return []
    rank=pool[0];speed=30;path=30
    extra=drag_damage_dice(speed,speed_bonus("Spike Growth",rank),path) if augmented else 0
    first=auto(dice(6+extra,4),ongoingTick=True)
    later=auto(dice(12,4),ongoingTick=True)
    return [Route("变化专家·荆棘丛生拖行" if augmented else "对照·荆棘丛生拖行",
                  [[first],[later],[later]],Access(1,special=2),5,
                  f"已有合格擒抱，受害者在荆棘内、本人沿外沿普通地面移动，目标不逃脱，确有30尺路径。首轮本人{rank}环施法，"
                  "每5尺真实拖行造成2d4。后两轮用疾走而非法术动作，从自身30尺速度得60尺总移动，可各拖30尺。"
                  "此情景只给单目标；预先贴身、目标大小、擒抱与边缘路径均须成立。",
                  "施法",conc=True)]


def frost_armor(cls,level,lane,spec):
    # XPHB Armor survives a change in the SOURCE of THP. Enemy attacks on
    # their turn have no place in the character's own first-turn burst.
    if cls!="Warlock" or level<7 or lane!="close_sustained":return []
    pool=slots("Warlock",level)
    if len(pool)<2:return []
    rs=self_form(cls,level,lane,spec,"Polymorph",4,"变形术",extra_spells=("Polymorph",))
    ape=next((r for r in rs if r.name=="变形术·巨猿／攻击动作（冷启）"),None)
    if ape is None:return []
    rank=pool[1]
    # One real enemy melee hit per turn is a named stress input. The two
    # different slots are spent on different turns, with pre-cast Armor.
    cold=auto([],5*rank,retaliation=True,ongoingTick=True)
    return [ape.variant(name="变化专家·阿嘉西斯之铠＋巨猿（受击条件）",
                        turns=[t+[cold] for t in ape.turns],access=Access(1,special=2),
                        ledger=f"提前一回合以{rank}环契约位施铠，本回合另付一位变巨猿。每个敌方回合实际一次近战命中，"
                        f"铠甲仍有临时HP、目标无冷抗时才反伤{5*rank}。巨猿168临时HP替换而非叠加。"
                        "两场不假设再有两位或持续可受击，仅为单场／条件压力展示。")]


def transmutation_adept_routes(cls,lv,lane,spec=None):
    """Extra candidates for this feat's build only. Never grants True Polymorph."""
    if not transmutation_weight(cls,lv,spec):return []
    caster=slot_owner(cls,spec)
    pool=slots(caster,lv)
    if not pool:return []
    out=[]
    if pool[0]>=4 and not available(cls,lv,spec,"Polymorph"):
        for route in self_form(cls,lv,lane,spec,"Polymorph",4,"变形术",extra_spells=("Polymorph",)):
            out.append(route.variant(name="变化专家／"+route.name,ledger=route.ledger+
                       " AU通用专长始终准备；实际四环以上法位施放。没有兼容祈唤的每日一次限制。"))
    if pool[0]>=5 and not available(cls,lv,spec,"Animate Objects"):
        out+=objects(cls,lv,lane,spec)
    out+=spike_drag(cls,lv,lane,spec)+frost_armor(cls,lv,lane,spec)
    return out
