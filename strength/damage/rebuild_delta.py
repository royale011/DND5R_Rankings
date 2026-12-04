"""Translate an official source update into numeric work or an explicit rule-review list."""
from __future__ import annotations
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
import json
import sqlite3

from .store import LANES,connection,digest
from .rebuild import roster


def target_delta(old_xmm,new_xmm):
    """Compare the real per-CR median operands, across every lane. A spelling-only edit needs no roll."""
    from dpr.resource_matrix import model
    def load(source):
        if isinstance(source,dict):raw=source
        else:raw=json.loads(Path(source).read_bytes())
        with patch.object(model,"read",lambda name:raw if name=="bestiary/bestiary-xmm.json" else (_ for _ in ()).throw(KeyError(name))):
            return model.targets.__wrapped__()
    old,new=load(old_xmm),load(new_xmm)
    operand_keys=("cr","count","hp","ac","saves")
    rows=[];observations=[]
    for (level,lane),after in new.items():
        before=old[level,lane]
        diff={key:{"before":before[key],"after":after[key]} for key in operand_keys if before[key]!=after[key]}
        if diff:rows.append({"level":level,"lane":lane,"changed":diff})
        if before["sample"]!=after["sample"]:observations.append((level,lane,before["sample"],after["sample"]))
    return {"compared":len(new),"physical_cells":rows,"sample_count_changes":observations,
            "unchanged_numeric_cells":len(new)-len(rows),"old_hash":digest(sorted((k,v) for k,v in old.items())),
            "new_hash":digest(sorted((k,v) for k,v in new.items()))}


def source_delta(old_shared,new_shared,*,resource_ids=None,handlers=None):
    """Union old AND new eligibility. Do not translate arbitrary new prose into a fictitious zero.

    `handlers` is an optional {resource_id: validated intervention} mapping
    supplied by the rules maintainer. Missing handlers remain review work even
    when a previous winner did not use the item/spell.
    """
    old,new=Path(old_shared),Path(new_shared);oldrows=roster(old);newrows=roster(new)
    restrict=None if resource_ids is None else set(resource_ids)
    def facts(directory):
        with closing(connection(directory/"resource-index.sqlite3")) as db:
            if restrict is None:rows=db.execute("SELECT id,name,kind,source,hash FROM resource")
            else:
                rows=[]
                for rid in sorted(restrict):
                    r=db.execute("SELECT id,name,kind,source,hash FROM resource WHERE id=?",(rid,)).fetchone()
                    if r:rows.append(r)
            return {r["id"]:dict(r) for r in rows}
    before,after=facts(old),facts(new);changes=[];manual=[];handled=[]
    # An unchanged spell row can enter a new class list. Examine both sides
    # of the acquisition relation independently of the spell's prose hash.
    gates_changed=set();changed_books=set();amended_terms={};amended_shelves={}
    with closing(connection(old/"resource-index.sqlite3")) as ab:
        ab.execute("ATTACH DATABASE ? AS newer",((new/"resource-index.sqlite3").resolve().as_uri()+"?mode=ro",))
        for table,key,cols in (("career_spell","id","identity,variant,id,unlock_level"),
                               ("feature_gate","resource_id","identity,resource_id,level"),
                               ("shelf","source","identity,variant,source,permission")):
            if not all(ab.execute(f"SELECT 1 FROM {d}.sqlite_master WHERE name=?",(table,)).fetchone() for d in ("main","newer")):continue
            available={r[1] for r in ab.execute(f"PRAGMA main.table_info({table})")}&{r[1] for r in ab.execute(f"PRAGMA newer.table_info({table})")}
            extra_cols=[name for name in ("condition","permission") if name in available and name not in cols.split(",")]
            querycols=cols+(","+",".join(extra_cols) if extra_cols else "")
            for left,right in (("main","newer"),("newer","main")):
                where="";params=()
                if restrict is not None and table!="shelf":
                    if not restrict:continue
                    where=f" WHERE {key} IN ("+",".join("?" for _ in restrict)+")";params=tuple(sorted(restrict))
                variant="variant" if "variant" in cols.split(",") else "''"
                cut="unlock_level" if table=="career_spell" else "level" if table=="feature_gate" else "1"
                query=f"SELECT DISTINCT {key},identity,{variant},{cut} FROM (SELECT {querycols} FROM {left}.{table}{where} EXCEPT SELECT {querycols} FROM {right}.{table}{where})"
                for changed,who,sh,lv in ab.execute(query,(*params,*params)):
                    (changed_books if table=="shelf" else gates_changed).add(changed)
                    store=amended_shelves if table=="shelf" else amended_terms
                    store.setdefault(changed,{}).setdefault((who,sh,lv),set()).add(left)
    before_roster={(w,s):[cls,cap,role] for w,s,cls,cap,role in oldrows}
    after_roster={(w,s):[cls,cap,role] for w,s,cls,cap,role in newrows}
    roster_changes=[dict(identity=k[0],shelf=k[1],before=before_roster.get(k),after=after_roster.get(k))
                        for k in sorted(before_roster.keys()|after_roster.keys()) if before_roster.get(k)!=after_roster.get(k)]
    from types import SimpleNamespace
    from .planner import eligible
    with closing(connection(old/"resource-index.sqlite3")) as a,closing(connection(new/"resource-index.sqlite3")) as b:
        def affected(catalog,resource,universe):
            if resource is None:return set()
            checked={};kind=resource["kind"];rid=resource["id"];db=catalog.conn
            if kind=="spell":
                exact={(r[0],r[1]):r[2] for r in db.execute("SELECT identity,variant,MIN(unlock_level) FROM career_spell WHERE id=? GROUP BY identity,variant",(rid,))}
            elif kind in ("classFeature","subclassFeature","class","subclass"):
                features={r[0]:r[1] for r in db.execute("SELECT identity,MIN(level) FROM feature_gate WHERE resource_id=? GROUP BY identity",(rid,))}
                features.update({r[0]:1 for r in db.execute("SELECT identity FROM career WHERE object_id=?",(rid,))})
            else:
                shelved={(r[0],r[1]) for r in db.execute("SELECT identity,variant FROM shelf WHERE source=?",(resource["source"],))}
            for who,shelf,cls,limit,role in universe:
                source_who=who.removesuffix(" [已付款本职]")
                if who=="EldritchKnight":source_who="Fighter/Eldritch Knight/XPHB"
                key=(source_who,"related" if shelf=="selective" else shelf)
                if kind=="spell":starts=exact.get(key)
                elif kind in ("classFeature","subclassFeature","class","subclass"):starts=features.get(source_who)
                elif resource["source"]=="KibblesWarlordPlayerPack" and kind=="item":
                    from .store import legacy_imports
                    legacy_imports()
                    starts=next((lv for lv in range(1,limit+1) if eligible(catalog,source_who,shelf,lv,resource,{})),None) if cls=="Warlord" else None
                else:starts=1 if key in shelved else None
                if starts is not None and starts<=limit:checked[who,shelf]=(starts,limit)
            if resource["name"]=="Silvery Barbs":
                # Its independent support payer can affect everyone, including noncasters.
                for who,shelf,cls,limit,role in universe:checked[who,shelf]=(1,limit)
            # A base feature may be represented only under the base resource gate.
            if resource["kind"]=="classFeature":
                owners={w.partition("/")[0] if not w.startswith("base:") else w.split("/")[0].removeprefix("base:"):bounds
                        for (w,s),bounds in checked.items() if "/" not in w or w.startswith("base:")}
                for who,shelf,cls,cap,_ in universe:
                    if cls in owners and owners[cls][0]<=cap:checked[who,shelf]=(owners[cls][0],cap)
            if kind in ("spell","classFeature","subclassFeature"):
                from dpr.resource_matrix.model import turret_levels
                for who,shelf,cls,cap,_ in universe:
                    if who not in ("EldritchKnight","ValorTurret"):continue
                    for level in range(1,cap+1):
                        variants=(("Fighter/Eldritch Knight/XPHB",level),("Fighter",level)) if who=="EldritchKnight" else zip(("Fighter","Warlock","Bard"),turret_levels(level))
                        if any(ref_lv and (ref,shelf) in checked and checked[ref,shelf][0]<=ref_lv for ref,ref_lv in variants):
                            checked[who,shelf]=(min(level,checked.get((who,shelf),(level,cap))[0]),cap);break
            return {(w,s,lv) for (w,s),(lo,hi) in checked.items() for lv in range(lo,hi+1)}
        for rid in sorted(before.keys()|after.keys()):
            x=before.get(rid);y=after.get(rid)
            shelf_changed=any(rule and rule["source"] in changed_books for rule in (x,y))
            gate_changed=rid in gates_changed or shelf_changed
            if x and y and x["hash"]==y["hash"] and not gate_changed:continue
            pre=affected(SimpleNamespace(conn=a),x,oldrows);post=affected(SimpleNamespace(conn=b),y,newrows)
            # If the old/new RAW declares an unknown shared world object, membership is unresolved.
            h=(handlers or {}).get(rid)
            only_acquisition=bool(x and y and x["hash"]==y["hash"] and gate_changed)
            if only_acquisition:
                touched=pre^post
                for (p,sh,lv),sides in amended_terms.get(rid,{}).items():
                    if len(sides)==2:  # same gate and level, actual permission/condition changed
                        touched.update(k for k in pre|post if k[0]==p and (not sh or k[1]==sh) and k[2]>=lv)
                for (p,sh,_),sides in amended_shelves.get(y["source"],{}).items():
                    touched.update(k for k in pre|post if k[0]==p and k[1]==sh)
            else:touched=pre|post
            state="explicit_handler" if h else "recompile_purchased_access" if only_acquisition else "needs_printed_rule_review"
            if h:
                if h.get("id")!=rid or h.get("op") not in ("add","ban","modify"):raise ValueError(("invalid registered intervention",rid))
                handled.append(h)
            elif not only_acquisition:manual.append(rid)
            ranges=[]
            for name,shelf,lv in sorted(touched):
                if ranges and ranges[-1][:2]==[name,shelf] and ranges[-1][3]+1==lv:ranges[-1][3]=lv
                else:ranges.append([name,shelf,lv,lv])
            changes.append(dict(id=rid,op="add" if x is None else "remove" if y is None else "modify",
                        before=x,after=y,classification=state,acquisition_changed=gate_changed,
                        possible_identity_shelf_level_ranges=ranges,possible_case_count=len(touched)))
    return {"schema":"damage-printed-delta/1","resources":changes,"roster_changes":roster_changes,
            "intervention":{"resources":handled,"scenes":[]},"review_required":manual,
            "automatic":not manual and not roster_changes,
            "new_resource_without_purchased_action_is_never_scored_zero":True}
