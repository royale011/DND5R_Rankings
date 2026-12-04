"""FRHoF p.41: damage from one's own radiant spell, one damage roll per turn."""
from functools import lru_cache
import re
from ..model import dice, spell_data, turret_levels
from .adoption import dice_size


@lru_cache(None)
def _radiant_spells():
    return frozenset(name for name,(record,_) in spell_data().items()
                     if "radiant" in record.get("damageInflict", ()))


@lru_cache(None)
def _scribe_pages():
    pages={}
    for name,(record,owners) in spell_data().items():
        if "Wizard" in owners and name in _radiant_spells() and record["level"]:
            pages.setdefault(record["level"],name)
    return pages


def _source(route,event,round_index,spec):
    if (event.get("pet") or event.get("classCompanion") or event.get("markOnly") or
            route.portable_area or route.loadout in ("独立物品","形态")):
        return None
    name=event.get("castSpell")
    if name in _radiant_spells():
        return name
    # Some effects list radiant spells as *possible* damage drawn from a random
    # table. A spell that actually chose one of the six chromatic elements has
    # no radiant roll. Never infer radiant damage from the class or school.
    if name=="Chromatic Orb":
        return None
    label=route.name
    if name and spec and spec.cls=="Wizard" and spec.short=="Scribes" and not route.access.gear:
        match=re.search(r"[（(](\d+)环[）)]",label)
        owner=spell_data().get(name)
        if match and owner and owner[0]["level"] and "Wizard" in owner[1]:
            slot=int(match[1])
            page=_scribe_pages().get(slot)
            if page and page!=name:
                return f"觉醒法术书／{page}（{slot}环）"
    if name:
        return None
    # Unannotated older routes declare precisely which attack belongs to which
    # spell. The other attacks of an Attack action, companions, and Haste shots
    # do not receive this bonus merely for being in the same turn.
    weapon=event.get("weapon") in ("main","off","unarmed")
    if weapon and event.get("cantrip") and "克敌" in label:
        return "True Strike"
    if weapon and event.get("cantrip") and "T4 毕格比之手＋近战戏法" in label:
        return "True Strike"
    if weapon and "至圣斩" in label and event.get("first"):
        return "Divine Smite"
    if weapon and "神恩" in label and any(die[1]==4 for die in event.get("dice",()) if die):
        return "Divine Favor"
    if "魂灵环绕" in label and event["kind"]=="attack" and not event.get("pet"):
        return "Spirit Shroud"
    if weapon:return None
    if any(t in label for t in ("咒火闪焰","Spellfire Flare")) and event["kind"]=="attack" and not event.get("cantrip"):
        return "Spellfire Flare"
    if ("圣火术" in label or label=="Sacred Flame") and event["kind"]=="save" and event["stat"]=="dex":
        return "Sacred Flame"
    if ("光导箭" in label or label=="Guiding Bolt") and event["kind"]=="attack":
        return "Guiding Bolt"
    if label=="Word of Radiance" and event["kind"]=="save":
        return "Word of Radiance"
    return None


def _hit_dice(cls,level,repeatable):
    # Retain half the Hit Dice for recovery and split the rest over two ordinary
    # encounters. A declared one-fight burst may use both dice immediately.
    available=min(6,level//4) if repeatable else min(2,level)
    if cls=="ValorTurret":
        fighter,warlock,bard=turret_levels(level)
        tens=min(available, fighter//2 if repeatable else fighter)
        eights=min(available-tens, (warlock+bard)//2 if repeatable else warlock+bard)
        return [10]*tens+[8]*eights
    side=12 if cls=="Barbarian" else dice_size(cls)
    return [side]*available


def spellfire_routes(cls,lv,lane,base,spec=None):
    """Return the conditional loadout, after the caller has priced the general feat."""
    if lv<4:return list(base)
    out=list(base)
    for r in base:
        ident=tuple(tuple(_source(r,e,i,spec) for e in tr) for i,tr in enumerate(r.turns))
        if not any(any(tr) for tr in ident):continue
        reserve=_hit_dice(cls,lv,lane.endswith("sustained") or not r.access.spend)
        if not reserve:continue
        seq=[]
        used=[]
        for tr,spells in zip(r.turns,ident):
            row=[]
            allocation=reserve[:2]
            triggered=False
            for e,src in zip(tr,spells):
                if src and allocation:
                    # Attach to all eligible hit attempts until one hits; the JS
                    # resolver's spellBonusSpent flag limits the total per turn.
                    bonus=[]
                    for side in allocation:
                        if bonus and bonus[-1][1]==side:bonus[-1][0]+=1
                        else:bonus+=dice(1,side)
                    e=dict(e,oneRollRider=e.get("oneRollRider",[])+bonus,oneRollRiderCrit=False)
                    triggered=True
                    if src not in used:used.append(src)
                row.append(e)
            if triggered:reserve=reserve[len(allocation):]
            seq.append(row)
        out.append(r.variant(name="咒火专家／"+r.name,turns=seq,ledger=r.ledger+
            " 咒火燎原适用于本人所施的"+"、".join(used)+"。每回合至多一掷加至多两枚实际生命骰，已给恢复及第二场留量；加值不随重击翻倍。"))
    return out
