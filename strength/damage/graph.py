"""Read a signed joint menu and its event graph across immutable host shards."""
from contextlib import closing
from pathlib import Path
from .store import connection,unpack
from .query import NeedsReplay
from .reference import physical_edition

def catalog_files(roots):
    seen=set()
    for root in roots:
        if not root:continue
        root=Path(root)
        for f in (root/"damage-actions.sqlite3",*sorted(root.glob("damage-actions-*.sqlite3"))):
            if f in seen or not f.is_file():continue
            seen.add(f);yield f

def locate(roots,menu,measurement=None,site=None):
    found=None
    for f in catalog_files(roots):
        with closing(connection(f)) as db:
            if measurement is not None:
                present=db.execute('SELECT 1 FROM evaluation WHERE menu=? AND measurement_key=?',(menu,measurement)).fetchone()
            else:present=db.execute('SELECT 1 FROM menu WHERE key=?',(menu,)).fetchone()
            if not present:continue
            if site is None:return f
            if found is None:found=f
            owner=db.execute('''SELECT 1 FROM actor_card a JOIN menu_use u ON a.key=u.card
                WHERE a.identity=? AND a.shelf=? AND a.level=? AND a.profile=? AND u.lane=? AND u.menu=?''',(*site,menu)).fetchone()
            if owner:return f
    if found is not None:return found
    raise NeedsReplay(("action catalogue does not contain this signed complete menu",menu,measurement))

def decisions(roots,menu,measurement=None):
    f=locate(roots,menu,measurement)
    with closing(connection(f)) as db:
        r=db.execute("SELECT payload FROM conditional_receipt WHERE menu=? AND kind='post-pricing state selections'",(menu,)).fetchone()
    if r is None:raise NeedsReplay(("no signed selection per availability state",menu))
    return unpack(r[0])

def menu_details(roots,menu,*,include_sequences=True,measurement=None,site=None):
    from .actions import read_candidate
    f=locate(roots,menu,measurement,site)
    with closing(connection(f)) as db:
        r=dict(db.execute("SELECT * FROM menu WHERE key=?",(menu,)).fetchone());r["target"]=unpack(r["target"])
        candidates=[]
        for x in db.execute("SELECT * FROM menu_candidate WHERE menu=? ORDER BY role,ordinal",(menu,)):
            k=x["candidate"]
            row={"candidate":k,"role":x["role"],"ordinal":x["ordinal"],
                 "dependencies":[dict(y) for y in db.execute("SELECT selector,kind,resource_id FROM dependency WHERE candidate=? ORDER BY kind,selector",(k,))]}
            if include_sequences:
                from dataclasses import asdict
                row["action"]=asdict(read_candidate(db,k))
            candidates.append(row)
        evidence={x["kind"]:unpack(x["payload"]) for x in db.execute("SELECT * FROM conditional_receipt WHERE menu=?",(menu,))}
    return {"shard":f.name,"menu":r,"candidates":candidates,"opportunity_receipts":evidence}

def fixed_evidence(source_dir,identity,level,lane,profile,*,shelf="same",edition=None,variant_dir=None,include_sequences=True,include_resources=True):
    """Trace a displayed fixed contribution to choices, derived stats, paid actions and joint physical outcomes."""
    from contextlib import ExitStack
    from .store import get_meta,identity_id
    from .query import physical
    root=Path(source_dir);extra=None
    if variant_dir and (Path(variant_dir)/"damage.sqlite3").is_file():
        with closing(connection(Path(variant_dir)/"damage.sqlite3")) as delta:
            extra=get_meta(delta,"rebuild_action_source")
            if extra and not Path(extra).is_absolute():extra=(Path(variant_dir)/extra).resolve()
    roots=(variant_dir,extra,root)
    selected=physical(root,identity,level,lane,shelf,edition=edition,variant_dir=variant_dir,
                      profile_weights={profile:1.})
    witness=selected["choices"][0];k=witness["physical_key"]
    with ExitStack() as st:
        db=st.enter_context(closing(connection(root/"damage.sqlite3")));person=identity_id(db,identity,shelf)
        cls=db.execute("SELECT base FROM identity WHERE id=?",(person,)).fetchone()[0]
        if identity.startswith("Fighter/Eldritch Knight/"):cls="EldritchKnight"
        ed=edition or physical_edition(db)
        records=[]
        if variant_dir:
            delta=st.enter_context(closing(connection(Path(variant_dir)/"damage.sqlite3")))
            records.append((delta,edition or get_meta(delta,"variant_edition")))
            records.append((db,physical_edition(db)))
        else:records=[(db,ed)]
        for con,revision in records:
            if not revision:continue
            r=con.execute("""SELECT f.provenance,v.body FROM current_fixed f JOIN current_value v ON v.measurement=f.measurement
                WHERE f.edition=? AND f.who=? AND f.level=? AND f.lane=? AND f.profile=? AND f.measurement=?""",
                          (revision,person,level,lane,profile,k)).fetchone()
            if not r:continue
            original=unpack(r[0]);value=unpack(r[1])
            if "raw_key" in original:
                from .recipes import read
                g=read(roots,cls,original["raw_key"],include_sequences=include_sequences,site=(identity,shelf,level,profile,lane))
            else:
                receipt=None if 'bannerOpportunity' in value else original['result']
                g=menu_details(roots,original["menu"],include_sequences=include_sequences,measurement=receipt,site=(identity,shelf,level,profile,lane))
            if "menu" in original:
                for ref in sorted(catalog_files(roots),key=lambda file:file.name!=g['shard']):
                    with closing(connection(ref)) as graph:
                        q=graph.execute("""SELECT a.choice,a.derived,a.resources FROM actor_card a JOIN menu_use u ON u.card=a.key
                           WHERE a.identity=? AND a.level=? AND a.shelf=? AND a.profile=? AND u.lane=? AND u.menu=? LIMIT 1""",
                          (identity,level,shelf,profile,lane,original["menu"])).fetchone()
                    if q:
                        g["fixed_character"]={item:unpack(q[i]) for i,item in enumerate(("choices","derived","paid_resources"))}
                        break
                if "fixed_character" not in g:raise NeedsReplay(("fixed character choices absent from the published source graph",identity,level,profile,lane))
            if include_resources and (root/"resource-index.sqlite3").is_file():
                from .resource_links import links
                from .actions import dependencies
                from types import SimpleNamespace
                selectors={(v["selector"],v["kind"]) for r in g.get("candidates",()) for v in r["dependencies"]}
                for r in g.get("actions",{}).values():selectors.update(dependencies(SimpleNamespace(**r)))
                ref="Fighter/Eldritch Knight/XPHB" if identity=="EldritchKnight" else identity
                refs=[(ref,level)]
                if identity=="ValorTurret":
                    from dpr.resource_matrix.model import turret_levels
                    refs=[(c,l) for c,l in zip(("Fighter","Warlock","Bard"),turret_levels(level)) if l]
                selected={}
                for ref,lvl in refs:
                    for tag,ids in links(root,ref,shelf,lvl,selectors).items():
                        data=selected.setdefault(tag,{})
                        for x in ids:data[x["id"]]=x
                selected={k:[v[i] for i in sorted(v)] for k,v in selected.items()}
                g["published_resources"]=[{"selector":n,"role":kind,"possible_sources":ids} for (n,kind),ids in sorted(selected.items())]
            return {"edition":revision,"fixed":witness,"decision_proof":original,"input":g,"outcome":value,
                    "physical_implementations":[key for key in (original.get("physics"),value.get("source_state_kernel")) if key]}
    raise NeedsReplay(("a portable complete causal receipt has not yet been released for this observation",identity,level,lane,profile))

def build_evidence(root,identity,variant,level,lane,*,include_sequences=True):
    from .named_cards import card
    from .named_engine import RESULTS
    root=Path(root)
    with closing(connection(root/RESULTS)) as case:
        v=case.execute("SELECT * FROM lane WHERE identity=? AND variant=? AND level=? AND lane=?",(identity,variant,level,lane)).fetchone()
        from .named_defender import current
        if v is not None and not current(case,identity,variant,level,lane,v["source_card"],v["result"]):raise NeedsReplay(("updated manuscript combat rule",identity,variant,level,lane))
    if v is None:raise NeedsReplay(("named physical observation pending",identity,variant,level,lane))
    who=card(root,identity,level,variant)
    from .store import digest
    if digest(who)!=v["source_card"]:raise NeedsReplay(("named card has changed",identity,variant,level))
    return {"fixed_character":who,"source_card":v["source_card"],"fixed_result":v["result"],"physical":v["physical"],
            "input":menu_details((root,),v["menu"],include_sequences=include_sequences,measurement=v['result']),"outcome":unpack(v["payload"])}

def banner_scopes(roots,raw,level,lane):
    from .banners import opportunity_value
    from dpr.resource_matrix.subclasses.deployment import scope_name
    detail=raw["bannerOpportunity"];guards=raw.get("deployments",{}) or {"ordinary":raw}
    original=decisions(roots,detail["prior"])
    universe={scope_name(frozenset(row[0])):frozenset(row[0]) for row in original}
    if set(universe)!=set(guards):raise NeedsReplay(("banner deployment scopes differ",sorted(universe),sorted(guards)))
    values={name:{k:v[k] for k in ("base","unit","scarce","rich")} for name,v in guards.items()}
    for state in detail["equipment"]:
        after=decisions(roots,state["menu"],state['physical']);w=state["acquisition_weight_conditional"];gear=state["gear"]
        for name,scope in universe.items():
            for v in ("base","scarce","rich"):
                before_pair=opportunity_value(original,None,level,lane,gear,v,{scope:1.},target=raw["target"])
                after_pair=opportunity_value(after,None,level,lane,gear,v,{scope:1.},target=raw["target"])
                values[name][v]+=w*(after_pair[0]-before_pair[0])
                if v=="base":values[name]["unit"]+=w*(after_pair[1]-before_pair[1])
    return values
