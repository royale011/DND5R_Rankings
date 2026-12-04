"""Identify the formerly unkeyed degrees of freedom and validate only real shared-menu collisions."""
from collections import defaultdict
from contextlib import closing
from functools import cache
from pathlib import Path
from types import SimpleNamespace
import json
import os
from .assignment import policy,slot_for
from .store import connection,digest,unpack

def evidence_db(root):
    db=connection(Path(root)/"damage-geometry.sqlite3",write=True)
    db.execute("""CREATE TABLE IF NOT EXISTS observed(identity TEXT,shelf TEXT,level INTEGER,lane TEXT,profile TEXT,measurement TEXT,
          menu TEXT,independent_distribution TEXT,disposition TEXT,
          PRIMARY KEY(identity,shelf,level,lane,profile,measurement,menu)) WITHOUT ROWID""")
    return db

@cache
def owner_code(cls,identity,lv,lane,label):
    from .cards import registries
    from dpr.cleave import weapon_shares
    official,expanded,published=registries();spec=official.get(identity) or published.get(identity)
    if identity in expanded:spec=None
    name=spec.name if spec is not None else None
    if identity.startswith("Fighter/Eldritch Knight/"):cls="EldritchKnight";name=None
    option=label.split("|",1)[0] or "ordinary"
    rate=tuple(weapon_shares(cls,lv,SimpleNamespace(name=name) if name else None,option,v)
               for v in ("scarce","base","rich")) if lane.endswith("aoe") else ()
    return (rate,cls=="Ranger" and name=="Swarmkeeper" and lv>=5,
            cls=="Cleric" and name=="Arcana Domain" and lv>=17)

def inventory(root,*,enqueue=False):
    from .scope import included
    from .resume import pool
    root=Path(root);ed=policy()["edition"];active=defaultdict(list);all_policies=defaultdict(set);realizations={};live_bindings=set()
    with closing(connection(root/"damage.sqlite3")) as db:
        for table in ("current_fixed","archived_source_fixed","superseded_fixed"):
            if not db.execute("SELECT 1 FROM sqlite_master WHERE name=?",(table,)).fetchone():continue
            for r in db.execute(f"""SELECT i.identity,i.shelf,i.base,f.level,f.lane,f.profile,f.measurement,f.provenance
                      FROM {table} f JOIN identity i ON i.id=f.who WHERE f.edition=?
                      AND i.base IN ('Fighter','Barbarian','Ranger','EldritchKnight','ValorTurret','Paladin','Warlock','Bard','Cleric','Artificer')""",(ed,)):
                if (not r["lane"].endswith("aoe") and r["base"]!="Ranger" and not (r["base"]=="Cleric" and r["level"]>=17)) or r["level"]<3:continue
                proof=unpack(r["provenance"]);menu=proof.get("menu")
                if not menu or proof.get("source")=="expanded":continue
                code=owner_code(r["base"],r["identity"],r["level"],r["lane"],r["profile"])
                all_policies[menu].add(code)
                if table=="current_fixed":
                    entry=(r["identity"],r["shelf"],r["level"],r["lane"],r["profile"],r["measurement"],r["base"])
                    active[menu].append(entry);realizations[menu,*entry[:5],entry[5]]=proof["result"]
    from .graph import catalog_files
    for file in catalog_files((root,)):
        with closing(connection(file)) as graph:
            if graph.execute("SELECT 1 FROM sqlite_master WHERE name='geometry_use'").fetchone():
                live_bindings.update(tuple(x) for x in graph.execute("SELECT identity,shelf,level,lane,profile,menu,realization FROM geometry_use"))
            for menu,cls,who,lv,lane,choice in graph.execute("""SELECT u.menu,m.actor,c.identity,c.level,u.lane,c.profile
                    FROM menu_use u JOIN actor_card c ON c.key=u.card JOIN menu m ON m.key=u.menu"""):
                if menu in active:all_policies[menu].add(owner_code(cls,who,lv,lane,choice))
    candidates={k:v for k,v in active.items() if len(all_policies[k])>1}
    certified=set()
    for f in root.glob("damage-geometry*.sqlite3"):
        with closing(connection(f)) as receipts:
            if receipts.execute("SELECT 1 FROM sqlite_master WHERE name='observed'").fetchone():
                certified.update(tuple(r) for r in receipts.execute("SELECT identity,shelf,level,lane,profile,measurement,menu FROM observed"))
    d=root/"damage-work";programs=d/"geometry-audits"
    if enqueue:programs.mkdir(parents=True,exist_ok=True)
    jobs=defaultdict(list);outside=[]
    unverified=0;base_unverified=0
    from dpr.resource_matrix.model import CLASSES
    for k,refs in candidates.items():
        for name,shelf,level,lane,profile,measurement,cls in refs:
            if not included(root,name):continue
            if (name,shelf,level,lane,profile,measurement,k) in certified:continue
            if (name,shelf,level,lane,profile,k,realizations[k,name,shelf,level,lane,profile,measurement]) in live_bindings:continue
            unverified+=1
            if name in CLASSES:base_unverified+=1
            row=[lane,profile,measurement,k]
            if slot_for(name,cls,level,shelf) is not None:outside.append([name,shelf,level,*row]);continue
            jobs[name,shelf,level,cls].append(row)
    if enqueue:
        from .handoff import atomic
        directory=d/"priority"
        for (who,shelf,lv,cls),cases in jobs.items():
            req={"operation":"verify-funded-geometry","identity":who,"shelf":shelf,"level":lv,"cases":sorted(cases),"flow_pool":pool(cls,lv)}
            f="eligibility-"+digest(req)[:20]+".json"
            if not any((directory/s/f).exists() for s in ("pending","claimed","failed","complete")):
                atomic(directory/"pending"/f,json.dumps(req,ensure_ascii=False).encode())
        atomic(programs/"pc-needed.json",json.dumps(outside,ensure_ascii=False,separators=(",",":")).encode())
    signature=digest(sorted((k,who,s,lv,l,profile,measurement) for k,refs in candidates.items() for who,s,lv,l,profile,measurement,cls in refs))
    return {"different_effective_owner_patterns":len(candidates),"input_fixed_records":sum(map(len,candidates.values())),"unverified_current":unverified,"unverified_core_13":base_unverified,
            "candidate_fixed_reference_sha256":signature,
            "flow_subject_levels":len(jobs),"pc_fixed_records":len(outside),"examples":list(candidates)[:8]}

def validate(root,who,shelf,lv,cases,*,source_root=None):
    from .cohort_lock import claim,HeldByCurrentWorker
    ed=policy()["edition"];folder=Path(root)
    with claim(folder,who,shelf,lv,ed) as own:
        if not own:raise HeldByCurrentWorker((who,shelf,lv))
        return _validate(folder,Path(source_root) if source_root else folder,who,shelf,lv,cases)

def _validate(root,base,who,shelf,lv,cases):
    from .cards import all_builds
    from .graph import locate
    from .query import NeedsReplay
    from .execute import legal_actions
    from .geometry import match
    from .bonus_price import pricing
    from .source_revision import needed
    from dpr.resource_matrix import engine
    by=defaultdict(list)
    for lane,profile,measurement,menu in cases:by[profile].append((lane,measurement,menu))
    answer=[];root=Path(root);ed=policy()["edition"]
    with closing(connection(root/"damage.sqlite3")) as db:
        who_id=db.execute("SELECT id FROM identity WHERE identity=? AND shelf=?",(who,shelf)).fetchone()[0]
        for c in all_builds(who,lv,shelf):
            if c.label not in by:continue
            for lane,measurement,menu in by[c.label]:
                live=db.execute("SELECT v.body,f.provenance FROM current_fixed f JOIN current_value v ON f.measurement=v.measurement WHERE f.edition=? AND f.who=? AND f.level=? AND f.lane=? AND f.profile=? AND f.measurement=?",(ed,who_id,lv,lane,c.label,measurement)).fetchone()
                if not live:continue
                file=locate((root,base),menu,unpack(live[1]).get('result'),(who,shelf,lv,c.label,lane));base_solver=engine.solve_class_level
                with closing(connection(file)) as g,legal_actions(c),pricing(c,lane,{},base_solver):
                    equal,proof=match(g,menu,c,lane,unpack(live[0]),persist=False)
                answer.append({"lane":lane,"profile":c.label,"measurement":measurement,"menu":menu,"same":equal,"independent_scope":proof})
    changed=[r for r in answer if not r["same"]];updates=[]
    if changed:
        from .store import create
        from .replay import result_tables,_run_taskset
        from .planner import plan
        from .source_revision import certify
        from .handoff import COLUMNS
        groups=defaultdict(list)
        for r in changed:groups[r["lane"]].append(r)
        for lane,wrong in groups.items():
            with closing(create(root)) as db:
                result_tables(db)
                db.executescript("""CREATE TABLE IF NOT EXISTS previous_geometry_cell AS SELECT *,'' reason FROM current_cell WHERE 0;
                   CREATE TABLE IF NOT EXISTS previous_geometry_fixed AS SELECT *,'' reason FROM current_fixed WHERE 0;
                   CREATE TABLE IF NOT EXISTS corrected_geometry(edition TEXT,cell INTEGER,previous_proof TEXT,current_proof TEXT,
                       evidence TEXT,PRIMARY KEY(edition,cell,previous_proof,current_proof)) WITHOUT ROWID;
                   CREATE TABLE IF NOT EXISTS geometry_evidence(id TEXT PRIMARY KEY,details BLOB NOT NULL) WITHOUT ROWID;""")
                cell=db.execute("SELECT id FROM cell WHERE who=? AND level=? AND lane=?",(who_id,lv,lane)).fetchone()[0]
                old=db.execute("SELECT * FROM current_cell WHERE edition=? AND cell=?",(ed,cell)).fetchone()
                if not old:continue
                reason="measured actor-specific availability for the same formerly shared raw action list"
                with db:
                    db.execute("INSERT INTO previous_geometry_cell SELECT *,? FROM current_cell WHERE edition=? AND cell=?",(reason,ed,cell))
                    db.execute("DELETE FROM current_cell WHERE edition=? AND cell=?",(ed,cell))
                    db.execute("UPDATE task SET status='queued',receipt=NULL,lease=NULL WHERE edition=? AND who=? AND level=? AND lane=?",(ed,who_id,lv,lane))
                    for r in wrong:
                        key=(ed,who_id,lv,lane,r["profile"],r["measurement"])
                        where=" WHERE edition=? AND who=? AND level=? AND lane=? AND profile=? AND measurement=?"
                        db.execute("INSERT INTO previous_geometry_fixed SELECT *,? FROM current_fixed"+where,(reason,*key))
                        db.execute("DELETE FROM current_fixed"+where,key)
                    rule=needed(who,lv);certify(db,ed,cell,rule,"running")
            wanted=plan(base,identity=who,levels=[lv],shelves=[shelf],lanes=[lane],register=False)["tasks"]
            r=_run_taskset(root,wanted,receipts=False)
            with closing(connection(root/"damage.sqlite3",write=True)) as db:
                actual=db.execute("SELECT * FROM current_cell WHERE edition=? AND cell=?",(ed,cell)).fetchone()
                if not actual:raise ValueError(("missing source-repriced geometry cell",who,lv,lane,r))
                delta={k:actual[k]-old[k] for k in COLUMNS}
                receipt=digest((ed,cell,old["proof"],actual["proof"],wrong,delta))
                from .store import packed
                evidence={"edition":ed,"cell":cell,"old":old["proof"],"actual":actual["proof"],"wrong":wrong,"differences":delta,
                          "previous":{k:old[k] for k in COLUMNS}}
                with db:
                    db.execute("INSERT OR IGNORE INTO corrected_geometry VALUES(?,?,?,?,?)",(ed,cell,old["proof"],actual["proof"],receipt))
                    db.execute("INSERT OR IGNORE INTO geometry_evidence VALUES(?,?)",(receipt,packed(evidence)))
                updates.append({"lane":lane,"old":old["proof"],"corrected":actual["proof"],"old_percentages":{k:old[k] for k in COLUMNS},
                                "new_percentages":{k:actual[k] for k in COLUMNS},"differences":delta,"receipt":receipt})
    missing=[];replaced=[];seen={(r["lane"],r["profile"],r["measurement"]) for r in answer}
    with closing(connection(root/"damage.sqlite3")) as db,closing(evidence_db(root)) as evidence:
        for lane,profile,measurement,menu in cases:
            if (lane,profile,measurement) in seen:continue
            actual=db.execute("SELECT measurement FROM current_fixed WHERE edition=? AND who=? AND level=? AND lane=? AND profile=?",(ed,who_id,lv,lane,profile)).fetchone()
            if actual and actual[0]==measurement:missing.append((lane,profile))
            else:replaced.append((lane,profile,measurement,actual[0] if actual else None))
        if missing:raise ValueError(("registered fixed career no longer generated; inspect source revision",who,shelf,lv,missing))
        with evidence:
            for row in answer:
                cur=db.execute("SELECT measurement,provenance FROM current_fixed WHERE edition=? AND who=? AND level=? AND lane=? AND profile=?",
                    (ed,who_id,lv,row["lane"],row["profile"])).fetchone()
                if cur:
                    proof=unpack(cur["provenance"]);mk=proof.get("menu")
                    if mk:evidence.execute("INSERT OR REPLACE INTO observed VALUES(?,?,?,?,?,?,?,?,?)",(who,shelf,lv,row["lane"],row["profile"],
                        cur["measurement"],mk,row["independent_scope"] or "no conditional variables","verified equal" if row["same"] else "funded opportunity corrected"))
    record={"identity":who,"shelf":shelf,"level":lv,"results":answer,"corrected":updates,"already_superseded":replaced}
    from .handoff import atomic
    f=root/"damage-work/geometry-audits"/(digest((who,shelf,lv,cases))+".json")
    atomic(f,json.dumps(record,ensure_ascii=False,separators=(",",":")).encode())
    return record

def reissue_pre_fix_observations(root):
    from .resume import pool
    from .handoff import atomic
    root=Path(root);work=root/"damage-work";directory=work/"priority";issued=0
    with closing(connection(root/"damage.sqlite3")) as db:
        for p in (work/"geometry-audits").glob("*.json"):
            if p.name in ("pc-needed.json",):continue
            doc=json.loads(p.read_bytes())
            if not isinstance(doc,dict) or "results" not in doc or doc.get("corrected"):continue
            cases=[(r["lane"],r["profile"],r["measurement"],r["menu"]) for r in doc["results"] if not r["same"]]
            if not cases:continue
            who,s,lv=doc["identity"],doc["shelf"],doc["level"]
            cls=db.execute("SELECT base FROM identity WHERE identity=? AND shelf=?",(who,s)).fetchone()[0]
            req={"operation":"verify-funded-geometry","identity":who,"shelf":s,"level":lv,"cases":sorted(cases),"flow_pool":pool(cls,lv)}
            name="repair-geometry-"+digest(req)[:20]+".json"
            if not any((directory/q/name).exists() for q in ("pending","claimed","complete","failed")):
                atomic(directory/"pending"/name,json.dumps(req,ensure_ascii=False).encode());issued+=1
    return issued

def record_previous_equal(root):
    root=Path(root);d=root/"damage-work/geometry-audits";n=0
    with closing(evidence_db(root)) as db,db:
        for path in d.glob("*.json"):
            doc=json.loads(path.read_bytes())
            if not isinstance(doc,dict) or "results" not in doc:continue
            for r in doc["results"]:
                if not r["same"]:continue
                n+=db.execute("INSERT OR IGNORE INTO observed VALUES(?,?,?,?,?,?,?,?,?)",(doc["identity"],doc["shelf"],doc["level"],r["lane"],
                     r["profile"],r["measurement"],r["menu"],r["independent_scope"] or "no conditional variables","verified equal")).rowcount
    return n

def import_pc(root):
    """Match received PC attestations to the live measured fixed keys before publishing them."""
    from .assignment import registered_slot
    root=Path(root);reports=root/"damage-work/geometry-audits/pc-reports";ed=policy()["edition"];n=0
    with closing(evidence_db(root)) as db,closing(connection(root/"damage.sqlite3")) as values,db:
        for f in reports.glob("*.json"):
            packet=json.loads(f.read_bytes());request=dict(packet["request"]);request.pop("pid",None)
            if f.stem!=digest(request):raise ValueError(("PC geometry request/content mismatch",f.name))
            record=packet["result"]
            who,sh,lv=request["who"],request["shelf"],request["level"]
            if (record["identity"],record["shelf"],record["level"])!=(who,sh,lv):raise ValueError("PC geometry identity")
            person=values.execute("SELECT id,base FROM identity WHERE identity=? AND shelf=?",(who,sh)).fetchone()
            if not person or registered_slot(who,person["base"],lv,sh)!=request["slot"]:raise ValueError("unallocated PC geometry source")
            for v in record["results"]:
                current=values.execute("SELECT measurement,provenance FROM current_fixed WHERE edition=? AND who=? AND level=? AND lane=? AND profile=?",
                        (ed,person["id"],lv,v["lane"],v["profile"])).fetchone()
                if not current:continue
                menu=unpack(current["provenance"]).get("menu")
                if v["same"]:
                    if current["measurement"]!=v["measurement"] or menu!=v["menu"]:continue
                else:
                    proof=next((r for r in record["corrected"] if r["lane"]==v["lane"]),None)
                    if not proof:continue
                    hit=values.execute("SELECT 1 FROM corrected_geometry WHERE edition=? AND previous_proof=? AND current_proof=? AND evidence=?",
                                      (ed,proof["old"],proof["corrected"],proof["receipt"])).fetchone() if values.execute("SELECT 1 FROM sqlite_master WHERE name='corrected_geometry'").fetchone() else None
                    if not hit:continue
                n+=db.execute("INSERT OR IGNORE INTO observed VALUES(?,?,?,?,?,?,?,?,?)",(who,sh,lv,v["lane"],v["profile"],current["measurement"],
                           menu,v["independent_scope"] or "no conditional variables","verified on PC, actual signed keys matched")).rowcount
    return n

def finish(root,coverage):
    from .handoff import atomic,COLUMNS
    from .store import packed
    from math import fsum
    from dpr.resource_matrix.rank_bands import grade
    if coverage["unverified_current"]:raise ValueError(("source geometry cohort is not fully verified",coverage))
    root=Path(root);ed=policy()["edition"];changed=[];levels=defaultdict(dict)
    with closing(connection(root/"damage.sqlite3")) as db:
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='corrected_geometry'").fetchone():
            for r in db.execute("""SELECT i.identity,i.shelf,c.level,c.lane,c.who,t.previous_proof,t.current_proof,t.evidence,
                       v.proof final_proof,e.details FROM corrected_geometry t JOIN geometry_evidence e ON e.id=t.evidence JOIN cell c ON c.id=t.cell
                       JOIN identity i ON i.id=c.who JOIN current_cell v ON v.cell=t.cell AND v.edition=t.edition WHERE t.edition=?
                       ORDER BY i.identity,i.shelf,c.level,c.lane""",(ed,)):
                p=unpack(r["details"]);delta=p["differences"];lv=r["level"]
                changed.append({"identity":r["identity"],"shelf":r["shelf"],"level":lv,"lane":r["lane"],"before":p["previous"],
                                "differences_pp":delta,"old_proof":r["previous_proof"],"new_proof":r["current_proof"],"source":r["evidence"]})
                if r["final_proof"]==r["current_proof"]:levels[r["who"],r["identity"],r["shelf"],1+(lv>=5)+(lv>=11)+(lv>=17),r["lane"]][lv]=p["previous"]["central"]
        tiers=[]
        for (who,name,shelf,tier,lane),correction in levels.items():
            lo,hi=((1,4),(5,10),(11,16),(17,20))[tier-1]
            obs=list(db.execute("SELECT c.level,v.central FROM cell c JOIN current_cell v ON c.id=v.cell WHERE v.edition=? AND c.who=? AND c.lane=? AND c.level BETWEEN ? AND ? ORDER BY c.level",(ed,who,lane,lo,hi)))
            if len(obs)!=hi-lo+1:continue
            after=fsum(x[1] for x in obs)/len(obs);before=fsum(correction.get(x[0],x[1]) for x in obs)/len(obs)
            tiers.append({"identity":name,"shelf":shelf,"tier":tier,"lane":lane,"prior_pp":before,"actual_pp":after,
                          "grade_before":grade(lane,before,tier),"grade_actual":grade(lane,after,tier)})
    report={"edition":ed,"complete":True,"scope":coverage,"corrected_level_cases":changed,"tier_comparisons":tiers,
            "tier_grade_changes":[r for r in tiers if r["grade_before"]!=r["grade_actual"]]}
    atomic(root/"damage-geometry-ready.json",json.dumps(report,ensure_ascii=False,indent=2).encode())
    return report

def accept_revision(db,existing,row,edition,cell,person,lv,lane):
    """An explicit previous-input proof is required to supersede already published PC numbers."""
    from .handoff import COLUMNS
    from .store import packed
    has=db.execute("SELECT 1 FROM sqlite_master WHERE name='corrected_geometry'").fetchone()
    if has and db.execute("SELECT 1 FROM corrected_geometry WHERE edition=? AND cell=? AND previous_proof=?",
                          (edition,cell,row["proof"])).fetchone():
        old=db.execute("SELECT * FROM previous_geometry_cell WHERE edition=? AND cell=? AND proof=?",(edition,cell,row["proof"])).fetchone()
        if old and all(old[k]==row["values"][k] for k in COLUMNS):return "prior"
        for s in db.execute("""SELECT e.details FROM corrected_geometry c JOIN geometry_evidence e ON c.evidence=e.id
                    WHERE c.edition=? AND c.cell=? AND c.previous_proof=?""",(edition,cell,row["proof"])):
            description=unpack(s[0]);fixed={p:(measurement,proof) for p,w,measurement,receipt,proof in row["terms"]}
            if all(row["values"][k]==description["previous"][k] for k in COLUMNS) and all(
                    r["profile"] in fixed and fixed[r["profile"]][0]==r["measurement"] and fixed[r["profile"]][1].get("menu")==r["menu"]
                    for r in description["wrong"]):return "prior"
    for stamp,v in row.get("geometry_supersessions",{}).items():
        if (v["edition"],v["cell"],v["old"],v["actual"])!=(edition,cell,existing["proof"],row["proof"]):continue
        if digest((edition,cell,v["old"],v["actual"],v["wrong"],v["differences"]))!=stamp:raise ValueError("geometry proof checksum")
        if any(existing[k]!=v["previous"][k] or row["values"][k]-existing[k]!=v["differences"][k] for k in COLUMNS):
            raise ValueError("previous and current geometry proof do not reconstruct the ten submitted numbers")
        for correction in v["wrong"]:
            if correction["same"] or correction["lane"]!=lane or not correction["independent_scope"]:raise ValueError("unidentified geometry correction")
            previous=db.execute("SELECT measurement,provenance FROM current_fixed WHERE edition=? AND who=? AND level=? AND lane=? AND profile=?",
                               (edition,person,lv,lane,correction["profile"])).fetchone()
            if not previous or previous["measurement"]!=correction["measurement"] or unpack(previous["provenance"]).get("menu")!=correction["menu"]:
                raise ValueError("the corrected source had a different previous physical allocation")
        db.execute("CREATE TABLE IF NOT EXISTS previous_geometry_cell AS SELECT *,'' reason FROM current_cell WHERE 0")
        db.execute("CREATE TABLE IF NOT EXISTS previous_geometry_fixed AS SELECT *,'' reason FROM current_fixed WHERE 0")
        db.execute("""CREATE TABLE IF NOT EXISTS corrected_geometry(edition TEXT,cell INTEGER,previous_proof TEXT,current_proof TEXT,evidence TEXT,
                       PRIMARY KEY(edition,cell,previous_proof,current_proof)) WITHOUT ROWID""")
        db.execute("CREATE TABLE IF NOT EXISTS geometry_evidence(id TEXT PRIMARY KEY,details BLOB NOT NULL) WITHOUT ROWID")
        db.execute("INSERT INTO previous_geometry_cell SELECT *,? FROM current_cell WHERE edition=? AND cell=?",(stamp,edition,cell))
        db.execute("INSERT INTO previous_geometry_fixed SELECT *,? FROM current_fixed WHERE edition=? AND who=? AND level=? AND lane=?",(stamp,edition,person,lv,lane))
        db.execute("DELETE FROM current_cell WHERE edition=? AND cell=?",(edition,cell))
        db.execute("DELETE FROM current_fixed WHERE edition=? AND who=? AND level=? AND lane=?",(edition,person,lv,lane))
        db.execute("INSERT OR IGNORE INTO corrected_geometry VALUES(?,?,?,?,?)",(edition,cell,v["old"],v["actual"],stamp))
        db.execute("INSERT OR IGNORE INTO geometry_evidence VALUES(?,?)",(stamp,packed(v)))
        return "corrected"
    return None

def register_lineage(db,row,edition,cell):
    from .handoff import COLUMNS
    from .store import packed
    for stamp,v in row.get("geometry_supersessions",{}).items():
        if (v["edition"],v["cell"],v["actual"])!=(edition,cell,row["proof"]) or (
            digest((edition,cell,v["old"],v["actual"],v["wrong"],v["differences"]))!=stamp or
            any(row["values"][k]-v["previous"][k]!=v["differences"][k] for k in COLUMNS)):
            raise ValueError(("invalid source-geometry lineage for an incoming current result",stamp))
        db.execute("CREATE TABLE IF NOT EXISTS previous_geometry_cell AS SELECT *,'' reason FROM current_cell WHERE 0")
        db.execute("""CREATE TABLE IF NOT EXISTS corrected_geometry(edition TEXT,cell INTEGER,previous_proof TEXT,current_proof TEXT,evidence TEXT,
                       PRIMARY KEY(edition,cell,previous_proof,current_proof)) WITHOUT ROWID""")
        db.execute("CREATE TABLE IF NOT EXISTS geometry_evidence(id TEXT PRIMARY KEY,details BLOB NOT NULL) WITHOUT ROWID")
        db.execute("INSERT OR IGNORE INTO corrected_geometry VALUES(?,?,?,?,?)",(edition,cell,v["old"],v["actual"],stamp))
        db.execute("INSERT OR IGNORE INTO geometry_evidence VALUES(?,?)",(stamp,packed(v)))
