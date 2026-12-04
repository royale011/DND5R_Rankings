"""Apply a teammate's already-established target condition to the recipient's route.

Allocation, initiative, the ally's hit/save, concentration and survival of the
effect belong to the scenario weights. Nothing here credits allied damage or
gives the recipient another action. Indices refer to the original victims,
including in a shared damage roll or a bouncing Chromatic Orb.
"""
from dataclasses import dataclass
from itertools import product
from math import prod


@dataclass(frozen=True)
class SupportEffect:
    name: str
    save: str | None
    requires_sight: bool = False
    restrained: bool = False
    single: bool = False
    next_roll: bool = False
    physical_save_failure: bool = False
    nearby_critical: bool = False
    falls_prone: bool = False
    all_save_disadv: bool = False
    attack_advantage: bool = True
    single_round: bool = False


EFFECTS = {
    "shining": SupportEffect("闪耀斩", None, single=True),
    "faerie": SupportEffect("妖火", "dex", requires_sight=True),
    "entangle": SupportEffect("纠缠术", "str", restrained=True),
    "web": SupportEffect("蛛网术", "dex", restrained=True),
    "wolf": SupportEffect("兽心狼灵", None),
    "grave": SupportEffect("往墓之途", None, single=True, all_save_disadv=True, attack_advantage=False, single_round=True),
    "blinding": SupportEffect("目盲", None, single=True),
    "guiding": SupportEffect("光导箭", None, single=True, next_roll=True),
    "paralyzed": SupportEffect("麻痹", None, physical_save_failure=True, nearby_critical=True),
    "stunned": SupportEffect("震慑", None, physical_save_failure=True),
    "unconscious": SupportEffect("昏迷", None, physical_save_failure=True, nearby_critical=True, falls_prone=True),
}
ALIASES = {"Shining Smite":"shining","Faerie Fire":"faerie","Entangle":"entangle","Web":"web",
           "shining_smite":"shining","faerie_fire":"faerie","Guiding Bolt":"guiding","guiding_bolt":"guiding",
           "Blinding Smite":"blinding","blinding_smite":"blinding","Wolf":"wolf","Path to the Grave":"grave","坟墓之路":"grave",**{e.name:key for key,e in EFFECTS.items()}}


def support_effect(mechanism):
    return EFFECTS[ALIASES.get(mechanism,mechanism)]


def coverage_outcomes(mechanism, eligible_targets, success):
    """Mutually exclusive target masks conditional on the ally acting in time.

    For Shining Smite pass the one intended target and the probability of at
    least one eligible hit. For a group save, pass the actually exposed targets
    and their individual failure probabilities, including any immunity/LR.
    Empty masks retain the original routine. No party/adoption prior is built in.
    """
    entries=tuple(eligible_targets)
    effect=support_effect(mechanism)
    if len(entries)!=len(set(entries)) or effect.single and len(entries)>1:
        raise ValueError("每个真实目标只能登记一次，单目标法术需预先选定一个目标")
    chances=([success]*len(entries) if isinstance(success,(int,float)) else list(success))
    if len(chances)!=len(entries) or any(not 0<=p<=1 for p in chances):
        raise ValueError("须提供每名目标的命中或豁免失败概率")
    for states in product((False,True),repeat=len(entries)):
        weight=prod(p if affected else 1-p for p,affected in zip(chances,states))
        if weight:
            yield tuple(t for t,affected in zip(entries,states) if affected),weight


def _save_condition(event, targets, effect):
    stat=event.get("stat")
    first=event.get("target",0)
    covered=[n for n in range(first,first+event.get("targets",1)) if n in targets]
    if effect.physical_save_failure and stat in ("str","dex"):
        mask=sum(1<<n for n in covered)
        old=event.get("teamAutoFailMask",0)
        return dict(event,teamAutoFailMask=old|mask) if mask & ~old else event
    if not effect.all_save_disadv and not (effect.restrained and stat=="dex") or event.get("saveDisadv"):return event
    # A rule that fixes the sole victim's save already settles its probability.
    if event.get("firstSaveFailProbability") is not None:
        covered=[n for n in covered if n!=0]
    if not covered:return event
    mask=sum(1<<n for n in covered)
    field="teamSaveDisadvMask" if effect.all_save_disadv else "teamDexDisadvMask"
    current=event.get("teamAutoFailMask",0)|event.get("teamDexDisadvMask",0)|event.get("teamSaveDisadvMask",0)
    return event if mask&~current==0 else dict(event,**{field:event.get(field,0)|mask})


def _affected_event(event, targets, effect, nearby, prone_immune):
    kind=event.get("kind")
    if kind=="save":return _save_condition(event,targets,effect)
    if kind!="attack":return event
    victim=event.get("target",0)
    changed=event
    if effect.next_roll:
        victims=(range(min(event.get("targets",1),1+event.get("maxLeaps",0))) if event.get("orbDice") else (victim,))
        mask=sum(1<<t for t in victims if t in targets)
        if mask:changed=dict(event,teamNextAdvMask=mask|event.get("teamNextAdvMask",0))
    elif effect.attack_advantage and not event.get("noAdv") and (not effect.requires_sight or event.get("attackerCanSee",True)):
        if event.get("orbDice"):
            victims=range(min(event.get("targets",1),1+event.get("maxLeaps",0)))
            mask=sum(1<<t for t in victims if t in targets)
            old=event.get("teamAttackAdvMask",0)
            if mask & ~old and (not event.get("edge") or event.get("disadv")):
                changed=dict(changed,teamAttackAdvMask=old|mask)
        elif victim in targets and not event.get("teamAttackAdvantage") and (not event.get("edge") or event.get("disadv")):
            changed=dict(changed,teamAttackAdvantage=True)
    if effect.nearby_critical or effect.falls_prone:
        victims=(range(min(event.get("targets",1),1+event.get("maxLeaps",0))) if event.get("orbDice") else (victim,))
        for t in victims:
            if t not in targets:continue
            within=event.get("withinFive",t in nearby)
            if within and effect.nearby_critical:
                changed=dict(changed,teamAutoCritMask=changed.get("teamAutoCritMask",0)|(1<<t))
            if not within and effect.falls_prone and t not in prone_immune:
                changed=dict(changed,teamProneDisadvMask=changed.get("teamProneDisadvMask",0)|(1<<t))
    if event.get("link"):
        linked=_affected_event(event["link"],targets,effect,nearby,prone_immune)
        if linked is not event["link"]:changed=dict(changed,link=linked)
    # On-hit Dexterity saves e.g. a Monk's Open Hand are against the creature
    # struck. The rider is not by itself a second attack.
    if effect.restrained and victim in targets:
        if event.get("topple") and event.get("toppleStat")=="dex" and not event.get("teamToppleDisadv"):
            changed=dict(changed,teamToppleDisadv=True)
        if event.get("onceBonus"):
            value=event["onceBonus"]
            riders=value if isinstance(value,list) else [value]
            updated=[dict(r,teamDexDisadvMask=1<<victim) if isinstance(r,dict) and r.get("stat")=="dex" and r.get("dc") and not r.get("saveDisadv") else r for r in riders]
            if updated!=riders:changed=dict(changed,onceBonus=updated if isinstance(value,list) else updated[0])
    if effect.all_save_disadv and victim in targets:
        if event.get("topple") not in (None,True):
            changed=dict(changed,teamToppleDisadv=True)
        if event.get("stun") or event.get("deathStrike"):
            changed=dict(changed,teamRiderSaveDisadv=True)
        if event.get("onceBonus"):
            val=event["onceBonus"]
            src=val if isinstance(val,list) else [val]
            upd=[dict(r,teamSaveDisadvMask=r.get("teamSaveDisadvMask",0)|1<<victim)
                 if isinstance(r,dict) and r.get("dc") and r.get("stat") and not r.get("saveDisadv") else r for r in src]
            if upd!=src:changed=dict(changed,onceBonus=upd if isinstance(val,list) else upd[0])
    if effect.physical_save_failure and victim in targets:
        if event.get("topple") and event.get("toppleStat","con") in ("str","dex"):
            changed=dict(changed,teamToppleAutoFail=True)
        if event.get("onceBonus"):
            value=event["onceBonus"]
            riders=value if isinstance(value,list) else [value]
            updated=[dict(r,teamAutoFailMask=1<<victim) if isinstance(r,dict) and r.get("stat") in ("str","dex") and r.get("dc") else r for r in riders]
            if updated!=riders:changed=dict(changed,onceBonus=updated if isinstance(value,list) else updated[0])
    return changed


def _guiding_can_help(route,targets,rounds):
    """Even a miss, an intrinsically advantaged attack or a yielded advantage consumes the bolt."""
    for i,turn in enumerate(route.turns):
        if i not in rounds:continue
        for e in turn:
            if e.get("kind")!="attack":continue
            victim=e.get("target",0)
            if e.get("orbDice"):
                attempted=set(range(min(e.get("targets",1),1+e.get("maxLeaps",0)))) & targets
            else:attempted={victim} & targets
            if not attempted:continue
            if not e.get("noAdv") and not e.get("edge") and not e.get("teamAttackAdvantage"):
                return True
            conditional=(any(k.startswith("if") or k.startswith("when") for k in e)
                         or any(k in e for k in ("tableFace","choiceFace","recharge","triggerChance")))
            if victim in attempted and not conditional:return False
    return False


def with_advantage(route, lane, mechanism, target_count, *, affected_targets=None, active_rounds=None,
                   within_five=None, prone_immune_targets=()):
    """Condition on these targets being affected in these 0-based round windows.

    Common group assumptions may use the four positional arguments. For actual
    per-victim saves, pass a subset from coverage_outcomes. A failed cast or a
    route already possessing all benefits returns None. Weapon tags, original
    target identities, own investment, and the action-cost flags are preserved.
    """
    if type(target_count) is not int or not 1<=target_count<=3:
        raise ValueError("本模型使用1至3个目标")
    if not lane.endswith("aoe") and target_count!=1:
        raise ValueError("单目标分项只能使用一名敌人")
    effect=support_effect(mechanism)
    default=range(1 if effect.single else target_count)
    targets=frozenset(default if affected_targets is None else affected_targets)
    if any(type(t) is not int or not 0<=t<target_count for t in targets) or (effect.single and len(targets)>1):
        raise ValueError("目标覆盖与本条件分支不符")
    default_rounds=range(min(1,len(route.turns)) if effect.single_round else len(route.turns))
    rounds=frozenset(default_rounds if active_rounds is None else active_rounds)
    if any(type(r) is not int or not 0<=r<len(route.turns) for r in rounds):
        raise ValueError("回合窗口越界")
    if not rounds or not targets:return None
    if effect.next_roll and not _guiding_can_help(route,targets,rounds):return None
    # A 10- or 15-foot capability does not prove that its user stands within
    # 5 feet. Individual events can specify withinFive for a remotely directed
    # melee companion, independently of the character's own position.
    if within_five is None:within_five=lane.startswith("close") and route.reach<=5
    nearby=(set(range(target_count)) if within_five else set()) if isinstance(within_five,bool) else set(within_five)
    prone_immune=set(prone_immune_targets)
    if not (nearby|prone_immune)<=set(range(target_count)):raise ValueError("目标距离或免疫对象越界")
    turns=[[_affected_event(e,targets,effect,nearby,prone_immune) for e in tr] if i in rounds else tr for i,tr in enumerate(route.turns)]
    if effect.all_save_disadv and any(e.get("burn") for tr in route.turns for e in tr):
        # The ongoing burn saves at round end, even on turns with no new hit.
        mask=sum(1<<t for t in targets)
        for i in rounds:
            turns[i]=[*turns[i],{"kind":"auto","dice":[],"flat":0,"teamBurnSaveDisadvMask":mask}]
    if turns==route.turns:return None
    share="、".join(str(t+1) for t in sorted(targets))
    ticks="、".join(str(i+1) for i in sorted(rounds))
    return route.variant(name=route.name+"／队友"+effect.name,turns=turns,
                         ledger=route.ledger+f" 队友{effect.name}已生效：第{ticks}回合、目标{share}，只归因本人原有路线的数值。")

def with_heightened_spell(route, spell, target, event_positions, target_count):
    """Give one target disadvantage on saves against one identified casting.

    The caller must pay 2 Sorcery Points and a legal Metamagic choice for this
    cast. Enumerating the event coordinates is intentional: casting the same
    spell again is a new outlay. Later saves of one ongoing casting can be
    supplied. No other party member's spells inherit this choice.
    """
    if not 0<=target<target_count:raise ValueError("升阶法术的受术目标越界")
    positions=set(event_positions)
    if not positions:return None
    turns=[list(t) for t in route.turns]
    changed=False;instances=set()
    for turn,idx in sorted(positions):
        if not (0<=turn<len(turns) and 0<=idx<len(turns[turn])):
            raise ValueError("升阶法术事件位置越界")
        event=turns[turn][idx]
        if event.get("castSpell")!=spell or event.get("pet"):
            raise ValueError("升阶法术须绑定本人这一次施法的已标记事件")
        if event.get("castId") is not None:instances.add(event["castId"])
        save_event=event if event["kind"]=="save" else event.get("link",{})
        if save_event.get("kind")!="save":continue
        start=save_event.get("target",0);stop=min(target_count,start+save_event.get("targets",1))
        if not start<=target<stop or save_event.get("saveDisadv"):continue
        bit=1<<target
        if save_event.get("teamAutoFailMask",0)&bit or (save_event.get("teamSaveDisadvMask",0)|save_event.get("teamDexDisadvMask",0))&bit:continue
        if target==0 and save_event.get("firstSaveFailProbability") is not None:continue
        revised=dict(save_event,teamSaveDisadvMask=save_event.get("teamSaveDisadvMask",0)|bit)
        turns[turn][idx]=revised if save_event is event else dict(event,link=revised)
        changed=True
    if len(instances)>1:raise ValueError("每次施法的升阶费用独立支付")
    if not changed:return None
    return route.variant(name=route.name+"／升阶法术",
                         ledger=route.ledger+f" 本人以2术法点为这一次{spell}选定目标{target+1}。",
                         turns=turns)
