"""Measured end-to-end PC work for each completed real 20th-level full caster."""
from contextlib import closing
from math import fsum
from pathlib import Path
import json
import sqlite3
from .assignment import SLOTS,policy,slot_for
from .handoff import atomic
from .store import connection,digest

CLASSES=("Wizard","Druid","Sorcerer")
PREFER={10:"Wizard",12:"Druid",14:"Sorcerer"}
NEXT_CLASS={10:("Wizard","Sorcerer","Druid"),12:("Druid","Wizard","Sorcerer"),14:("Sorcerer","Wizard","Druid")}

def record(work,identity,shelf,level):
    if level!=20:return None
    folder=Path(work)
    # The three groups share the same source and fixed cell identity even when
    # multiple consumers have contributed separate short windows to one level.
    owner_class=identity.split("/",1)[0]
    if owner_class not in CLASSES:return None
    assigned=slot_for(identity,owner_class,level,shelf)
    if assigned is None:return None
    home=folder/SLOTS[assigned][0];source=home/"damage.sqlite3";timings=home/"damage-work/costs.sqlite3"
    if not source.is_file() or not timings.is_file():return None
    with closing(connection(source)) as db:
        want=(policy()["edition"],identity,shelf,level)
        method=db.execute("SELECT method FROM identity WHERE identity=? AND shelf=?",(identity,shelf)).fetchone()[0]
        actual=list(db.execute("""SELECT c.lane,v.proof,v.profile_count FROM current_cell v JOIN cell c ON c.id=v.cell
           JOIN identity i ON i.id=c.who WHERE v.edition=? AND i.identity=? AND i.shelf=? AND c.level=? ORDER BY c.lane""",want))
        if len(actual)!=6:return None
        fixed=db.execute("""SELECT count(*),count(distinct f.profile),count(distinct f.measurement) FROM current_fixed f JOIN identity i ON i.id=f.who
                  WHERE f.edition=? AND i.identity=? AND i.shelf=? AND f.level=?""",want).fetchone()
        keys={tuple(r) for r in db.execute("""SELECT f.lane,f.profile,f.measurement FROM current_fixed f JOIN identity i ON i.id=f.who
                  WHERE f.edition=? AND i.identity=? AND i.shelf=? AND f.level=?""",want)}
        if fixed[0]!=sum(r["profile_count"] for r in actual):raise ValueError(("incomplete costing denominator",identity,shelf,level))
    with closing(connection(timings)) as t:
        rows=[dict(r) for r in t.execute("SELECT id,at,pid,lanes,seconds,cpu_seconds,stats,error FROM cost WHERE identity=? AND shelf=? AND level=? ORDER BY id",
                     (identity,shelf,level))]
        precise=set()
        if t.execute("SELECT 1 FROM sqlite_master WHERE name='interval_fixed'").fetchone():
            precise={tuple(r) for r in t.execute("""SELECT q.lane,q.profile,q.measurement FROM interval_fixed q JOIN cost c ON c.id=q.cost
                              WHERE c.identity=? AND c.shelf=? AND c.level=?""",(identity,shelf,level))}
    for r in rows:r["stats"]=json.loads(r["stats"])
    made=sum(r["stats"].get("native_replays",0) for r in rows);inherited=sum(r["stats"].get("proven_identical_menus",0) for r in rows)
    single_complete=len(rows)==1 and not rows[0]["error"] and made+inherited==fixed[0]
    if not rows:coverage="signed before per-case timer; active time unknown"
    elif keys<=precise:coverage="complete fixed-key correspondence"
    elif single_complete:coverage="one complete numerical interval"
    else:coverage="cumulative measured intervals; earlier parts may predate per-key timing"
    result={"identity":identity,"class":owner_class,"source_family":method,"shelf":shelf,"level":level,"signed_lanes":6,"fixed_careers":fixed[1],"fixed_career_lanes":fixed[0],
        "distinct_signed_physical":fixed[2],"newly_evaluated_or_cache_repriced_fixed":made,"source_equivalent_fixed":inherited,
        "fixed_count_covered_by_measured_intervals":made+inherited>=fixed[0],"intervals":len(rows),
        "current_fixed_explicitly_linked_to_intervals":len(precise&keys),
        "cost_coverage":coverage,"full_active_cost_confirmed":bool(rows) and (single_complete or keys<=precise),
        "worker_active_seconds":fsum(r["seconds"] for r in rows) if rows else None,
        "python_cpu_seconds":fsum(r["cpu_seconds"] for r in rows) if rows else None,
        "physical_rolls":sum(r["stats"].get("new_physical_jobs",0) for r in rows),"physical_hits":sum(r["stats"].get("cold_or_warm_dice_reused",0) for r in rows),
        "cost_definition":"同一人物、书架和实际等级的所有工位活动区间之和，包含子进程投骰和该区间内的I/O，排队不计。Python自身CPU另列。",
        "source_unrounded":digest([tuple(r) for r in actual]),"interval_details":rows}
    key=digest((identity,shelf,level));atomic(folder/"tail-costs"/(key+".json"),json.dumps(result,ensure_ascii=False,indent=2).encode())
    if "/" in identity and rows and result["fixed_count_covered_by_measured_intervals"]:
        sample=json.dumps({"sample":key+".json","identity":identity,"shelf":shelf,"family":method}).encode()
        atomic(folder/"tail-costs"/("qualified-"+owner_class+".json"),sample)
        atomic(folder/"tail-costs"/("qualified-"+owner_class+"-"+method+".json"),sample)
    return result

def completed(work):
    folder=Path(work);found=[]
    for cls in CLASSES:
        slot=slot_for(cls,cls,20);f=folder/SLOTS[slot][0]/"damage.sqlite3"
        if not f.is_file():continue
        with closing(connection(f)) as db:
            cases=list(db.execute("""SELECT i.identity,i.shelf FROM current_cell v JOIN cell c ON c.id=v.cell JOIN identity i ON i.id=c.who
                 WHERE v.edition=? AND i.base=? AND c.level=20 GROUP BY i.id HAVING count(*)=6""",(policy()["edition"],cls)))
        for who,shelf in cases:
            x=record(folder,who,shelf,20)
            if x:found.append(x)
    return found
