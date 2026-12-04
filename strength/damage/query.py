"""Read and reweight measured complete joint portfolios, without adding individual rider means."""
from contextlib import closing,ExitStack
from math import fsum,isclose,isfinite
from pathlib import Path
import sqlite3
from .store import connection,identity_id,physical_shard,unpack,get_meta
from .reference import physical_edition

class NeedsReplay(ValueError):
    """The proposed joint state has no signed joint outcome."""

def weighted_parts(masses,available):
    if any(not isfinite(v) or v<0 for v in masses.values()) or not isclose(fsum(masses.values()),1.,abs_tol=1e-10):
        raise ValueError("weights must be nonnegative and sum to one for this mutually exclusive allocation")
    missing=set(k for k,p in masses.items() if p)-set(available)
    if missing:raise NeedsReplay(("joint input not measured",sorted(missing)))

def outcome(raw,view,*,scopes=None):
    parts=raw.get("deployments",{}) or {"ordinary":raw}
    def take(row):
        if view=="base":return row["base"]-row["unit"],row["unit"]
        v=row.get(view)
        if not isinstance(v,dict) or not {"attributed","unitAttributed"}<=v.keys():
            raise NeedsReplay(("this view has no separately measured owner/deployment outcome",view))
        return v["attributed"]-v["unitAttributed"],v["unitAttributed"]
    if scopes is None:return take(raw)
    if raw.get("bannerOpportunity",{}).get("equipment") and view=="base":
        # The joint equipment×deployment values are reconstructed from the
        # individually measured gear-state decisions; a marginal is insufficient.
        if "bannerScopes" not in raw:
            raise NeedsReplay("custom deployment shares need the held-banner state receipts")
        parts={k:{**v,**raw["bannerScopes"].get(k,{})} for k,v in parts.items()}
    weighted_parts(scopes,parts)
    chosen=[(w,take(parts[s])) for s,w in scopes.items() if w]
    return tuple(fsum(w*v[i] for w,v in chosen) for i in (0,1))


def physical(output_dir,identity,level,lane,shelf="same",*,view="base",profile_weights=None,
             scope_weights=None,edition=None,variant_dir=None,allow_provisional=False):
    out=Path(output_dir)
    with ExitStack() as stack:
        db=stack.enter_context(closing(connection(out/"damage.sqlite3")))
        who=identity_id(db,identity,shelf)
        cell=db.execute("SELECT id FROM cell WHERE who=? AND level=? AND lane=?",(who,level,lane)).fetchone()
        if cell is None:raise KeyError((identity,level,lane,shelf))
        cell=cell[0];terms=[]
        parent_edition=physical_edition(db)
        source=db
        if variant_dir:
            delta=stack.enter_context(closing(connection(Path(variant_dir)/"damage.sqlite3")))
            actual=get_meta(delta,"variant_edition")
            from .variant import same_parent
            if not actual or (edition is not None and edition!=actual) or not same_parent(db,delta):
                raise ValueError(("wrong physical rule variant",edition,actual))
            edition=actual
            has=delta.execute("SELECT 1 FROM sqlite_master WHERE name='current_cell'").fetchone()
            complete=has and delta.execute("SELECT 1 FROM current_cell WHERE cell=? AND edition=?",(cell,edition)).fetchone()
            if complete:
                source=delta
            else:
                changed=delta.execute("SELECT method,affects_personal FROM required_cell WHERE cell=?",(cell,)).fetchone()
                if changed and changed["method"]!="reweight-saved-windows" and (view not in ("N","own") or changed["affects_personal"]):
                    raise NeedsReplay(("changed physical input has no signed result",identity,level,lane,view,edition))
                edition=parent_edition
        elif edition is None:
            edition=parent_edition
        if edition:
            complete=source.execute("SELECT * FROM current_cell WHERE edition=? AND cell=?",(edition,cell)).fetchone()
            if complete is None:raise NeedsReplay(("unfinished edition cell",edition,identity,level,lane))
            records=source.execute("""SELECT p.profile,p.weight,v.body,p.measurement,p.receipt FROM current_fixed p
                              JOIN current_value v ON v.measurement=p.measurement WHERE p.edition=? AND p.who=? AND p.level=? AND p.lane=? ORDER BY p.profile""",
                               (edition,who,level,lane))
            for r in records:terms.append((r["profile"],float(r["weight"]),unpack(r["body"]),r["measurement"],r["receipt"]))
        else:
            check=db.execute("SELECT party_verified FROM full WHERE cell=?",(cell,)).fetchone()
            if check is None:raise NeedsReplay(("no full resource receipt",identity,level,lane))
            if not allow_provisional and not check[0] and view not in ("N","own"):
                raise NeedsReplay(("teammate action alternatives still require confirmation",identity,level,lane))
            for r in db.execute("SELECT * FROM fixed WHERE cell=? ORDER BY profile,preparation",(cell,)):
                with closing(physical_shard(out,r["physics_key"])) as sh:
                    val=sh.execute("SELECT body,content_sha FROM payload WHERE key=?",(r["physics_key"],)).fetchone()
                if val is None:raise NeedsReplay(r["physics_key"])
                label=r["profile"]+("|scc=paid" if r["preparation"]=="True" else "|scc=unpaid")
                terms.append((label,float(r["weight"]),unpack(val["body"]),r["physics_key"],val["content_sha"]))
        weights={p:w for p,w,*_ in terms} if profile_weights is None else profile_weights
        weighted_parts(weights,{r[0] for r in terms})
        receipts=[];owner=[];deployed=[]
        for p,original,raw,measurement,proof in terms:
            w=weights.get(p,0.)
            if not w:continue
            scope=scope_weights.get(p) if scope_weights is not None else None
            if scope is not None and raw.get("bannerOpportunity",{}).get("equipment") and view=="base":
                from .graph import banner_scopes
                raw={**raw,"bannerScopes":banner_scopes((variant_dir,out),raw,level,lane)}
            a,b=outcome(raw,view,scopes=scope)
            owner.append(w*a);deployed.append(w*b)
            receipts.append(dict(profile=p,registered_weight=original,weight=w,scope_weights=scope,
                                 owner_hp_pct=a,deployed_hp_pct=b,physical_key=measurement,proof=proof))
        a=fsum(owner);b=fsum(deployed)
        return {"identity":identity,"level":level,"shelf":shelf,"lane":lane,"view":view,"owner_hp_pct":a,
                "deployed_hp_pct":b,"total_hp_pct":a+b,"choices":receipts}
