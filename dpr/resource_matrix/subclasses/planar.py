"""Pre-acquired planar aid. One real, independent creature per deployment.

The caller prices deploy once with planar_weights. None of these actions occurs
on the owner's turn. Negotiation, the binding save and a willing Gate contact
have already been paid in the deployment probability; never roll them again here.
"""
from dataclasses import replace
from ..model import Access, Route, attack, auto, dice, primary, save, targets
from ..opportunity import universal
from .planar_weights import METHODS, capabilities, creature, planar_weights
from .planar_opportunity import unit_opportunity


def _initiative(name):
    m=creature(name)
    bonus=(m["dex"]-10)//2
    return bonus + m.get("initiative",{}).get("proficiency",0)*(2+(int(m["cr"])-1)//4)


def _actor(events,name,cls):
    # Benchmark caster DEX 14 except the DEX 16 Valor holdout (not a candidate).
    # The caster's actual initiative can be substituted without changing its source.
    return [dict(e,pet=True,deployedActor=True,planarSpecies=name,
                 npcId=name,npcInitiative=_initiative(name),ownerInitiative=2) for e in events]


def planar_actor_turn(method,cls,lane,round_index=0,species=None):
    """One actual stat-block turn; the two parties to an Ally contract are alternatives."""
    if lane.endswith("burst"):return []
    area=lane.endswith("aoe")
    near=lane.startswith("close")
    count=(2 if near else 3) if area else 1
    if method=="binding":
        name=species or ("Felguard" if cls=="Warlock" else "Salamander")
    elif method=="ally" and not species:
        # One of two patrons actually supplies, negotiates, and agrees. The same
        # draw identifies the envoy throughout the encounter, even when only the
        # Dao has a genuine AoE. A Deva's two mace attacks do not become area damage.
        joint=[]
        for face,name in enumerate(("Deva","Dao"),1):
            callbacks=planar_actor_turn(method,cls,lane,round_index,name)
            joint.extend(dict(e,tableSides=2,tableFace=face,tableKey="誓盟使者") for e in callbacks)
        return joint
    else:name=species or "Planetar"
    if name=="Salamander":
        # Escort already deployed at the front of the group. A 30-ft approach
        # reaches the 20-ft formation. At the 60-ft endpoint allow only the
        # pre-agreed forward scout (part of the encounter-availability input).
        aura=auto(dice(2,6),targets=count)
        spear=attack(dice(2,8)+dice(2,6),4,7,count=2)
        actions=[aura] if area else [spear,aura]
    elif name=="Felguard":
        if area:return []
        if near:
            # The owner stands within 5 ft of the enemy, enabling Pack Tactics.
            actions=[attack(dice(2,8)+dice(2,6),3,5,count=2,edge=True)]
        else:
            # Javelin from within 30 ft after moving. No assumed ally in melee.
            actions=[attack(dice(4,6),3,5,count=2)]
    elif name=="Deva":
        if area:return []
        actions=[attack(dice(1,6)+dice(4,8),4,8,count=2)]
    elif name=="Barbed Devil":
        if area:return []
        if near:
            actions=[attack(dice(2,6),3,6),attack(dice(2,10),3,6)]
        else:
            actions=[attack(dice(5,6),0,5,count=2)]
    elif name=="Dao":
        if near and not area:
            actions=[attack(dice(4,6),6,10,count=3)]
        else:
            # XMM p.89: each of two Earth Bursts makes the emanation on a hit
            # OR a miss; only the direct 2d8+6 needs an attack roll.
            shot=attack(dice(2,8),6,10)
            burst=save(dice(3,6),16,"dex",half=False,targets=count)
            actions=[shot,burst,shot,burst]
    elif name=="Planetar":
        if near and not area:
            actions=[attack(dice(2,6)+dice(4,8),7,12,count=3)]
        else:
            actions=[save(dice(7,6),20,"dex",targets=count) for _ in range(2)]
    else:raise ValueError(name)
    return _actor(actions,name,cls)


def _owners(base,level,lane):
    """Choose legal existing actions; the retained outsider already spans a rest."""
    from ..engine import rough
    from dpr.area_routing import alternative_group
    strongest={}
    for route in base:
        condition=getattr(route,"conditions","")
        if not condition and (route.access.gear or route.access.allies or route.access.build or route.access.special):
            continue
        if route.deploy or route.portable_area or universal(route) or route.loadout in ("形态","独立物品"):
            continue
        if not any(route.turns):continue
        # Only class-attributed local actions qualify a coupled near routine;
        # a caster staying 60 feet away can instead use the ranged deployment.
        if lane.startswith("close") and route.reach>15:continue
        group=alternative_group((route.access if condition else route.access.spend,route.reach>=60,condition),route)
        strength=rough(route,targets()[level,lane])
        if group not in strongest or strength>strongest[group][0]:
            strongest[group]=(strength,route)
    return [r for _,r in strongest.values()]


def planar_routes(cls,level,lane,spec,base):
    """Only additional routes. Deployment never changes the owner's single-turn burst."""
    if lane.endswith("burst"):return []
    native,ally,gate,wish=capabilities(cls,level,getattr(spec,"name",""))
    methods=[m for m,ok in zip(METHODS,(native or wish,ally or wish,gate)) if ok]
    if not methods:return []
    owners=_owners(base,level,lane)
    n=3 if lane.endswith("sustained") else 1
    if not lane.startswith("close"):
        owners=owners+[Route("保留本人行动",[[] for _ in range(n)],Access(),60,
                "本人此窗口保留主动作，只有独立行动者贡献伤害。","部署",occupied=0.)]
    out=[]
    for method in methods:
        actor=planar_actor_turn(method,cls,lane)
        if cls=="Wizard" and getattr(spec,"short","") in ("War","Chronurgy"):
            actor=[dict(e,ownerInitiative=2+primary(level)) for e in actor]
        if not actor:continue
        if method=="binding":
            who="邪能卫士" if cls=="Warlock" else "火蜥蜴"
            label="异界誓缚·"+who
            note="上一准备日已取得真实实体并完成誓缚，时限、材料、引导与成功魅力豁免的成本见部署表。"
        elif method=="ally":
            label="异界誓盟·实际接受的使者"
            note="已与派来的天神使徒／土巨灵谈妥一日等值任务，覆盖一次长休和两战；两种使者各半，同一场不切换。"
        else:
            label="异界之门·预先同意的星天神使"
            note="五千GP可复用钻石，事前约定的实名对象恰在另一位面、领域许可；同伴因门抵达。"
        for r in owners:
            if method=="ally" and lane=="close_aoe" and r.reach<=10:
                # Earth Burst hits every creature near its point of impact.
                # The near caster must be able to keep outside that 10-foot blast.
                continue
            turns=[list(t)+[dict(e) for e in actor] for t in r.turns]
            out.append(replace(r,name=f"{label}／{r.name}",turns=turns,deploy=method,
                        unit_opportunity=unit_opportunity(method,level,lane),
                        ledger=note+" 独立先攻。 "+r.ledger))
    return out
