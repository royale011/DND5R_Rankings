"""Scope corrections whose exact printed prerequisites differ from a legacy class name."""
from __future__ import annotations
from contextlib import contextmanager
from dataclasses import replace
from unittest.mock import patch

NECRO="Wizard/Necromancer/AU"
THEURGY="Wizard/Theurgy/Arcana Domain/AU"
REVISION="AU-source/3-hp-cost+initial-spell-save/1"

def relevant(who,level):
    return who==NECRO and level>=13 or who==THEURGY and level>=3

@contextmanager
def magen_cost(who,level):
    if who!=NECRO or level<13:
        yield
        return
    from dpr.resource_matrix.subclasses import magen
    # The old calculator tests the short name. Only the PHB class feature
    # Inured to Undeath waives the cost; the AU source has no such feature.
    prob=magen.preparation;routes=magen.routes
    def paid(spec):
        return replace(spec,short="AU Necromancer (normal HP cost)") if spec and spec.key==NECRO else spec
    def pre(cls,lv,spec,variant,option="ordinary"):
        return prob(cls,lv,paid(spec),variant,option)
    def menu(cls,lv,lane,spec,base,option="ordinary"):
        return routes(cls,lv,lane,paid(spec),base,option)
    with patch.object(magen,"preparation",pre),patch.object(magen,"routes",menu):
        yield


def arcana_modifications(card,lane,ports):
    from dpr.resource_matrix.model import Access
    from official_damage_barbs_actions import spell
    if card.key!=THEURGY or card.lv<3:return []
    count=1+int(card.lv>=6)+int(card.lv>=18)
    result=[]
    for original in ports:
        if original.access.gear or original.access.allies or original.deploy or original.portable_area:
            continue
        if any(x in original.name for x in ("顽强法术","神圣奥能","Tenacious","Divine Arcana","Fortifying Spell")):continue
        positions=[]
        for i,turn in enumerate(original.turns):
            for j,event in enumerate(turn):
                if event.get("kind")!="save" or event.get("pet") or event.get("simulacrumActor") or event.get("deployedActor"):continue
                if not (spell(event) or original.loadout=="施法" or event.get("cantrip")):continue
                if event.get("offTurn") or event.get("targetEnd") or event.get("savePenaltyDie") or event.get("firstSaveFailProbability") is not None:continue
                if i and original.conc:continue  # no second use on a continued casting or the same target's later saves
                if any(event.get(key) for key in ("noSight","hiddenTarget","totalCover","sccAutomatic")):continue
                positions.append((i,j));break
        if not positions:continue
        for spend in (original.access.spend,1):
            repeated=not spend or lane.endswith("sustained")
            low=count//2 if repeated else count
            high=(count+1)//2 if repeated else count
            seq=[list(t) for t in original.turns]
            for k,(i,j) in reversed(list(enumerate(positions))):
                if k>=high:continue
                e=seq[i][j];marked=dict(e,savePenaltyDie=6)
                if k>=low:
                    cond={"tableKey":"theurgy_channel_two_fights","tableSides":2}
                    seq[i][j:j+1]=[dict(marked,tableFace=1,**cond),dict(e,tableFace=2,**cond)]
                else:seq[i][j]=marked
            if seq==original.turns:continue
            result.append(original.variant(name=original.name+"／Tenacious Spell（一道初次豁免）",turns=seq,
                         access=replace(original.access,spend=max(spend,original.access.spend)),
                         ledger=original.ledger+" 选择改变魔法时预留一次引导，与神圣奥能/强化法术共池。只对一名可见目标的该道法术首次成功豁免扣1d6。"))
    return result
