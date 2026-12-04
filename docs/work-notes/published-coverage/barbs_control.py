"""D20 responses in isolated functional probes. No prior hostile roll is invented."""
from functools import lru_cache
from fractions import Fraction
from barbs_profiles import SPELL, normalize_sheet_data, prepared_choices


def has_prepared(card):
    if card.cls=="Ref":return False
    if hasattr(card,"sheet_data"):
        vals=normalize_sheet_data(card,card.sheet_data)
        normal,always,free,_,_,_,once=vals
        return SPELL in set(normal)|set(always)|set(free)|set(once)
    always=card.extra[0]|card.extra[1] if hasattr(card,"extra") else set()
    return SPELL in always or SPELL in prepared_choices(card.cls,card.lv,card.sheet,card.known,always)


@lru_cache(None)
def incoming(t,ac,hp,shield,barbs):
    """One observed attack total: a single available reaction, no advance knowledge of damage."""
    from mechanics import dice
    bonus=(4,7,10,13)[t-1]
    flat=(3,5,7,9)[t-1]
    survives=[Fraction(1),*(sum(p for x,p in dice(t*k,8,flat) if x<hp) for k in (1,2))]
    def hit(face):
        return 2 if face==20 else int(face!=1 and face+bonus>=ac)
    total=0
    for face in range(1,21):
        best=survives[hit(face)]
        if hit(face) and face!=20 and face+bonus<ac+5 and shield:best=1
        if hit(face) and barbs:
            chance=sum(survives[hit(min(face,second))] for second in range(1,21))/20
            best=max(best,chance)
        total+=best
    return Fraction(total,20)


def withstand(card,prepared,before,*,distance=30,visible=True,mode="on",eligible=None):
    """Return a mechanics.R compatible outcome after portfolio competition on survival A."""
    if mode!="on" or not visible or distance>60 or not (has_prepared(card) if eligible is None else eligible):return before
    extra=getattr(card,"extra",((),(),(),()))
    built_free=SPELL in extra[1]
    if not any(card.slots) and not built_free:return before
    from mechanics import R
    life=(card.hp+3)//4
    shield=bool(card.access("Shield") or "cube" in card.gear)
    candidates=[incoming(card.t,card.ac,life,shield,True)]
    if prepared:
        if card.lay:candidates.append(incoming(card.t,card.ac,min(card.hp,life+5*card.lv),shield,True))
        armor=card.access("Armor of Agathys")
        if armor and (sum(card.slots)>=2 or armor in ("子职免槽","宗主")):
            candidates.append(incoming(card.t,card.ac,life+5*card.rank,shield,True))
    value=max(candidates)
    return R(value,"视距内一次来袭，按实到命中选护盾或银光锐语，重击另算") if value>before.p else before


def concentration_series(attacks,con_bonus,*,barbs_uses=1):
    """Chance of breaking concentration across actual damage rolls, each given as (damage,probability)."""
    from mechanics import check
    states={barbs_uses:Fraction(1)}
    for outcomes in attacks:
        after={}
        for uses,w in states.items():
            for damage,p in outcomes:
                if damage<=0:
                    after[uses]=after.get(uses,0)+w*p
                    continue
                success=check(min(30,max(10,damage//2)),con_bonus)
                remaining=uses-1 if uses else 0
                after[remaining]=after.get(remaining,0)+w*p*(success**2 if uses else success)
        states=after
    return 1-sum(states.values())
