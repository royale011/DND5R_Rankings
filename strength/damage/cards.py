"""Prepare the actual character and print the joint menu used by one person, level and shelf."""
from __future__ import annotations

from dataclasses import asdict,dataclass,replace
from functools import cache,cached_property
import json
from pathlib import Path
from .store import LANES,legacy_imports,digest

@cache
def registries():
    legacy_imports()
    from extension_damage_sources import subjects
    from dpr.resource_matrix.subclasses.catalog import catalog
    from library import catalogue
    return {s.key:s for s in catalog()},subjects(),catalogue()[0]


@cache
def native(cls,lv):
    from dpr.resource_matrix import engine
    return {lane:engine.native(cls,lv,lane) for lane in LANES}


@dataclass
class Build:
    label:str
    weight:float
    cls:str
    lv:int
    ports:dict
    scopes:object
    source:str
    fee:str
    selected:bool
    choices:dict
    values:dict
    resources:dict
    sheet:object=None
    spec:object=None

    def context(self):
        if self.source=="official":
            from official_damage_barbs_actions import patched
            return patched(self.cls,self.lv,self.selected,self.fee,True)
        from official_damage_barbs_extension import context
        return context(self.sheet)


def same_actions(rows):
    """Do not combine action histories just because a summary damage number agrees."""
    unique={}
    for route in rows:unique.setdefault(repr((route,route.deploy,route.unit_opportunity,route.conditions)),route)
    return list(unique.values())


def official_card_inputs(who,cls,lv,spec,option):
    from dpr.resource_matrix.subclasses import measure
    from dpr.resource_matrix.subclasses.deployment import preparation
    from official_damage_barbs_reserved import portfolio
    from dpr.retained_support import registered,REGISTRY,witnesses
    from .named_defender import official_source
    with official_source(who):ports=portfolio(who,lv,measure.make_portfolios(cls,lv,spec,option,native(cls,lv)))
    old=registered(REGISTRY.stat().st_mtime_ns).get((cls,lv),{}) if REGISTRY.is_file() else {}
    for lane in LANES:
        requests=old.get((who,option,lane))
        if requests:ports[lane]=[*ports[lane],*witnesses(cls,lv,lane,ports[lane],requests)]
    return ports,preparation(cls,lv,spec,option)


def official(who,lv,only=None):
    from official_damage_barbs_inputs import entry
    from dpr.resource_matrix.subclasses.adoption import probabilities
    from dpr.resource_matrix.model import proficiency,primary
    from official_damage_barbs_full import funded_scopes
    specs,_,_=registries()
    cls=who.partition("/")[0];spec=specs.get(who)
    if spec and spec.name=="Eldritch Knight":
        # Its published reference was physically produced by this named chassis.
        who="EldritchKnight";cls=who;spec=None
    p,payers,eligibility=entry(who,lv)
    for option,weight in probabilities(cls,lv,spec).items():
        if not weight:continue
        arms=("unpaid","paid") if p else ("unpaid",)
        choices=[(label,paid) for paid in arms if (label:=option+"|scc="+paid) and (not only or only==label)]
        if not choices:continue
        from .arcana_sources import magen_cost
        with magen_cost(who,lv):
            ports,old_scope=official_card_inputs(who,cls,lv,spec,option)
        scope=funded_scopes(old_scope,cls,lv,spec,option)
        for label,paid in choices:
            yes=paid=="paid";fee=next(iter(payers),"") if yes else ""
            data={"career":option,"SCC_prepared":yes,"replaced_slot":fee,"preparation_receipt":eligibility}
            derived={"proficiency":proficiency(lv),"default_ability_modifier":primary(lv),
                     "actual_attack_modifier_and_dc":"sequence_event and derived; event-specific modifiers take precedence"}
            yield Build(label,weight*(p if yes else 1-p),cls,lv,ports,scope,"official",fee,yes,data,derived,
                        {"class":cls,"level":lv,"preparation_share":p},spec=spec)


def sheet_metadata(sheet):
    from dataclasses import asdict
    from extension_damage_sources import shelves
    cls=sheet.cls;person=sheet.person
    selected,automatic,free,flex,book,cantrips,limited=person.sheet_data
    decisions={"variant":person.variant,"mode":person.mode,"branch":person.branch,"career":sheet.career,
               "weapon_kit":getattr(person,"kit",""),"feat":getattr(person,"source_feat",""),
               "shelf":shelves(sheet.subject,person.related),
               "selected":sorted(selected),"automatic":sorted(automatic),"free":sorted(free),"cantrips":sorted(cantrips),
               "eligible_for_next_preparation":sorted(flex),"written_in_book":sorted(book),"one_per_day":sorted(limited)}
    attributes={stat:sheet.stat(stat) for stat in ("str","dex","con","int","wis","cha")}
    derived={"ability_modifiers":attributes,"proficiency":sheet.pb,"casting_DC":sheet.dc,"weapons":{str(k):v for k,v in sheet.printed_weapons.items()}}
    resources={"slots":sheet.slot_counts,"individual_high_formulas":sheet.formulas,"concentration_capacity":1,
               "class_pools":sheet.data,"ongoing_sources":sorted(sheet.features)}
    return decisions,derived,resources


def expansion(who,lv,shelf,only=None):
    from extension_damage_sources import cohort
    from extension_damage_engine import portfolios,scopes
    from official_damage_barbs_full import funded_scopes
    rel={"same":0,"related":1,"selective":2}[shelf]
    for weight,card in cohort(who,lv,rel):
        if only and card.label!=only:continue
        p=portfolios(card);sc=funded_scopes(scopes(card),card.cls,lv,None,card.career)
        yield Build(card.label,weight,card.cls,lv,p,sc,"expanded","",False,*sheet_metadata(card),sheet=card)


def published_spec(subject):
    from dpr.resource_matrix.subclasses.catalog import Spec
    if subject.base:return None
    book=subject.obj
    return Spec(subject.cls,subject.name,subject.source,book.get("shortName",subject.name),subject.name,
                tuple(subject.features),book,subject.cls.lower())


def branch_sheet(person,*,printed_path="",extra_spells=()):
    from extension_damage_sources import Sheet
    from library import catalogue,plain
    from casting_book import base_subject,mapped_level
    class PrintedBranch(Sheet):
        @property
        def subject(self):return catalogue()[0][self.key]
        @cached_property
        def known(self):return super().known|set(extra_spells)
        @property
        def printed_choice(self):return printed_path
        @property
        def granted_book_spells(self):return extra_spells
        @cached_property
        def legacy_feature_names(self):
            b=base_subject(self.cls)
            return sorted({f["name"] for s in ([b] if self.subject.base else [b,self.subject]) for level,f in s.features if level<=self.lv})
        @cached_property
        def features(self):
            subject=self.subject;parent=base_subject(self.cls)
            chosen={f["name"]:plain(f.get("entries",[])) for level,f in parent.features if level<=self.lv}
            if subject.base:return chosen
            target=catalogue()[0][subject.mapped] if subject.mapped else subject
            for raw,f in target.features:
                name=f["name"]
                if subject.mapped and ("proficien" in name.casefold() or name in ("Divine Strike","Potent Spellcasting","Blessed Strikes")):continue
                level=mapped_level(subject,raw,name)
                if subject.source=="UA2021MagesOfStrixhaven" and self.cls in ("Bard","Sorcerer") and raw in (10,14):
                    selected=14 if "14先" in self.person.mode else 10
                    level=14 if raw==selected else 18 if self.cls=="Sorcerer" else 99
                if level<=self.lv:chosen[name]=plain(f.get("entries",[]))
            return chosen
    return PrintedBranch(person)


def all_builds(identity,lv,shelf="same",only=None):
    from dpr.resource_matrix.model import CLASSES
    official_specs,expansions,other=registries()
    if identity.endswith(" [已付款本职]"):
        from .paid_controls import funded
        yield from funded(identity,lv,shelf,only)
    elif identity in official_specs or identity in CLASSES or identity in ("EldritchKnight","ValorTurret"):
        yield from official(identity,lv,only)
    elif identity in expansions:yield from expansion(identity,lv,shelf,only)
    elif identity in other:
        from .published import branches
        yield from branches(other[identity],lv,shelf,only)
    else:
        raise KeyError(("publication identity not available",identity,lv,shelf))
