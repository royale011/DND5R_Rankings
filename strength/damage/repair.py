"""Keep superseded vector receipts, then requeue only builds whose actual preparation changed."""
from contextlib import closing
from pathlib import Path
import sqlite3
from .store import connection,packed,unpack
import json

def paid_profiles(output):
    with closing(connection(Path(output)/"damage.sqlite3",write=True)) as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS superseded_fixed AS SELECT *,'' AS reason FROM current_fixed WHERE 0;
        CREATE TABLE IF NOT EXISTS superseded_cells AS SELECT *,'' AS reason FROM current_cell WHERE 0;
        """)
        targets=set()
        for r in db.execute("""SELECT f.edition,f.who,f.level,f.lane,f.profile,f.provenance FROM current_fixed f JOIN identity i ON i.id=f.who
                               WHERE i.method='branch-pair'"""):
            p=unpack(r["provenance"])
            if p.get("preparation_policy")!="source-paid-v2":targets.add((r["edition"],r["who"],r["level"],r["lane"]))
        why="source-paid-v2 explicitly pairs the already paid feat/origin and the source card"
        with db:
            for key in targets:
                db.execute("""INSERT INTO superseded_fixed SELECT *,? FROM current_fixed WHERE edition=? AND who=? AND level=? AND lane=?""",(why,*key))
                db.execute("""DELETE FROM current_fixed WHERE edition=? AND who=? AND level=? AND lane=?""",key)
                cell=db.execute("SELECT id FROM cell WHERE who=? AND level=? AND lane=?",key[1:]).fetchone()[0]
                db.execute("INSERT INTO superseded_cells SELECT *,? FROM current_cell WHERE edition=? AND cell=?",(why,key[0],cell))
                db.execute("DELETE FROM current_cell WHERE edition=? AND cell=?",(key[0],cell))
                db.execute("UPDATE task SET status='queued',receipt=NULL WHERE edition=? AND who=? AND level=? AND lane=?",key)
    return len(targets)

def reclaim(output,request):
    from .assignment import policy
    from .store import LANES
    from .replay import replay
    folder=Path(output);dispatch=folder/"damage-work"/request["dispatcher"]
    record=json.loads(dispatch.read_text("utf8"))
    if request.get("source_case"):
        name,shelf,lv=request["source_case"]
        observed=any((row.get("identity"),row.get("shelf"),row.get("level"))==(name,shelf,lv) and request["physical_key"] in row.get("error","")
                     for row in record.get("failed",()))
    else:observed=any(row.get("group")==request["reported_group"] and request["physical_key"] in row.get("error","") for row in record.get("failed",()))
    if not observed:
        raise ValueError(("the named cohort was not released by its previous owner",request["reported_group"]))
    pairs=request["members"];est=policy()["edition"];published={}
    for identity,shelf,level in pairs:
        if request.get("any_flow_seat"):
            from .planner import plan
            from .replay import _run_taskset
            from .cohort_lock import claim,HeldByCurrentWorker
            proposal=plan(folder,identity=identity,shelves=[shelf],levels=[level],register=True)
            if len(proposal["tasks"])!=6:raise ValueError(("not six released legal lanes",identity,shelf,level))
            with claim(folder,identity,shelf,level,est) as locked:
                if not locked:raise HeldByCurrentWorker((identity,shelf,level))
                result=_run_taskset(folder,proposal["tasks"],released_flow_error=True)
        else:
            from .menu_leases import TRANSITION,other_work_first
            from contextlib import nullcontext
            with (other_work_first() if request["physical_key"]==TRANSITION else nullcontext()):
                result=replay(folder,identity=identity,shelves=[shelf],levels=[level])
        if result.get("held_by_other_current_worker") or result.get("deferred_shared_lanes"):
            from .cohort_lock import HeldByCurrentWorker
            raise HeldByCurrentWorker((identity,shelf,level))
        with closing(connection(folder/"damage.sqlite3")) as db:
            six={r["lane"]:r["proof"] for r in db.execute("""SELECT c.lane,v.proof FROM current_cell v
               JOIN cell c ON v.cell=c.id JOIN identity i ON c.who=i.id
               WHERE v.edition=? AND i.identity=? AND i.shelf=? AND c.level=?""",(est,identity,shelf,level))}
        if set(six)!=set(LANES):raise ValueError(("reclaimed cohort still has an unsigned lane",identity,shelf,level))
        published[identity+" | "+shelf]=six
    return {"reported_group":request["reported_group"],"physical_key":request["physical_key"],"revalidated_six_lanes":published}
