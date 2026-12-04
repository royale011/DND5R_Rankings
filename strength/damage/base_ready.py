"""Publish the compact common 13-base, 20-level reference once its last physical result commits."""
import csv
from contextlib import closing
import gzip,io,json,os
from pathlib import Path
from .assignment import policy
from .store import connection,digest,file_sha
from .handoff import atomic,COLUMNS

def emit(folder,who=None):
    from dpr.resource_matrix.model import CLASSES
    names=tuple(v for v in CLASSES if v not in ("EldritchKnight","ValorTurret"))
    if len(names)!=13:raise ValueError(("expected 13 public base classes",names))
    root=Path(folder);receipt=root/"damage-13-base-ready.json";ed=policy()["edition"]
    if who is not None and who not in names:return
    with closing(connection(root/"damage.sqlite3")) as source:
        marks=",".join("?" for k in names)
        query=f"""SELECT i.identity,c.level,c.lane,v.* FROM cell c JOIN current_cell v ON c.id=v.cell JOIN identity i ON i.id=c.who
            WHERE v.edition=? AND i.identity IN ({marks}) AND i.shelf='same'"""
        rows=source.execute(query+" ORDER BY i.identity,c.level,c.lane",(ed,*names)).fetchall()
        if len(rows)!=13*20*6:return
        revision=digest([(r["identity"],r["level"],r["lane"],r["proof"]) for r in rows])
        if receipt.is_file():
            earlier=json.loads(receipt.read_bytes())
            if earlier.get("fixed_input_signature")==revision and earlier.get("recomputed_personal_gate_from_each_fixed_choice"):return
        from .geometry_audit import inventory,import_pc,record_previous_equal
        import_pc(root);record_previous_equal(root)
        risks=inventory(root)
        waiting=root/"damage-work/base-funding-pending.json"
        if risks["unverified_core_13"]:
            atomic(waiting,json.dumps({"fixed_input_signature":revision,"open_funded_inputs":risks["unverified_core_13"]}).encode())
            return
        terms=source.execute(f"""SELECT i.identity,f.level,f.lane,f.profile,f.weight,f.measurement,f.receipt FROM current_fixed f
            JOIN identity i ON i.id=f.who WHERE f.edition=? AND i.identity IN ({marks}) AND i.shelf='same'
            ORDER BY i.identity,f.level,f.lane,f.profile""",(ed,*names)).fetchall()
        from .store import unpack
        from math import fsum
        from collections import defaultdict
        projected={};fixed=[];sums=defaultdict(lambda:[[],[]])
        for r in terms:
            measurement=r["measurement"]
            if measurement not in projected:
                raw=source.execute("SELECT body,sha256 FROM current_value WHERE measurement=?",(measurement,)).fetchone()
                if digest(raw["body"])!=raw["sha256"]:raise ValueError(("base fixed physics modified",measurement))
                v=unpack(raw["body"])
                projected[measurement]=[v[view][field] for field in ("attributed","pct","unitAttributed") for view in ("N","own")]
            vals=projected[measurement];fixed.append({**dict(r),**dict(zip(COLUMNS[:6],vals,strict=True))})
            parts=sums[r["identity"],r["level"],r["lane"]];w=float(r["weight"])
            for dest,value in zip(parts,vals[:2],strict=True):dest.append(w*value)
        for r in rows:
            if [fsum(x) for x in sums[r["identity"],r["level"],r["lane"]]]!=[r["n"],r["own"]]:
                raise ValueError(("base individual preparation scores do not reproduce raw N/own",r["identity"],r["level"],r["lane"]))
    products={}
    for name,fields,values in (("damage-13-base-personal.csv.gz",("identity","level","lane",*COLUMNS,"proof"),rows),
           ("damage-13-base-fixed.csv.gz",("identity","level","lane","profile","weight","measurement","receipt",*COLUMNS[:6]),fixed)):
        stream=io.BytesIO()
        with gzip.GzipFile(fileobj=stream,filename="",mode="wb",mtime=0) as compressed,io.TextIOWrapper(compressed,encoding="utf8",newline="") as text:
            writer=csv.writer(text);writer.writerow(fields);writer.writerows([r[x] for x in fields] for r in values)
        out=root/name;atomic(out,stream.getvalue());products[name]={"sha256":file_sha(out),"rows":len(values)}
    answer={"complete":True,"edition":ed,"base_classes":names,"actual_levels":20,"rows":len(rows),"fixed":len(terms),"products":products,
            "fixed_input_signature":revision,"unverified_funding_collisions":0,"recomputed_personal_gate_from_each_fixed_choice":True,
            "unique_fixed_outcomes":len(projected)}
    if receipt.is_file():
        previous=json.loads(receipt.read_bytes())
        if "fixed_input_signature" in previous:
            atomic(root/"damage-work"/("base-input-before-"+previous["fixed_input_signature"][:20]+".json"),receipt.read_bytes())
    atomic(receipt,json.dumps(answer,ensure_ascii=False,indent=2).encode())
    waiting.unlink(missing_ok=True)
    return answer

def settle_pending(root):
    import time,fcntl
    root=Path(root);f=root/"damage-work/base-funding-pending.json"
    if not f.is_file() or time.time()-f.stat().st_mtime<180:return
    with (root/"damage-work/base-funding-check.lock").open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return
        if f.exists() and time.time()-f.stat().st_mtime>=180:emit(root)

def promoted(root,who,level):
    from .cohort_lock import claim,HeldByCurrentWorker
    from .planner import plan
    from .replay import _run_taskset
    from .assignment import slot_for
    from dpr.resource_matrix.model import CLASSES
    if who not in CLASSES or slot_for(who,who,level) is not None:raise ValueError(("not a FLOW-owned base reference",who,level))
    model=plan(root,identity=who,levels=[level],shelves=["same"],register=True)
    if len(model["tasks"])!=6:raise ValueError(("expected one complete base-level task",who,level))
    with claim(root,who,"same",level,model["edition"]) as locked:
        if not locked:raise HeldByCurrentWorker((who,"same",level))
        return _run_taskset(root,model["tasks"],promoted_base=True)

def prioritize(root):
    """Advance already-required base levels except any class/level still claimed by old warm workers."""
    from dpr.resource_matrix.model import CLASSES
    from .assignment import slot_for
    from .resume import pool
    root=Path(root);ed=policy()["edition"]
    state=root/"damage-work";p=state/"priority";hot=set()
    for name in state.glob("queue-*/dispatch-*.json"):
        d=json.loads(name.read_text("utf8"))
        if not (Path("/proc")/name.stem.split("-")[-1]).exists():continue
        for who,lv,_ in d.get("active",()):
            hot.add((who.split("/",1)[0],lv))
    added=[]
    with closing(connection(root/"damage.sqlite3")) as db:
        for who in CLASSES:
            for lv in range(1,21):
                if (who,lv) in hot or slot_for(who,who,lv) is not None:continue
                n=db.execute("""SELECT count(*) FROM current_cell q JOIN cell c ON q.cell=c.id JOIN identity i ON c.who=i.id
                  WHERE q.edition=? AND i.identity=? AND i.shelf='same' AND c.level=?""",(ed,who,lv)).fetchone()[0]
                if n==6:continue
                key=f"base13-{lv:02}-{who}.json"
                if any((p/q/key).exists() for q in ("pending","claimed","complete","failed")):continue
                atomic(p/"pending"/key,json.dumps({"operation":"base-reference","identity":who,"level":lv,"flow_pool":pool(who,lv)}).encode())
                added.append((who,lv))
    return added
