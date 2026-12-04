"""Public replay entry. Atomically checkpoint individual fixed preparations and commits into a separate numeric edition."""
from __future__ import annotations
from collections import defaultdict
from contextlib import closing
from datetime import datetime,timezone
from math import fsum,isfinite
from pathlib import Path
import json
import sqlite3
import uuid
import os
import sys
import time

from .store import CN,LANES,connection,create,digest,packed,unpack
from .cards import all_builds
from .planner import plan,payload
from .execute import calculate
from .interventions import resources,changed_card


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def result_tables(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS current_fixed(edition TEXT NOT NULL,who INTEGER NOT NULL REFERENCES identity,level INTEGER NOT NULL,lane TEXT NOT NULL,
        profile TEXT NOT NULL,weight TEXT NOT NULL,measurement TEXT NOT NULL,receipt TEXT NOT NULL,provenance BLOB NOT NULL,
        PRIMARY KEY(edition,who,level,lane,profile)) WITHOUT ROWID;
    CREATE TABLE IF NOT EXISTS current_value(measurement TEXT PRIMARY KEY,body BLOB NOT NULL,sha256 TEXT NOT NULL) WITHOUT ROWID;
    CREATE TABLE IF NOT EXISTS current_cell(edition TEXT NOT NULL,cell INTEGER NOT NULL REFERENCES cell,proof TEXT NOT NULL,
        n REAL NOT NULL,own REAL NOT NULL,n_raw REAL NOT NULL,own_raw REAL NOT NULL,n_unit REAL NOT NULL,own_unit REAL NOT NULL,
        central REAL NOT NULL,unit REAL NOT NULL,scarce REAL NOT NULL,rich REAL NOT NULL,profile_count INTEGER NOT NULL,
        PRIMARY KEY(edition,cell)) WITHOUT ROWID;
    CREATE TABLE IF NOT EXISTS producing_bundle(edition TEXT,cell INTEGER,proof TEXT,source_snapshot TEXT,host TEXT,
        PRIMARY KEY(edition,cell,proof,source_snapshot,host)) WITHOUT ROWID;
    """)
    from .source_revision import tables
    tables(db);db.commit()


def record(db,edition,person,lv,lane,profile,weight,value,proof):
    numbers={k:value[k] for k in ("base","unit","scarce","rich","N","own","deployments","target","se_bound") if k in value}
    physics_key=proof.get("raw_key") or proof["menu"];sid=digest((physics_key,numbers))
    body=packed(value)
    old=db.execute("SELECT sha256 FROM current_value WHERE measurement=?",(sid,)).fetchone()
    hashes=digest(body)
    if old and old[0]!=hashes:
        # Itinerary metadata, beyond a subset of convenient summary columns, is also part of an identity.
        import zlib
        existing=db.execute("SELECT body FROM current_value WHERE measurement=?",(sid,)).fetchone()[0]
        if zlib.decompress(existing)!=zlib.decompress(body):
            sid=digest((sid,digest(zlib.decompress(body))))
    db.execute("INSERT OR IGNORE INTO current_value VALUES(?,?,?)",(sid,body,hashes))
    db.execute("INSERT OR REPLACE INTO current_fixed VALUES(?,?,?,?,?,?,?,?,?)",
               (edition,person,lv,lane,profile,str(weight),sid,digest(proof),packed(proof)))
    db.commit()
    return sid


def aggregate(db,edition,cell,person,lv,lane):
    rows=list(db.execute("""SELECT a.*,b.body FROM current_fixed a JOIN current_value b ON b.measurement=a.measurement
                            WHERE a.edition=? AND a.who=? AND a.level=? AND a.lane=? ORDER BY a.profile""",(edition,person,lv,lane)))
    if abs(fsum(float(z["weight"]) for z in rows)-1)>1e-11:raise ValueError(("fixed choices incomplete",cell,[(z["profile"],z["weight"]) for z in rows]))
    values=[(float(r["weight"]),unpack(r["body"])) for r in rows]
    def weighted(view,field=None):
        return fsum(w*(v[view] if field is None else v[view][field]) for w,v in values)
    receipt=digest([(r["profile"],r["weight"],r["measurement"],r["receipt"]) for r in rows])
    result=[weighted(v,stat) for stat in ("attributed","pct","unitAttributed") for v in ("N","own")]
    result.extend(weighted(v) for v in ("base","unit","scarce","rich"))
    if not all(isfinite(x) and -.00000001<=x<=100.00000001 for x in result[:8]):raise ArithmeticError((cell,result))
    db.execute("INSERT OR REPLACE INTO current_cell VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",(edition,cell,receipt,*result,len(rows)))
    bundle=os.environ.get("DND5R_DAMAGE_SOURCE_BUNDLE")
    if bundle:db.execute("INSERT OR IGNORE INTO producing_bundle VALUES(?,?,?,?,?)",(edition,cell,receipt,bundle,"NERO-FLOW" if os.name=="posix" else "NERO-PC"))
    db.commit();return receipt


def run_taskset(output,tasks,change=None,*,local_only=False,force=False,receipts=True):
    from .cohort_lock import claim
    lots=defaultdict(list);totals=defaultdict(int)
    for t in tasks:lots[t["identity"],t["shelf"],t["level"],t["edition"]].append(t)
    for (who,shelf,level,edition),group in lots.items():
        with claim(output,who,shelf,level,edition) as owner:
            if not owner:totals["held_by_other_current_worker"]+=len(group);continue
            v=_run_taskset(output,group,change,local_only=local_only,force=force,receipts=receipts)
            for name,x in v.items():totals[name]+=x
    return dict(totals)

def _run_taskset(output,tasks,change=None,*,local_only=False,force=False,receipts=True,promoted_base=False,released_flow_error=False,borrowed_flow=False,accepted_host_grant=None):
    """Evaluation runs in one process per cohort. The caller owns concurrency and remote batching."""
    from .edition import retrieve
    from .sampler import Sampler
    from .banners import weighted
    from .store import identity_id
    from .variant import source_of
    output=Path(output);base=source_of(output);obj=payload(change);rules=resources(base,obj)
    scenes=obj.get("scenes",[])
    inventory_requests=[r for r in scenes if r["id"]=="damage.equipment.stock" and r["op"]=="modify" and isinstance(r.get("parameters",{}).get("inventory"),list)]
    from .scenes import TARGET_ID,targets_for_case
    if any(r["op"]!="mix" and r not in inventory_requests and r["id"] not in ("known_days","adventure_days",TARGET_ID) for r in scenes):
        raise ValueError("changed encounter state transition requests a paired scene simulation; do not scalar-adjust its DPR")
    grouped=defaultdict(list)
    for task in tasks:
        grouped[task["identity"],task["shelf"],task["level"],task["edition"]].append(task)
    db=create(output);result_tables(db);counts=defaultdict(int)
    try:
        for (who,shelf,lv,edition),batch in grouped.items():
            from .scope import included
            if not included(base,who):
                counts["archived_scope_skipped"]+=len(batch)
                with db:
                    db.executemany("UPDATE task SET status='outside-scope',updated_at=? WHERE id=?",((now(),t["key"]) for t in batch))
                continue
            inventories=[s["parameters"]["inventory"] for s in inventory_requests if not s["parameters"].get("identities") or who in s["parameters"]["identities"]]
            for requirement,_resource in rules:
                definition=requirement.get("definition",{})
                if definition.get("handler")=="warlord_banner" and "inventory" in definition.get("eligibility",{}):
                    inventories.append(definition["eligibility"]["inventory"])
            if len({tuple(sorted(z)) for z in inventories})>1:raise ValueError("two incompatible inventories were specified for the same character")
            inventory=tuple(sorted(inventories[0])) if inventories else None
            person=identity_id(db,who,shelf)
            from .assignment import owner_ok
            owner_cls=db.execute("SELECT base FROM identity WHERE id=?",(person,)).fetchone()[0]
            from .flow_split import allowed as flow_lane_allowed
            if promoted_base:
                from dpr.resource_matrix.model import CLASSES
                if os.name!="posix" or who not in CLASSES or who!=owner_cls or shelf!="same" or obj.get("resources") or obj.get("scenes"):
                    raise ValueError("only a recorded unaltered FLOW-owned generic base reference can borrow another FLOW seat")
            if released_flow_error and (os.name!="posix" or obj.get("resources") or obj.get("scenes")):raise ValueError("only a proved released FLOW case may move within its existing compute budget")
            if borrowed_flow:
                from .flow_lending import may_continue,listed
                from .yield_seat import ElasticYield
                slot=os.environ.get("DND5R_FLOW_SPARE_SLOT","")
                if os.name!="posix" or not slot.isdigit() or obj.get("resources") or obj.get("scenes") or not owner_ok(base,who,owner_cls,lv,obj,shelf,fresh=True):
                    raise ValueError("only a rostered FLOW case can use a released FLOW slot")
                if not may_continue(output,int(slot)):raise ElasticYield("the released physical slot has returned to its original owner")
                if [who,shelf,lv,owner_cls] not in listed(output,borrowed_flow):raise ValueError("leased FLOW worklist does not contain this source case")
            if accepted_host_grant:
                from .allocations import grant as case_grant,host as machine
                received=case_grant(who,shelf,lv,fresh=True)
                if not received or received['proof']!=accepted_host_grant or received['receiver']!=machine() or obj.get('resources') or obj.get('scenes'):
                    raise ValueError(('physical case lacks the signed supplemental grant',who,shelf,lv))
            if not owner_ok(base,who,owner_cls,lv,obj,shelf,fresh=True) or (not (promoted_base or released_flow_error or borrowed_flow or accepted_host_grant) and not obj.get("resources") and not obj.get("scenes") and not flow_lane_allowed(base,owner_cls,lv)):
                counts["delegated_to_other_host"]+=len(batch)
                continue
            from .menu_leases import admit_cohort
            admit_cohort(output,who,shelf,lv)
            chosen={r["lane"]:r for r in batch}
            cells={r["lane"]:r["id"] for r in db.execute("SELECT lane,id FROM cell WHERE who=? AND level=?",(person,lv))}
            if any(l not in cells for l in chosen):raise ValueError((who,lv,"unpublished level"))
            from .source_revision import needed,prepare,certify
            revised=needed(who,lv)
            if revised:
                for lane in chosen:prepare(db,edition,cells[lane],revised)
            if not force:
                for lane,task in tuple(chosen.items()):
                    done=db.execute("SELECT proof FROM current_cell WHERE edition=? AND cell=?",(edition,cells[lane])).fetchone()
                    if done:
                        db.execute("UPDATE task SET status='done',receipt=?,lease=NULL,updated_at=? WHERE id=? AND edition=? AND (status<>'done' OR receipt IS NOT ?)",
                                   (done[0],now(),task['key'],edition,done[0]))
                        del chosen[lane]
                db.commit()
            if not chosen:continue
            from .weights import for_lane,repriced,deployment
            mixes={lane:for_lane(scenes,who,shelf,lv,lane,base) for lane in chosen}
            if all(task["method"]=="reweight-fixed-profiles" for task in chosen.values()):
                for lane,task in chosen.items():
                    counts["reweighted_fixed_inputs"]+=repriced(db,output,base,edition,who,shelf,lv,lane,mixes[lane],revised,task)
                    counts["signed_cells"]+=1
                continue
            # Exact scene mixes use Reader rather than launching physical jobs.
            if all(r["method"]=="reweight-saved-windows" for r in chosen.values()):
                counts["saved_window_reweights"]+=len(chosen);continue
            sampler=None;inherited=None;scene_state=targets_for_case(scenes,who,lv);scene_state.__enter__()
            tick=time.perf_counter();cpu=time.process_time();initial=dict(counts)
            cost_keys=[] if os.name=="nt" and lv==20 and owner_cls in ("Wizard","Druid","Sorcerer") else None
            try:
                encountered=set();inflight=defaultdict(set)
                for card in all_builds(who,lv,shelf):
                    if card.label in encountered:raise ValueError(("two physically distinct careers use the same key",who,lv,card.label))
                    encountered.add(card.label)
                    if "ranged_aoe" in chosen and lv>=17 and not (rules or scenes):
                        from .named_witness import joint_witness
                        joint_witness(output,who,shelf,card)
                    for lane,task in chosen.items():
                        if mixes[lane] is not None and not mixes[lane].get(card.label):continue
                        if task.get("profile","*") not in ("*",card.label):continue
                        if not force and db.execute("SELECT 1 FROM current_fixed WHERE edition=? AND who=? AND level=? AND lane=? AND profile=?",
                                                   (edition,person,lv,lane,card.label)).fetchone():continue
                        reasons=set(task["reasons"])
                        lane_rules=[item for item in rules if item[0]["id"] in reasons
                                    or ("external helper:"+item[0]["id"]) in reasons]
                        active,blocked=changed_card(card,lane_rules,lane)
                        active=deployment(active,scenes,who,shelf,lane)
                        tabletop=(card.cls=="Warlord" and getattr(getattr(card,"sheet",None),"subject",None) and
                                  card.sheet.subject.book=="KibblesWarlordPlayerPack" and (lv>=5 or inventory is not None))
                        value=None
                        old=None if force or rules or scenes or tabletop else retrieve(card,lane,who)
                        if old:
                            value,proof=old;counts["proven_identical_menus"]+=1
                            if inherited is None:
                                from .recipes import Recorder
                                inherited=Recorder(output,card.cls)
                            inherited.add(who,shelf,card,lane,proof)
                        else:
                            if sampler is None:sampler=Sampler(output,card.source,card.cls,lv,local_only=local_only)
                            from .menu_leases import InFlight
                            try:
                                if tabletop:
                                    menu,actual,value=weighted(output,who,shelf,active,lane,local_only=local_only,bans=blocked,sampler=sampler,inventory=inventory)
                                else:
                                    menu,actual,value=calculate(output,who,shelf,active,lane,bans=blocked,sampler=sampler,
                                      source_version="v2.41.4",scenario=digest(obj),local_only=local_only)
                            except InFlight as busy:
                                inflight[lane].add(busy.menu);counts["deferred_shared_fixed"]+=1;continue
                            proof={"menu":menu,"result":actual,"physics":sampler.physics,"new_input":"v2.41.4","source_policy":task["method"],
                                   "source":card.source,"preparation_policy":card.choices.get("preparation_policy"),"role":"fixed card, one joint lane and its same-target action costs"}
                            counts["native_replays"]+=1
                        weight=mixes[lane][card.label] if mixes[lane] is not None else card.weight
                        fixed_key=record(db,edition,person,lv,lane,card.label,weight,value,proof)
                        if cost_keys is not None:cost_keys.append((lane,card.label,fixed_key))
                        if receipts:
                            from .yield_seat import due,ElasticYield,pc_due,PCLoanCheckpoint
                            if due(output):raise ElasticYield("last fully evaluated fixed character and source were committed")
                            if pc_due():raise PCLoanCheckpoint("borrowed PC core reached its committed fixed-card boundary")
                for lane,task in chosen.items():
                    if lane in inflight:continue
                    if mixes[lane] is not None:
                        from .query import weighted_parts
                        weighted_parts(mixes[lane],encountered)
                    proof=aggregate(db,edition,cells[lane],person,lv,lane)
                    certify(db,edition,cells[lane],revised,proof)
                    db.execute("UPDATE task SET status='done',receipt=?,lease=NULL,updated_at=? WHERE id=?",(proof,now(),task["key"]))
                    counts["signed_cells"]+=1
                db.commit()
                from .menu_leases import waiting,DEFER
                if DEFER.get():
                    waiting(output,who,shelf,lv,edition,(k for group in inflight.values() for k in group) if inflight else ())
                    counts["deferred_shared_lanes"]+=len(inflight)
            finally:
                scene_state.__exit__(None,None,None)
                if inherited:inherited.__exit__(None,None,None)
                if sampler:
                    counts["new_physical_jobs"]+=sampler.issued;counts["cold_or_warm_dice_reused"]+=sampler.reused
                    counts["cross_class_exact_raw_keys"]+=getattr(sampler,"peer_hits",0)
                    counts["reused_verified_joint_menus"]+=getattr(sampler,"reused_joint_menus",0)
                    counts["completed_joint_menu_evaluations"]+=getattr(sampler,"computed_joint_menus",0)
                    initial_misses=getattr(sampler,"raw_misses",sampler.issued)
                    counts["original_cache_misses"]+=initial_misses
                    counts["strictly_equivalent_unrolled"]+=initial_misses-sampler.issued
                    sampler.__exit__(None,None,None)
                from .progress import timed
                from .yield_seat import ElasticYield,PCLoanCheckpoint
                failure=sys.exc_info()[1]
                if isinstance(failure,ElasticYield):counts["elastic_checkpoint"]+=1;failure=None
                if isinstance(failure,PCLoanCheckpoint):counts["pc_short_loan_checkpoint"]+=1;failure=None
                timed(output,"NERO-PC" if os.name=="nt" else "NERO-FLOW",who,shelf,lv,chosen,time.perf_counter()-tick,time.process_time()-cpu,
                      {key:value-initial.get(key,0) for key,value in counts.items()},repr(failure) if failure else "",fixed_keys=cost_keys or ())
    finally:db.close()
    return dict(counts)


def replay(output_dir,change=None,*,tasks=None,identity=None,levels=None,lanes=None,shelves=None,local_only=False,force=False,variant_dir=None):
    obj=payload(change);where=Path(output_dir);variant=bool(obj.get("resources") or obj.get("scenes"))
    if variant and variant_dir is None:
        raise ValueError("provide variant_dir for a changed ruleset; the parent numerical edition is read-only")
    if tasks is None:
        proposal=plan(where,change,identity=identity,levels=levels,lanes=lanes,shelves=shelves,register=variant_dir is None)
        if proposal["unresolved"]:raise ValueError(("new rules need source-qualified execution",proposal["unresolved"]))
        tasks=proposal["tasks"];edition=proposal["edition"]
    else:
        versions={r["edition"] for r in tasks};edition=next(iter(versions)) if versions else digest(("strength-damage/v1","v2.41.4",obj))
        if len(versions)>1:raise ValueError("a replay accepts one joint numerical edition")
    if variant_dir is not None:
        from .variant import initialize,impact_registered
        # The full impact index is cheap compared with taking new dice. A
        # restricted pilot may publish raw lanes but cannot certify untouched
        # parents or neighboring lanes merely because it did not request them.
        first_impact=variant and not impact_registered(where,variant_dir,edition)
        impact=plan(where,obj,register=False)["tasks"] if first_impact else tasks
        where=initialize(where,variant_dir,tasks,edition,obj,impact=impact,all_impact=first_impact)
    return {"edition":edition,"variant_dir":str(where) if variant_dir is not None else None,
            **run_taskset(where,tasks,change,local_only=local_only,force=force)}
