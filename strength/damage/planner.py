"""Determine which measured character, shelf, lane, state and comparison an edit can change."""
from __future__ import annotations
from dataclasses import dataclass,asdict
from pathlib import Path
from .store import CN,LANES,connection,create,digest,identity_id,parse_name,legacy_imports

def payload(change):
    if change is None:return {"resources":[],"scenes":[]}
    if hasattr(change,"intervention"):return change.intervention()
    if hasattr(change,"as_dict"):return change.as_dict()
    value=dict(change)
    return {"resources":list(value.get("resources",())),"scenes":list(value.get("scenes",()))}


def filters(identity,levels,lanes,shelves):
    levels=set(levels or range(1,21));lanes=set(lanes or LANES);shelves=set(shelves or ("same","related","selective"))
    ids=set((identity,) if isinstance(identity,str) else identity or ())
    return ids,levels,lanes,shelves


def eligible(cat,identity,shelf,level,resource,parameters):
    true_identity=identity.removesuffix(" [已付款本职]")
    if parameters.get("identities") and identity not in parameters["identities"] and true_identity not in parameters["identities"]:return False
    identity=true_identity
    if parameters.get("classes"):
        match=cat.conn.execute("SELECT class_name FROM career WHERE identity=?",(identity,)).fetchone()
        if not match or match[0] not in parameters["classes"]:return False
    if level<int(parameters.get("minimum_level",parameters.get("min_level",1))) or level>int(parameters.get("maximum_level",parameters.get("max_level",20))):return False
    if resource is None:return bool(parameters.get("identities") or parameters.get("classes") or parameters.get("source"))
    if resource["source"]=="KibblesWarlordPlayerPack" and resource["kind"]=="item":
        owner=cat.conn.execute("SELECT class_name FROM career WHERE identity=?",(identity,)).fetchone()
        if not owner or owner[0]!="Warlord":return False
        shelf_ok=cat.conn.execute("SELECT 1 FROM shelf WHERE identity=? AND variant=? AND source=? AND permission IN ('full','official_pool')",
                                 (identity,shelf,resource["source"])).fetchone()
        if not shelf_ok:return False
        # The printed rod has no numeric minimum level. A normal allocation may
        # have no matching rarity; an explicitly supplied loadout can change that.
        from .banners import policy
        from warlord_banner_profiles import PRINT
        tag=next((k for k,n in PRINT.items() if n==resource["name"]),None)
        if tag is None:return False
        if parameters.get("physical_eligibility_only"):return True
        inventory=parameters.get("inventory")
        return any(tag in c.flags and c.weight>0 for gear in (1,2) for c in policy(identity,level,gear,shelf=="related",
                   inventory=tuple(sorted(inventory)) if inventory is not None else None))
    if resource["kind"] in ("classFeature","subclassFeature","subclass","class"):
        if cat.conn.execute("SELECT 1 FROM feature_gate WHERE identity=? AND resource_id=? AND level<=?",(identity,resource["id"],level)).fetchone():return True
        return bool(cat.conn.execute("SELECT 1 FROM career WHERE identity=? AND object_id=?",(identity,resource["id"])).fetchone())
    if resource["kind"]=="spell":
        return bool(cat.conn.execute("SELECT 1 FROM career_spell WHERE identity=? AND variant=? AND id=? AND unlock_level<=?",
                                    (identity,shelf,resource["id"],level)).fetchone())
    return bool(cat.conn.execute("SELECT 1 FROM shelf WHERE identity=? AND variant=? AND source=?",(identity,shelf,resource["source"])).fetchone())


def plan(output_dir,change=None,*,identity=None,levels=None,lanes=None,shelves=None,register=False):
    """Produce reproducible work keys. Frequency changes use saved outcomes without starting a sampler."""
    from contextlib import ExitStack,closing
    from strength.resources import Catalog
    obj=payload(change);out=Path(output_dir);ed=digest(("strength-damage/v1","v2.41.4",obj))
    ids,lvs,ls,ss=filters(identity,levels,lanes,shelves)
    items=[];scenes=obj.get("scenes",());resources=obj.get("resources",());unresolved=[]
    with ExitStack() as stack:
        db=stack.enter_context(closing(connection(out/"damage.sqlite3",write=register)))
        cat=None
        if resources:
            cat=stack.enter_context(Catalog(out))
            for c in resources:
                resource=cat.get(c["id"]);definition=c.get("definition",{});args=c.get("parameters",{})
                if c["op"]!="add" and resource is None:raise KeyError(("unknown source-qualified resource",c["id"]))
                if c["op"]=="add" and not definition:raise ValueError("new rules require their printed gate, resource, timing and effect")
                eligible_context=dict(definition.get("eligibility",args.get("eligibility",{})))
                if definition.get("eligible_classes"):eligible_context.setdefault("classes",definition["eligible_classes"])
                if definition.get("min_level"):eligible_context.setdefault("min_level",definition["min_level"])
                for request in scenes:
                    supplied=request.get("parameters",{}).get("inventory")
                    if supplied is not None:eligible_context["inventory"]=supplied
                if c["op"]=="add" and not resource and not eligible_context:
                    unresolved.append({"id":c["id"],"reason":"新规则尚未声明取得范围；不能按无增量发布。"})
                items.append((c,resource,eligible_context))
        heads=list(db.execute("""SELECT c.id AS cell,c.lane,c.level,i.*,f.party_verified
            FROM cell c JOIN identity i ON c.who=i.id LEFT JOIN full f ON f.cell=c.id ORDER BY i.identity,i.shelf,c.level,c.lane"""))
        from .scope import included
        admission={k:included(out,k) for k in {r["identity"] for r in heads}}
        tasks=[];affected=set();interactions=set();could={};res_changes=bool(resources or scenes)
        for row in heads:
            who=row["identity"];shelf=row["shelf"];lv=row["level"];lane=row["lane"]
            if not admission[who]:continue
            if (ids and who not in ids and row["calculation_key"] not in ids) or lv not in lvs or lane not in ls or shelf not in ss:continue
            why=[];profiles=["*"];work="measure";contexts={"standard","setting"}
            if not res_changes:
                if row["party_verified"]==1:work="verify-input-or-read-sealed"
                elif row["party_verified"] is not None:work="check-retained-party-alternatives"
                else:work="solve-missing-full-opportunity"
                why.append("v2.41.4 ingress")
            for c,resource,gate in items:
                spec=c.get("definition",{});params=c.get("parameters",{})
                if params.get("lanes") and lane not in params["lanes"]:continue
                if not spec.get("lanes") or lane in spec["lanes"]:
                    bound=resource or {"name":spec.get("name",""),"kind":spec.get("kind",""),"id":c["id"],"source":spec.get("source","")}
                    pair=(who,shelf,lv,c["id"])
                    if pair not in could:could[pair]=eligible(cat,who,shelf,lv,resource,gate)
                    if could[pair]:
                        why.append(c["id"])
                        if c["op"]=="add" and resource is None and "action" not in spec and "handler" not in spec and spec.get("type") not in ("trained_skill","save_bonus","granted_spell"):
                            unresolved.append({"id":c["id"],"reason":"需要新动作的共同执行体；既有结果不足以衡量互作。"})
                if resource and resource["name"]=="Silvery Barbs" and params.get("actor","all")=="all":
                    # A generic helper can lend its own reaction even when the
                    # subject never prepares the spell. This does not alter N/own.
                    if lv>=1:why.append("external helper:"+resource["id"])
            for sc in scenes:
                # The separate five-adventure day consumes its own sequential
                # resource ledger. Reordering those existing days leaves the
                # registered 20/60-ft two-fight DPR and its eight windows intact.
                if sc["id"] in ("known_days","adventure_days"):continue
                parameters=sc.get("parameters",{})
                if parameters.get("identities") and who not in parameters["identities"]:continue
                if parameters.get("levels") and lv not in parameters["levels"]:continue
                if parameters.get("lanes") and lane not in parameters["lanes"]:continue
                if sc["id"]=="damage.equipment.stock" and sc["op"]=="modify" and isinstance(parameters.get("inventory"),list):
                    if row["base"]=="Warlord":why.append(sc["id"]);work="reprice-fixed-inventory"
                elif sc["op"]=="mix":
                    if sc["id"] in ("damage.profile","damage.preparation") and parameters.get("shelves") and shelf not in parameters["shelves"]:continue
                    if sc["id"]=="damage.profile" and "group_weights" in parameters:
                        from .printed_choices import CUISINE,BIOMANCY
                        if who not in (CUISINE,BIOMANCY) or lv<(6 if who==CUISINE else 14):continue
                        valid={"Slow Cooking","Fast Food","Patissier"} if who==CUISINE else {"Brutish","Swift"}
                        if not set(parameters["group_weights"])<=valid:continue
                    why.append(sc["id"])
                    if not resources and work not in ("scene-state-replay","reprice-fixed-inventory"):
                        if sc["id"]=="damage.preparation":work="reprice-joint-preparation"
                        elif sc["id"]=="damage.profile" and work!="reprice-joint-preparation":work="reweight-fixed-profiles"
                        elif work not in ("reprice-joint-preparation","reweight-fixed-profiles"):work="reweight-saved-windows"
                elif sc["op"] in ("order","add","modify"):
                    why.append(sc["id"]);work="scene-state-replay"
                    contexts={"setting"} if sc.get("parameters",{}).get("environment","setting")!="standard" else {"standard","setting"}
            if not why:continue
            if why and not resources and not scenes and row["party_verified"]==1:
                # Still record which precise cell was certified, as distinct from an unmeasured zero.
                pass
            for profile in profiles:
                fingerprint=digest((ed,who,shelf,lv,lane,profile,work,why))
                r=dict(key=fingerprint,identity=who,level=lv,shelf=shelf,lane=lane,profile=profile,method=work,
                       reasons=list(dict.fromkeys(why)),environments=sorted(contexts),teams=["mixed","bard"],edition=ed)
                native_changes=[]
                for reason in why:
                    if reason in ("damage.equipment.stock",) or reason.startswith("external helper:"):continue
                    if reason.startswith("r1/item/KibblesWarlordPlayerPack/"):continue
                    if reason in {s["id"] for s in scenes if s["op"]=="mix"}:continue
                    native_changes.append(reason)
                r["affects_personal"]=bool(native_changes) or not res_changes
                tasks.append(r);affected.add((who,shelf,lv))
                if register:
                    db.execute("""INSERT OR IGNORE INTO task(id,who,level,lane,profile,reason,edition,status)
                        VALUES(?,?,?,?,?,?,?,'queued')""",(fingerprint,row["id"],lv,lane,profile,work,ed))
            if who in ("Bard","Fighter","Rogue","Ranger") or who.startswith("base:@shelf/"):
                interactions.add((who,shelf,lv))
        if register:db.commit()
    unique={(r["id"],r["reason"]) for r in unresolved}
    return {"edition":ed,"tasks":tasks,"affected":[list(k) for k in sorted(affected)],
            "comparison_inputs":[list(k) for k in sorted(interactions)],"unresolved":[{"id":k,"reason":v} for k,v in sorted(unique)],
            "change":obj}
