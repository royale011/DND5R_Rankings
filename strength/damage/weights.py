"""Replace mutually exclusive career shares while preserving their full measured action/result chains."""
from contextlib import closing
from math import fsum,isfinite
from pathlib import Path
from .query import NeedsReplay,weighted_parts
from .store import connection,get_meta,identity_id,unpack

KEY="damage.profile"
PREP="damage.preparation"

def for_lane(scenes,identity,shelf,level,lane,source=None):
    from .scenes import applies
    values=[]
    for s in scenes:
        if s["id"]!=KEY or s["op"]!="mix" or not applies(s,identity,level,lane):continue
        p=s.get("parameters",{})
        if p.get("shelves") and shelf not in p["shelves"]:continue
        if "group_weights" in p:
            if "weights" in p or source is None:raise ValueError("choose either fixed profiles or their registered source choice groups")
            from .printed_choices import reweight_actual_profiles
            from .assignment import policy
            with closing(connection(Path(source)/"damage.sqlite3")) as db:
                who=identity_id(db,identity,shelf);revision=get_meta(db,"authoritative_dpr_edition") or policy()["edition"]
                opts=list(db.execute("SELECT profile,weight FROM current_fixed WHERE who=? AND level=? AND lane=? AND edition=?",
                                      (who,level,lane,revision)))
            if not opts:raise NeedsReplay(("no signed group weights for this source",identity,level,lane))
            proposed=reweight_actual_profiles(opts,p["group_weights"])
        else:
            if not isinstance(p.get("weights"),dict):raise ValueError("a damage.profile mix requires the actual named fixed profiles and their shares")
            proposed={name:float(q) for name,q in p["weights"].items()}
        weighted_parts(proposed,proposed)
        values.append(proposed)
    if len(values)>1:raise ValueError("conflicting fixed preparation shares for one cell")
    return values[0] if values else None

def repriced(db,output,source,edition,who,shelf,level,lane,weights,rule,task):
    from .assignment import policy
    from .replay import record,aggregate,now
    from .source_revision import certify,proven
    if Path(output).resolve()==Path(source).resolve():raise ValueError("career reweighting requires a separate scenario")
    person=identity_id(db,who,shelf)
    with closing(connection(Path(source)/"damage.sqlite3")) as base:
        parent=get_meta(base,"authoritative_dpr_edition") or policy()["edition"]
        cell=base.execute("SELECT id FROM cell WHERE who=? AND level=? AND lane=?",(person,level,lane)).fetchone()[0]
        complete=base.execute("SELECT proof FROM current_cell WHERE edition=? AND cell=?",(parent,cell)).fetchone()
        if not complete or rule and not proven(base,parent,cell,rule):raise NeedsReplay(("the original fixed roster is not signed",who,shelf,level,lane))
        fixed={r["profile"]:r for r in base.execute("""SELECT f.profile,f.provenance,v.body FROM current_fixed f JOIN current_value v
               ON f.measurement=v.measurement WHERE f.edition=? AND f.who=? AND f.level=? AND f.lane=?""",(parent,person,level,lane))}
        weighted_parts(weights,fixed);used=0
        for name in sorted(weights):
            w=weights[name]
            if not w:continue
            r=fixed[name];record(db,edition,person,level,lane,name,w,unpack(r["body"]),unpack(r["provenance"]));used+=1
        receipt=aggregate(db,edition,cell,person,level,lane)
        certify(db,edition,cell,rule,receipt)
        db.execute("UPDATE task SET status='done',receipt=?,lease=NULL,updated_at=? WHERE id=?",(receipt,now(),task["key"]));db.commit()
    return used

def deployment(card,scenes,who,shelf,lane):
    """Reprice only jointly realizable states, retaining each actor's resources and timing."""
    from dataclasses import replace
    from dpr.area_conditions import PreparedScopes
    from dpr.resource_matrix.subclasses.deployment import scope_name
    from .scenes import applies
    requirements=[s["parameters"] for s in scenes if s["id"]==PREP and s["op"]=="mix" and applies(s,who,card.lv,lane)
                  and (not s["parameters"].get("shelves") or shelf in s["parameters"]["shelves"])]
    if not requirements:return card
    if len(requirements)!=1:raise ValueError("one joint preparation mixture per case")
    spec=requirements[0]
    if spec.get("profiles") and card.label not in spec["profiles"]:return card
    chosen=spec.get("variants",["base"]);new=dict(card.scopes)
    for v in chosen:
        if v not in new:raise ValueError(("unknown resource opportunity budget",v))
        current=new[v];by_name={scope_name(s):s for s in current}
        if "weights" in spec:
            weights={k:float(w) for k,w in spec["weights"].items()}
            weighted_parts(weights,by_name);new[v]={s:weights.get(scope_name(s),0.) for s in current}
        else:
            tag=spec.get("tag");share=spec.get("share")
            if not isinstance(tag,str) or not isinstance(share,(float,int)) or not isfinite(share) or not 0<=share<=1:
                raise ValueError("a joint preparation mix names actual weights or one tag's target share")
            positive=fsum(w for s,w in current.items() if tag in s);negative=fsum(w for s,w in current.items() if tag not in s)
            if (share>0 and not positive) or (share<1 and not negative):
                raise NeedsReplay(("requested preparation absent from this fixed career",who,card.lv,card.label,tag,v))
            new[v]={s:(w*share/positive if positive else 0.) if tag in s else
                       (w*(1-share)/negative if negative else 0.) for s,w in current.items()}
        if abs(fsum(new[v].values())-1)>1e-12:raise ValueError("real preparation masses must still sum to one")
    if hasattr(card.scopes,"owner"):new=PreparedScopes(new,*card.scopes.owner)
    return replace(card,scopes=new,choices={**card.choices,"fixed_preparation_intervention":spec})
