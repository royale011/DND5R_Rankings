"""Source-specific Simulacrum preparation and Arcana Domain sheet constraints.

The official calculator uses these probabilities and preparation constraints.
Acquisition remains independent of a combat route's damage.
"""
from dataclasses import dataclass
from math import fsum,isclose

from .resource_matrix.model import spell_data
from .resource_matrix.subclasses.crossbook import granted
from .resource_matrix.subclasses.simulacrum_sources import (
    copy_budget, methods, sim_deployment_weight, subclass_name,
)


SOURCES=("spell","boon","wish","intervention","scroll","wish_scroll")


def source_tag(source):
    if source not in SOURCES:raise ValueError(("unknown simulacrum source",source))
    return "sim_"+source


def funding_tag(way,ways):
    """Single-source builds keep their pre-existing physically identical scope."""
    legal=tuple(ways)
    if way not in legal or len(set(legal))!=len(legal):
        raise ValueError(("incompatible or duplicated simulacrum sources",way,legal))
    named=source_tag(way)
    return "simulacrum" if len(legal)==1 else named


def source_weights(cls,level,spec,option,variant="base"):
    """Unconditional disjoint shares. Their sum is the original cumulative share.

    The same free Illusion boon grants a permanently prepared spell and its daily
    no-slot cast. With one extant same-level copy we use that cast first; it
    still requires the 12 hours and consumable ruby. It never pays for a
    second copy in addition to the previously modeled probability.
    """
    ways=methods(cls,level,spec,option)
    if not ways:return {}
    scarce=variant in ("scarce","poor");rich=variant in ("rich","plentiful")
    market=min(.95,(.45 if level<17 else .62 if level<19 else .70)*(.52 if scarce else 1.32 if rich else 1.))
    downtime=min(.90,(.48 if level<17 else .56)*(.75 if scarce else 1.25 if rich else 1.))
    out={}
    if "boon" in ways:
        out["boon"]=market*downtime
    elif "spell" in ways:
        prepared=.68 if cls=="Wizard" else .36 if cls=="Bard" else .43
        out["spell"]=prepared*market*downtime
    def remaining():
        return 1-fsum(out.values())
    if "wish" in ways:
        prepared=(.83 if cls in ("Wizard","Sorcerer") else .63 if cls=="Bard" else
                  .60 if subclass_name(spec)=="The Genie" else .53)
        out["wish"]=remaining()*prepared*(.33 if scarce else .67 if rich else .50)
    if "intervention" in ways:
        out["intervention"]=remaining()*(.15 if scarce else .40 if rich else .27)
    if "scroll" in ways and variant!="own_only":
        offered=remaining()*(.025 if scarce else .12 if rich else .06)
        # The original total was for both scrolls. The ninth-level consumable
        # is legendary, the seventh-level one very rare. This is an explicitly
        # estimated split of that SAME supply, not a second independent drop.
        ninth_fraction=1/16 if scarce else 1/4 if rich else 1/8
        out["wish_scroll"]=offered*ninth_fraction
        out["scroll"]=offered-out["wish_scroll"]
    expected=sim_deployment_weight(cls,level,spec,option,variant)
    if not isclose(fsum(out.values()),expected,abs_tol=1e-14,rel_tol=1e-14):
        raise ValueError(("source formulas disagree with aggregate",cls,level,option,variant,out,expected))
    return {k:x for k,x in out.items() if x>0}


def funding_scopes(cls,level,spec,option,variant="base"):
    ways=methods(cls,level,spec,option)
    return {funding_tag(k,ways):p for k,p in source_weights(cls,level,spec,option,variant).items()}


def funding_weights(cls,level,spec,option,variant="base"):
    """Existing method identifier -> unconditional probability of that paid source."""
    return source_weights(cls,level,spec,option,variant)


def intervention_available(source,rests_since=None,*,required_rests=None,replica=False):
    """Chance the *maker's* normal DI has recovered after a DI-funded Wish.

    New production defaults to no intervening rests. For an explicitly older
    living copy, 2d4 can be integrated or a real rolled endpoint supplied. The
    copy itself never regenerates a spent class resource on subsequent rests.
    """
    if source not in SOURCES:raise ValueError(("unknown simulacrum source",source))
    if source!="intervention":return 1.
    if replica:return 0.
    elapsed=0 if rests_since is None else rests_since
    if not isinstance(elapsed,int) or elapsed<0:raise ValueError(("invalid elapsed Long Rests",elapsed))
    if required_rests is not None:
        if not isinstance(required_rests,int) or not 2<=required_rests<=8:
            raise ValueError(("invalid actual 2d4 rest lock",required_rests))
        return float(elapsed>=required_rests)
    return sum(a+b<=elapsed for a in range(1,5) for b in range(1,5))/16


def tag_route(route,source,ways=None):
    """Keep a physical plan in the acquisition branch which can actually fund it."""
    if route.deploy not in ("simulacrum",source_tag(source)):
        raise ValueError(("route is not a plain simulacrum route",route.deploy))
    tag=funding_tag(source,ways) if ways is not None else source_tag(source)
    return route.variant(deploy=tag)


def route_key(route,source):
    """Source-specific pruning; JS jobs for identical actual dice still share a cache."""
    return (source_tag(source),route.access,route.reach,route.loadout,route.boon,route.conc,
            route.occupied,route.portable_area,route.unit_opportunity,repr(route.turns))


def snapshot_allows(cls,level,spec,source,copy,lane):
    """Independently assign each charged cast to one remaining physical slot."""
    if source not in SOURCES:raise ValueError(("unknown simulacrum source",source))
    if copy.stage in ("donor","donor_caster"):
        # An XMM donor has its own daily actions. It did not spend the maker's slot.
        return True
    arcanum=tuple(getattr(copy,"arcanum",()))
    if copy.stage=="empty":return not (copy.slots or arcanum)
    if copy.stage not in ("used","fresh"):raise ValueError(("unknown copy stage",copy.stage))
    costs=list(copy.slots)
    if arcanum:
        if cls!="Warlock" or lane.endswith("sustained"):return False
        # Once per rank in the copied snapshot. There is never a pair of the
        # same one/day Arcanum for a sustained itinerary replayed in both fights.
        eligible={rank for rank in (6,7,8,9) if level>=2*rank-1}
        eligible-=set(getattr(copy,"spent_arcanum",()))
        if source=="wish":eligible.discard(9)
        if not set(arcanum)<=eligible or len(set(arcanum))!=len(arcanum):return False
        for rank in arcanum:
            if rank not in costs:return False
            costs.remove(rank)
    stock=sorted(copy_budget(cls,level,spec,source,copy.stage,lane.endswith("sustained")))
    for rank in sorted(costs,reverse=True):
        if not isinstance(rank,int) or not 1<=rank<=9:raise ValueError(("invalid slot cost",rank))
        match=next((i for i,held in enumerate(stock) if held>=rank),None)
        if match is None:return False
        stock.pop(match)
    return True


@dataclass(frozen=True)
class SpellUse:
    name: str
    # 'class' requires preparation; the other three are independently obtained
    # abilities, e.g. an item/innate spell or the effect duplicated through Wish.
    via: str="class"


def _uses(values):
    for value in values:
        if isinstance(value,str):value=SpellUse(value)
        if not isinstance(value,SpellUse) or value.via not in ("class","feature","item","duplicated"):
            raise ValueError(("unknown spell provenance",value))
        yield value


def route_spells(route,*,replica=None):
    """Identify explicit real spell casts, including otherwise untagged self-form costs.

    Apply this to the unmerged owner's route or the unmerged CopyPlan when
    possible. 'replica' optionally selects one actor from an already merged plan.
    Use SpellUse(..., 'item'/'feature'/'duplicated') for future non-class sources.
    """
    used=set()
    title=route.name
    if replica is not True:
        owner_title=title.split("＋拟像·",1)[0]
        if "祈愿术复制／" in owner_title:used.add(SpellUse("Wish"))
        elif "形体变化·" in owner_title:used.add(SpellUse("Shapechange"))
        elif "完全变形术·" in owner_title:used.add(SpellUse("True Polymorph"))
        if "灾厄之刃＋武器戏法" in owner_title:used.add(SpellUse("Blade of Disaster"))
    for turn in route.turns:
        for e in turn:
            is_copy=bool(e.get("simulacrumActor"))
            if replica is not None and is_copy!=replica:continue
            if not is_copy and not (e.get("selfForm") or e.get("ownerForm")) and (
                    e.get("deployedActor") or e.get("pet") or e.get("classCompanion")):continue
            name=e.get("castSpell")
            if not name or name not in spell_data():continue
            used.add(SpellUse(name,e.get("spellVia","class")))
    concentration=getattr(route,"concentration","")
    if concentration in spell_data():used.add(SpellUse(concentration))
    return frozenset(used)


def arcana_signature(level,spec,option,spells):
    """Wizard-list picks a same-level Arcana cleric really needs; None = impossible."""
    if subclass_name(spec)!="Arcana Domain":return ()
    signature={}
    data=spell_data()
    for use in _uses(spells):
        if use.via!="class":continue
        if use.name not in data:raise ValueError(("unverified spell name",use.name))
        obj,owners=data[use.name]
        rank=obj["level"]
        if rank<6 or "Cleric" in owners or granted(spec,level,use.name):continue
        if use.name=="Simulacrum" and "+simulacrum" in option:continue
        if level<17 or "Wizard" not in owners:return None
        if rank in signature and signature[rank]!=use.name:return None
        signature[rank]=use.name
    return tuple(sorted(signature.items()))


def arcana_allows(level,spec,option,source,owner_spells=(),copy_spells=(),*,donor=False):
    """Apply the one-per-level rule once to the maker and its own matching snapshot.

    A truly distinct donor contributes no demands to the maker's class sheet.
    DI->Wish is a level-20 feature, not the maker's ninth-level Wizard pick.
    A copied spell effect from ordinary Wish is not an additional class pick.
    """
    if source not in SOURCES:raise ValueError(("unknown simulacrum source",source))
    if subclass_name(spec)!="Arcana Domain":return True
    production={"spell":("Simulacrum",),"wish":("Wish",)}.get(source,())
    required=[*production,*_uses(owner_spells)]
    if not donor:required.extend(_uses(copy_spells))
    return arcana_signature(level,spec,option,required) is not None


def funded_pair(cls,level,lane,spec,option,source,owner,copy):
    """Use before final merging as well as during candidate screening."""
    if source not in methods(cls,level,spec,option):return False
    donor=copy.stage in ("donor","donor_caster")
    owner_spells=route_spells(owner);copy_spells=route_spells(copy)
    if any(s.name=="Simulacrum" for s in copy_spells):return False
    if cls=="Warlock" and source=="wish":
        # Genie's available Wish was its sole ninth-level Mystic Arcanum. The
        # owner's recovered use may cast that same Wish again, but a same-level
        # matching snapshot cannot swap in another ninth-level class selection.
        sheet=owner_spells if donor else owner_spells|copy_spells
        if any(use.via=="class" and use.name!="Wish" and spell_data()[use.name][0]["level"]==9 for use in sheet):
            return False
    return (snapshot_allows(cls,level,spec,source,copy,lane) and
            arcana_allows(level,spec,option,source,owner_spells,copy_spells,donor=donor))
