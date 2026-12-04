"""One fixed preparation and one damage lane. All alternatives retain their simultaneous execution."""
from __future__ import annotations
from contextlib import ExitStack,contextmanager
from dataclasses import astuple,replace
from itertools import chain
from pathlib import Path
from unittest.mock import patch
import json
import math
import sqlite3

from . import actions
from .cards import all_builds
from .store import digest,packed,legacy_imports


@contextmanager
def record_selections(collector):
    from dpr.resource_matrix.subclasses.party_model import PartyChoices
    original=PartyChoices.__init__;old_value=PartyChoices.value
    def record(self,cls,lv,lane,target,values,sampler,trials,seed,credit,counter=None):
        original(self,cls,lv,lane,target,values,sampler,trials,seed,credit,counter)
        collector["offers"]=[(v.route,v.raw,v.hp,v.unit_raw,v.unit_hp,v.kill,v.se,
                               v.fallback.route.name if v.fallback else "") for v,_ in values]
    def state(self,s,dist,gate,personal,regular,scope,variant="base"):
        value=old_value(self,s,dist,gate,personal,regular,scope,variant)
        if gate and not personal:
            key=(tuple(sorted(scope)),astuple(s),dist,variant)
            old=collector["decisions"].setdefault(key,tuple(value))
            if old!=tuple(value):raise ValueError(("non-deterministic repeated decision",key))
        return value
    with patch.object(PartyChoices,"__init__",record),patch.object(PartyChoices,"value",state):
        yield


def actual_route_usable(route,blocked):
    if not blocked:return True
    selected={x.casefold() for x,_ in actions.dependencies(route)}
    return not (blocked&selected)


@contextmanager
def legal_actions(card,bans=(),replacements=None,gear_filter=None):
    from dpr.resource_matrix import engine
    from official_damage_barbs_actions import present
    pay=card.fee;blocked={n.casefold() for n in bans}
    if card.source=="published-branch":
        from official_damage_barbs_actions import patched as charge_scc
        context=charge_scc(card.cls,card.lv,card.selected,pay,True)
    else:context=card.context()
    from .scc_distance import reaction_range
    with context,reaction_range(card.choices.get("scc_range_ft")):
        extended=engine.extend;alternatives=engine.alternatives
        def keep(r):
            if not actual_route_usable(r,blocked):return False
            if any(present(r,n) for n in bans if n not in ("Silvery Barbs",)):return False
            return not gear_filter or gear_filter(r)
        def extend(cls,lv,lane,routes,target):
            # Filtering both sides is essential: a banned precursor cannot seed a
            # magic-weapon variant; new SCC/staff/teammate candidates are checked too.
            offered=[r for r in extended(cls,lv,lane,[r for r in routes if keep(r)],target) if keep(r)]
            if card.source=="named":offered=[r.variant(boon=card.sheet.has("Boon of Combat Prowess")) for r in offered]
            return offered
        def prices(cls,lv,lane,routes):
            return [(r,k) for r,k in alternatives(cls,lv,lane,[r for r in routes if keep(r)]) if keep(r)]
        with patch.object(engine,"extend",extend),patch.object(engine,"alternatives",prices):
            yield


def calculate(output,who,shelf,card,lane,*,bans=(),source_version="v2.41.4",scenario="default",sampler=None,
              local_only=False,gear_filter=None,weight_override=None):
    legacy_imports()
    from .sampler import Sampler
    from dpr.resource_matrix import engine
    from dpr.resource_matrix.model import targets
    from dpr.resource_matrix.subclasses.deployment import relevant_scopes
    from native_jobs.encoding import for_jobs
    from official_dpr_paladin_effects import certified
    from remote_cohorts.stable_choices import verified
    from official_dpr_party_policies import trace
    cls=card.cls;lv=card.lv;db=actions.create_catalog(output)
    evidence={"offers":[],"decisions":{},"bonus_prices":{}}
    lease=None
    try:
        with ExitStack() as cp:
            roll=sampler or cp.enter_context(Sampler(output,card.source,cls,lv,local_only=local_only))
            base_solver=engine.solve_class_level
            for ctx in (for_jobs(),certified(cls),verified(cls,lv)):
                cp.enter_context(ctx)
            from .choice_probe import measured as measure_choices
            confirmation=cp.enter_context(measure_choices(output,who,card,lane))
            for ctx in (legal_actions(card,bans,gear_filter=gear_filter),trace(True),record_selections(evidence)):
                cp.enter_context(ctx)
            from .bonus_price import pricing
            priced_bonus=cp.enter_context(pricing(card,lane,evidence["bonus_prices"],base_solver))
            physical=roll.physics
            roll.context_label={"identity":who,"shelf":shelf,"profile":card.label,"level":lv,"class":cls,
                                "prepared":card.selected,"paid":card.fee,"lane":lane,"source":card.source}
            port=card.ports[lane]
            price=card.ports[lane.replace("aoe","burst")] if lane.endswith("aoe") else []
            from .printed_attacks import forge_equipment
            cp.enter_context(forge_equipment(cls,port))
            target=targets()[lv,lane]
            # Two preparations can have identical raw native portfolios yet pay for
            # different reactive or item-generated alternatives. This is part of the
            # executable menu, even when no printing difference appears in Route.
            selected_rules=(card.selected,card.fee,card.source,card.resources.get("slots"),
                            card.resources.get("individual_high_formulas"),card.choices.get("rod_inventory"))
            if priced_bonus:selected_rules=(*selected_rules,"printed bonus area: measured same-action marginal/1")
            from .state_kernel import has as stateful,verified as state_version
            extra_id=state_version(card.source)[1] if any(stateful(r.turns) for r in (*port,*price)) else None
            if extra_id:selected_rules=(*selected_rules,"current victim HP before each hit",extra_id)
            if card.choices.get("scc_range_ft",60)!=60:
                selected_rules=(*selected_rules,"SCC paid reaction range in feet",card.choices["scc_range_ft"])
            edition=digest((source_version,physical,scenario,selected_rules,sorted(bans)))
            menu=actions.save_menu(db,cls,lv,lane,port,price,target,card.scopes,edition)
            who_key=digest((who,shelf,lv,card.label,card.choices,card.values,card.resources))
            from .graph_write_batch import write,chunked_routes
            if not db.execute("SELECT 1 FROM actor_card WHERE key=?",(who_key,)).fetchone():
                character=(who_key,who,lv,shelf,card.label,packed(card.choices),packed(card.values),packed(card.resources))
                write(db,lambda:db.execute("INSERT OR IGNORE INTO actor_card VALUES(?,?,?,?,?,?,?,?)",character))
            from .geometry import actual_tags,match,measured
            from .menu_leases import InFlight,take
            refined=False
            while True:
                prior=db.execute("SELECT measurement_key,body FROM evaluation WHERE menu=? AND rules=? AND physics=?",(menu,edition,physical)).fetchone()
                if prior:
                    raw=actions.unpack(prior["body"]);same,policy=match(db,menu,card,lane,raw)
                    if same:break
                    if refined:raise ValueError(("same funded physical menu returned different source weights",who,lv,lane))
                    edition=digest((edition,"actual source-qualified joint opportunity",policy))
                    menu=actions.save_menu(db,cls,lv,lane,port,price,target,card.scopes,edition)
                    db.commit();refined=True;continue
                try:lease=take(output,menu)
                except InFlight:
                    write(db,lambda:db.execute("INSERT OR REPLACE INTO menu_use VALUES(?,?,?,?,?,?)",(who_key,lane,scenario,menu,str(card.weight),edition)))
                    raise
                # A different producer may have committed since our first read.
                ready=db.execute("SELECT 1 FROM evaluation WHERE menu=? AND rules=? AND physics=?",(menu,edition,physical)).fetchone()
                if not ready:break
                lease.close();lease=None
            def save_use():
                db.execute("INSERT OR REPLACE INTO menu_use VALUES(?,?,?,?,?,?)",(who_key,lane,scenario,menu,str(card.weight),edition))
                if prior:db.execute("INSERT OR REPLACE INTO geometry_use VALUES(?,?,?,?,?,?,?,?)",
                        (who,shelf,card.lv,lane,card.label,menu,prior["measurement_key"],policy or "no varying condition in this menu"))
            write(db,save_use)
            if prior:
                roll.reused_joint_menus=getattr(roll,"reused_joint_menus",0)+1
                return menu,prior["measurement_key"],raw
            shape_log=cp.enter_context(actual_tags(card,lane))
            _,_,answer=engine.solve_class_level(cls,lv,256,8192,engine.SEED,portfolios=card.ports,lanes=[lane],
                                                 party=True,simulation=roll,deployments=card.scopes)
            if confirmation is not None:confirmation.update(result=digest(answer[lane]),menu=menu)
        result=answer[lane]
        if extra_id:result["source_state_kernel"]=extra_id
        if "tags" not in shape_log or (result.get("deployments") and measured(result)!=shape_log["shape"]) or (
                not result.get("deployments") and any(set(v)!={"ordinary"} for v in shape_log["shape"].values())):
            raise ValueError(("actual scorer and saved preparation weights differ",who,lv,lane))
        receipt=digest((menu,edition,physical,result))
        # Preserve all high-precision native competitors, including those which
        # lose with the current adoption but may win when a payer is unavailable.
        route_keys=chunked_routes(db,[r[0] for r in evidence["offers"]])
        offered=[(k,*r[1:]) for k,r in zip(route_keys,evidence["offers"],strict=True)]
        decisions=[[list(scope),list(state),dist,variant,a,b] for (scope,state,dist,variant),(a,b) in evidence["decisions"].items()]
        details=[(menu,"*",tag,packed(v)) for tag,v in (("confirmed joint offers",offered),("actual scope tags",shape_log["tags"]),
                  ("actual scope weights",shape_log["shape"]),("post-pricing state selections",decisions))]
        if evidence["bonus_prices"]:
            values=[[list(scope),distance,spend,*v] for (scope,distance,spend),v in evidence["bonus_prices"].items()]
            details.append((menu,"*","same-target bonus attack opportunity",packed(values)))
        measured_body=packed(result);shape_proof=digest(shape_log["shape"])
        def finish():
            previous=db.execute("SELECT measurement_key FROM evaluation WHERE menu=? AND rules=? AND physics=?",(menu,edition,physical)).fetchone()
            if previous and previous[0]!=receipt:raise ValueError(("two producers returned different full physical outcomes",menu,previous[0],receipt))
            db.executemany("INSERT OR REPLACE INTO conditional_receipt VALUES(?,?,?,?)",details)
            db.execute("INSERT OR IGNORE INTO evaluation VALUES(?,?,?,?,?)",(menu,edition,physical,receipt,measured_body))
            db.execute("INSERT OR REPLACE INTO geometry_use VALUES(?,?,?,?,?,?,?,?)",(who,shelf,card.lv,lane,card.label,menu,receipt,shape_proof))
        write(db,finish);roll.computed_joint_menus=getattr(roll,"computed_joint_menus",0)+1
        return menu,receipt,result
    finally:
        db.close()
        if lease:lease.close()
