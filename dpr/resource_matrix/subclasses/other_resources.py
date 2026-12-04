"""Mutually exclusive epic boons and unique-artifact stress projections."""
from dataclasses import replace
from ..model import Access, Route, attack, dice, proficiency, primary, repeated

def overload(level,routes):
    """One slotted spell per initiative, replacing Boon of Combat Prowess."""
    if level<19:raise ValueError("史诗恩惠要求19级")
    routes=[r for r in routes if "暴龙" not in r.name or "双" not in r.name]
    out=[r.variant(boon=False) for r in routes]
    for r in routes:
        if r.access.gear or r.portable_area or (r.loadout=="本职形态" and not r.boon):continue
        for index,turn in enumerate(r.turns):
            names={e["castSpell"] for e in turn if e.get("castSpell") and not e.get("pet")}
            from ..model import spell_data
            for name in sorted(names):
                if spell_data()[name][0]["level"]<1:continue
                if index and ("自行维持" in r.name or "＋武器戏法" in r.name):continue
                def floor_dice(e):
                    if e.get("castSpell")!=name or e.get("orbDice"):return e
                    def floors(pool):
                        return [[n,face,max(3,old[0] if old else 1)] for n,face,*old in pool]
                    return dict(e,dice=floors(e.get("dice",[])))
                tr=list(r.turns);tr[index]=[floor_dice(e) for e in turn]
                if tr!=r.turns:
                    out.append(r.variant(name="爆发法能恩惠／"+r.name,turns=tr,boon=False,
                        ledger=r.ledger+" 19级改选AU史诗恩惠，每先攻仅一次；同一法术的1、2视为3。"))
    return out

def artifact_routes(cls,level,lane,weapon_sheet=None):
    """No assumed chance of owning Azeroth's unique, story-bound artifact.
    A separately visible sacrifice/world-specific projection still gets measured."""
    if level<17 or not lane.startswith("close") or lane.endswith("aoe"):return []
    if cls not in ("Fighter","Barbarian","Paladin","Ranger","EldritchKnight"):return []
    n=1+(level>=5)+(cls in ("Fighter","EldritchKnight") and level>=11)+(cls in ("Fighter","EldritchKnight") and level>=20)
    mod=primary(level)+2*(cls=="Barbarian" and level==20)
    pb=proficiency(level)
    rider=dice(1,8) if cls=="Paladin" and level>=11 else []
    gwf=cls in ("Fighter","EldritchKnight")
    heavy_bonus=pb
    if weapon_sheet is not None:
        mod=weapon_sheet["ability_mod"]
        gwf="GWF" in weapon_sheet["styles"]
        heavy_bonus=pb if "GWM" in weapon_sheet["feats"] else 0
    e=attack(dice(2,6,3 if gwf else 1)+dice(2,12)+rider,
             mod+3+heavy_bonus+(4 if cls=="Barbarian" else 0),pb+mod+3,edge=cls=="Barbarian",
             graze=mod,weapon="main")
    base=[e]*n
    actions=base if lane.endswith("sustained") else base*(2 if cls in ("Fighter","EldritchKnight") else 1)
    return [Route("霜之哀伤／萨拉迈尼·神器专场",repeated(base) if lane.endswith("sustained") else [actions],
            Access(1,0,2,0,2),5,"WoW同调巨剑+3、每击2d12。选其中一把；不假设同时持两件。神器剧情取得另列。","专属神器")]
