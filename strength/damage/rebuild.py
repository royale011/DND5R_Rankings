"""Rebuild physical DPR from purchased character sheets, without the migration queues.

The resource catalog supplies identities, source permissions and level caps. No
rank, DPR endpoint, previous party winner or scratch database seeds a cold roll.
Run plans are durable and can be partitioned by the complete character, shelf
and level. Each worker writes its own directory; an archive is never writable.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sqlite3
import sys
import time
from collections import Counter
from contextlib import closing
from functools import lru_cache
from pathlib import Path

from .store import LANES, ROOT, calculation_name, connection, create, digest, file_sha, unpack

SCHEMA = "strength-damage-rebuild/1"
CONTROL = ("Bard","Fighter","Ranger","Rogue")


def write(path, obj):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_name(path.name+f".{os.getpid()}.new")
    temp.write_text(json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2)+"\n","utf8")
    os.replace(temp,path)


def roster(shared):
    """Return printed, grade-eligible shelves and the separately labelled references."""
    shared=Path(shared);allowed={}
    with (shared/"public-scope.csv").open(encoding="utf-8-sig",newline="") as h:
        for r in csv.DictReader(h):
            if r["status"]=="included":
                if r["identity"] in allowed:raise ValueError(("duplicate public identity",r["identity"]))
                allowed[r["identity"]]=int(r["level_limit"])
    with closing(connection(shared/"resource-index.sqlite3")) as db:
        people={r[0]:(r[1],r[2]) for r in db.execute("SELECT identity,class_name,limit_level FROM career")}
        shelves={(r[0],r[1]) for r in db.execute("SELECT DISTINCT identity,variant FROM shelf") if r[0] in allowed}
    if {who for who,_ in shelves}!=set(allowed):raise ValueError("one or more admitted careers lack their source permissions")
    extra="Gunslinger/Spellslinger/ValdaGunslinger"
    if (extra,"related") in shelves:shelves.add((extra,"selective"))
    rows=[]
    for who,shelf in sorted(shelves):
        cls,cap=people[who]
        if cap!=allowed[who]:raise ValueError(("career and scope disagree about the printed level cap",who))
        rows.append((who,shelf,cls,cap,"public"))
    rows.extend((cls+" [已付款本职]","same",cls,20,"paid-comparison") for cls in CONTROL if cls in allowed)
    rows.extend((who,"same",who,20,"reference") for who in ("EldritchKnight","ValorTurret"))
    return rows


def _filter_rows(rows,identities=None,levels=None,lanes=None,shelves=None):
    ids=set([identities] if isinstance(identities,str) else identities or ())
    levels=set(levels or range(1,21));lanes=tuple(lanes or LANES);ss=set(shelves or ())
    if not set(lanes)<=set(LANES) or len(set(lanes))!=len(lanes) or not levels<=set(range(1,21)):
        raise ValueError("invalid DPR lane or printed level")
    if ids and ids-{r[0] for r in rows}:raise KeyError(sorted(ids-{r[0] for r in rows}))
    for who,book,cls,cap,role in rows:
        if ids and who not in ids or ss and book not in ss:continue
        for lv in sorted(levels):
            if lv<=cap:yield who,book,lv,cls,role,lanes


def prepare(output_dir,shared_dir,*,identities=None,levels=None,lanes=None,shelves=None):
    """Create INPUT addresses only, with no dependency on a previous damage database."""
    out=Path(output_dir).resolve();shared=Path(shared_dir).resolve()
    if (out/"release.json").exists() or out==shared:raise ValueError("choose a separate unpublished output directory")
    roster_rows=roster(shared);cases=list(_filter_rows(roster_rows,identities,levels,lanes,shelves))
    req={"identities":sorted(set([identities] if isinstance(identities,str) else identities or ())),
         "levels":sorted(set(levels or range(1,21))),"lanes":list(lanes or LANES),"shelves":sorted(set(shelves or ()))}
    policy={"schema":SCHEMA,"scope_sha256":file_sha(shared/"public-scope.csv"),"roster_sha256":digest(roster_rows),
            "selection":req,"eligible_character_shelves":len(roster_rows),
            "requested_cases":len(cases),"expected_cells":sum(len(c[-1]) for c in cases)}
    out.mkdir(parents=True,exist_ok=True)
    old=out/"damage-rebuild-inputs.json"
    if old.exists() and json.loads(old.read_bytes())!=policy:raise ValueError("this output belongs to a different input selection")
    from .replay import result_tables
    with closing(create(out)) as db:
        result_tables(db)
        for who,book,lv,cls,role,ls in cases:
            db.execute("INSERT OR IGNORE INTO identity(identity,shelf,calculation_key,base,method) VALUES(?,?,?,?,?)",
                       (who,book,calculation_name(who,book),cls,role))
            p=db.execute("SELECT id FROM identity WHERE identity=? AND shelf=?",(who,book)).fetchone()[0]
            db.executemany("INSERT OR IGNORE INTO cell(who,level,lane) VALUES(?,?,?)",((p,lv,l) for l in ls))
        db.commit()
    write(old,policy)
    return policy


def _sha_files(paths):
    names=sorted({p.relative_to(ROOT).as_posix() for p in paths if p.is_file()})
    return digest([(n,digest((ROOT/n).read_bytes().replace(b"\r\n",b"\n")) if Path(n).suffix in (".py",".mjs",".inc") else file_sha(ROOT/n)) for n in names])


@lru_cache(maxsize=1)
def algorithm():
    """Fingerprint current executable rules, character purchases and fixed decision policy."""
    from .rebuild_archive import closure
    from .rebuild_code import programs
    here=ROOT/"docs/work-notes/published-coverage"
    modules=[ROOT/f for f in programs()["purchase_guard_files"]]
    modules += [here/n for n in ("warlord-pack-assets.json","warlord-banners.json","warlord_rules.json",
                "setting-damage-opportunity-priors.csv.gz","official-barbs-dpr-eligibility.csv.gz","valda-selective-loadouts.csv","dpr-retained-actions.csv")]
    return digest((SCHEMA,closure(),_sha_files(modules)))


def _changes(change):
    from .planner import payload
    from .scenes import TARGET_ID
    data=payload(change)
    for s in data["scenes"]:
        if s["id"] not in (TARGET_ID,"damage.profile","damage.preparation","damage.equipment.stock","known_days","adventure_days"):
            raise ValueError(("unsupported encounter state; supply an executable target or state rule",s["id"]))
    return data


def work_cells(output_dir):
    with closing(connection(Path(output_dir)/"damage.sqlite3")) as db:
        return [tuple(r) for r in db.execute("""SELECT i.identity,i.shelf,c.level,c.lane,i.base FROM cell c
               JOIN identity i ON i.id=c.who ORDER BY i.identity,i.shelf,c.level,c.lane""")]


def impact(output_dir,shared_dir,change,*,identity=None,levels=None,lanes=None,shelves=None):
    """Select legal RHS dependencies. Event-level decisions are checked on the actual purchased cards at run time."""
    from unittest.mock import patch
    with patch.dict(os.environ,{"DND5R_DPR_SHARED":str(Path(shared_dir).resolve())}):
        return _impact(output_dir,shared_dir,change,identity=identity,levels=levels,lanes=lanes,shelves=shelves)


def _impact(output_dir,shared_dir,change,*,identity=None,levels=None,lanes=None,shelves=None):
    from .store import legacy_imports
    from .planner import eligible
    from strength.resources import Catalog
    data=_changes(change);output=Path(output_dir);shared=Path(shared_dir)
    if data["resources"]:legacy_imports()
    ids={identity} if isinstance(identity,str) else set(identity or ())
    levels=set(levels or range(1,21)); ls=set(lanes or LANES);ss=set(shelves or ())
    changed=[]
    from contextlib import nullcontext
    with (Catalog(shared) if data["resources"] else nullcontext(None)) as cat:
        rules=[]
        for x in data["resources"]:
            r=cat.get(x["id"]);op=x["op"];d=x.get("definition",{});p=x.get("parameters",{})
            if op not in ("ban","modify","add") or (r is None and (op!="add" or not d)):raise ValueError(("unknown or incomplete resource",x))
            gate={**p,**d.get("eligibility",p.get("eligibility",{}))}
            if d.get("eligible_classes"):gate["classes"]=d["eligible_classes"]
            if d.get("min_level"):gate["min_level"]=d["min_level"]
            if r is None and not (gate.get("identities") or gate.get("classes") or gate.get("source")):
                raise ValueError(("new resource eligibility is unresolved",x["id"]))
            rules.append((x,r,gate))
        for who,shelf,lv,lane,cls in work_cells(output):
            if ids and who not in ids or lv not in levels or lane not in ls or ss and shelf not in ss:continue
            reasons=[]
            for x,r,gate in rules:
                allowed_lanes=gate.get("lanes",x.get("definition",{}).get("lanes"))
                if allowed_lanes and lane not in allowed_lanes:continue
                current=eligible(cat,who,shelf,lv,r,gate)
                # A common chassis feature can be indexed only on its class,
                # even though the character who actually pays for it has a subclass.
                constrained=bool(gate.get("identities") and who not in gate["identities"])
                if not current and r and not constrained:
                    raw=dict(gate);raw.pop("identities",None)
                    sources=[]
                    if who=="EldritchKnight":sources=[("Fighter/Eldritch Knight/XPHB",lv),("Fighter",lv)]
                    elif who=="ValorTurret":
                        from dpr.resource_matrix.model import turret_levels
                        sources=[(c,v) for c,v in zip(("Fighter","Warlock","Bard"),turret_levels(lv)) if v]
                    elif r["kind"]=="classFeature":
                        sources=[(who.removesuffix(" [已付款本职]"),lv),(cls,lv)]
                        sources.extend((v[0],lv) for v in cat.conn.execute("SELECT identity FROM career WHERE class_name=? AND identity LIKE 'base:%'",(cls,)))
                    current=any(eligible(cat,ref,shelf,ref_level,r,raw) for ref,ref_level in sources)
                if current:reasons.append(x["id"])
                if r and r["name"]=="Silvery Barbs" and gate.get("actor","all")=="all":reasons.append("external helper:"+x["id"])
            from .scenes import applies
            for s in data["scenes"]:
                if s["id"] in ("known_days","adventure_days"):continue
                p=s.get("parameters",{})
                if applies(s,who,lv,lane) and (not p.get("shelves") or shelf in p["shelves"]):
                    if s["id"]=="damage.equipment.stock" and cls!="Warlord":continue
                    reasons.append(s["id"])
            if reasons or not any(data.values()):changed.append({"identity":who,"shelf":shelf,"level":lv,"lane":lane,"class":cls,"reasons":sorted(set(reasons))})
    return {"change":data,"rows":changed,"count":len(changed),"total_available":len(work_cells(output)),
            "coverage":"purchased and newly eligible candidates are resolved jointly at the level of each lane"}


def run(output_dir,shared_dir,change=None,*,identity=None,levels=None,lanes=None,shelves=None,source_revision="current",
        predecessor=None,max_cases=None,part=0,parts=1):
    # A source-book update must never meet module-level spell catalogs cached by
    # a different edition of the books. The public Python API has the same
    # isolation as the CLI, even when called by a long-lived orchestration service.
    import subprocess
    request=dict(output_dir=str(Path(output_dir).resolve()),shared_dir=str(Path(shared_dir).resolve()),change=change,
                 identity=identity,levels=levels,lanes=lanes,shelves=shelves,source_revision=source_revision,
                 predecessor=str(Path(predecessor).resolve()) if predecessor else None,max_cases=max_cases,part=part,parts=parts)
    child=subprocess.run([sys.executable,"-B","-X","utf8","-m","strength.damage.rebuild_worker"],
                         cwd=ROOT,env={**os.environ,"DND5R_DPR_SHARED":request["shared_dir"],"DND5R_RESOURCE_ARCHIVES":"0"},
                         input=json.dumps(request,ensure_ascii=True).encode(),capture_output=True)
    if child.returncode:raise RuntimeError(child.stderr.decode("utf8","replace") or child.stdout.decode("utf8","replace"))
    return json.loads(child.stdout.decode("utf8").strip().splitlines()[-1])


def run_named(output_dir,shared_dir,identities=None,levels=None,*,refresh_cards=False):
    """Regenerate the manuscript lanes in a clean source generation, from the book and original selections."""
    import subprocess
    req=dict(output_dir=str(Path(output_dir).resolve()),shared_dir=str(Path(shared_dir).resolve()),
             identities=identities,levels=levels,refresh_cards=refresh_cards)
    child=subprocess.run([sys.executable,"-B","-X","utf8","-m","strength.damage.rebuild_worker","named"],
                         cwd=ROOT,env={**os.environ,"DND5R_DPR_SHARED":req["shared_dir"],"DND5R_RESOURCE_ARCHIVES":"0"},
                         input=json.dumps(req,ensure_ascii=True).encode(),capture_output=True)
    if child.returncode:raise RuntimeError(child.stderr.decode("utf8","replace") or child.stdout.decode("utf8","replace"))
    return json.loads(child.stdout.decode("utf8").strip().splitlines()[-1])


def verify(output_dir,edition,expected=None):
    from .handoff import COLUMNS
    from math import fsum,isclose
    root=Path(output_dir);keys=work_cells(root);wanted={(w,s,l,a) for w,s,l,a,c in keys}
    if expected is not None:wanted={tuple(v) for v in expected}
    seen=set();row_keys=[];nfix=0
    with closing(connection(root/"damage.sqlite3")) as db:
        for r in db.execute("""SELECT i.identity,i.shelf,c.level,c.lane,q.* FROM current_cell q JOIN cell c ON q.cell=c.id
                           JOIN identity i ON i.id=c.who WHERE edition=? ORDER BY i.identity,i.shelf,c.level,c.lane""",(edition,)):
            k=(r["identity"],r["shelf"],r["level"],r["lane"]);seen.add(k)
            if k not in wanted:continue
            fixed=list(db.execute("""SELECT f.profile,f.weight,f.measurement,f.receipt,v.body,v.sha256 FROM current_fixed f
                    JOIN identity i ON i.id=f.who JOIN current_value v ON v.measurement=f.measurement
                    WHERE f.edition=? AND i.identity=? AND i.shelf=? AND level=? AND lane=? ORDER BY f.profile""",(edition,*k)))
            if abs(fsum(float(x["weight"]) for x in fixed)-1)>1e-11 or len(fixed)!=r["profile_count"] or digest([tuple(v)[:4] for v in fixed])!=r["proof"]:raise ValueError(("invalid fixed shares",k))
            groups=[[] for _ in COLUMNS]
            for item in fixed:
                if digest(item["body"])!=item["sha256"]:raise ValueError(("physical output differs",k))
                v=unpack(item["body"]);nums=[v[vw][fld] for fld in ("attributed","pct","unitAttributed") for vw in ("N","own")]+[v[x] for x in ("base","unit","scarce","rich")]
                for g,n in zip(groups,nums,strict=True):g.append(float(item["weight"])*n)
            if any(fsum(g)!=r[col] for g,col in zip(groups,COLUMNS,strict=True)):raise ValueError(("raw full-precision aggregate differs",k))
            row_keys.append((k, r["proof"],*[r[n] for n in COLUMNS]));nfix+=len(fixed)
    return {"complete":wanted<=seen,"edition":edition,"expected":len(wanted),"signed":len(wanted&seen),"fixed_cards":nfix,
            "missing":sorted(wanted-seen),"scope_values_sha256":digest(row_keys)}


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("verb",choices=("prepare","impact","run","verify","workspace","audit","named","preserve","source-diff","target-diff"))
    ap.add_argument("--output",type=Path,required=True);ap.add_argument("--shared",type=Path);ap.add_argument("--change",type=Path)
    ap.add_argument("--identity",nargs="+");ap.add_argument("--levels",type=int,nargs="+");ap.add_argument("--lanes",nargs="+")
    ap.add_argument("--shelves",nargs="+");ap.add_argument("--edition");ap.add_argument("--predecessor",type=Path);ap.add_argument("--source-revision",default="current")
    ap.add_argument("--max-cases",type=int);ap.add_argument("--part",type=int,default=0);ap.add_argument("--parts",type=int,default=1);ap.add_argument("--json",type=Path)
    ap.add_argument("--resource",nargs="+");ap.add_argument("--before",type=Path);ap.add_argument("--after",type=Path)
    ap.add_argument("--refresh-cards",action="store_true")
    args=ap.parse_args();shared=args.shared;out=args.output
    query=dict(identity=args.identity,levels=args.levels,lanes=args.lanes,shelves=args.shelves)
    change=json.loads(args.change.read_bytes()) if args.change else None
    if args.verb in ("source-diff","target-diff"):
        if not args.before or not args.after:ap.error("provide --before and --after catalogs or XMM JSON")
        from .rebuild_delta import source_delta,target_delta
        if args.verb=="source-diff":
            handlers={r["id"]:r for r in (change or {}).get("resources",())}
            res=source_delta(args.before,args.after,resource_ids=args.resource,handlers=handlers)
        else:res=target_delta(args.before,args.after)
        if not args.json:args.json=out
    elif args.verb=="workspace":
        from .rebuild_inputs import workspace
        res=workspace(out)
    elif args.verb=="audit":
        from .rebuild_inputs import audit
        res=audit(ROOT)
    elif args.verb=="verify":
        if not args.edition:ap.error("verify requires --edition")
        res=verify(out,args.edition)
    elif not shared:ap.error("this command requires --shared containing the source catalog and public scope")
    elif args.verb=="preserve":
        if not args.predecessor:ap.error("preserve requires an immutable --predecessor archive")
        from .rebuild_archive import pack
        cases=[(w,s,lv,lane) for w,s,lv,cls,role,ls in _filter_rows(roster(shared),args.identity,args.levels,args.lanes,args.shelves) for lane in ls]
        res=pack(args.predecessor,out,cases,release=None if args.source_revision=="current" else args.source_revision)
    elif args.verb=="prepare":res=prepare(out,shared,identities=args.identity,levels=args.levels,lanes=args.lanes,shelves=args.shelves)
    elif args.verb=="impact":res=impact(out,shared,change,**query)
    elif args.verb=="named":
        res=run_named(out,shared,args.identity,args.levels,refresh_cards=args.refresh_cards)
    else:res=run(out,shared,change,**query,source_revision=args.source_revision,predecessor=args.predecessor,
                 max_cases=args.max_cases,part=args.part,parts=args.parts)
    if args.json:write(args.json,res)
    else:print(json.dumps(res,ensure_ascii=False))
    if args.verb=="verify" and not res["complete"]:return 2
    return 0

if __name__=="__main__":
    raise SystemExit(main())
