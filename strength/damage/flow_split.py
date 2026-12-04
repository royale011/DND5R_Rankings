"""Two disjoint FLOW leases under the same cross-host allocation."""
from pathlib import Path
import json
import os
from .store import digest

def contract(primary_exceptions=()):
    from .assignment import policy
    data={"schema":1,"cross_host":policy()["sha256"],"primary_levels":[1,3,5,7,9,11,13,15,17,19],
          "secondary_levels":[2,4,6,8,10,12,14,16,18,20],"elastic":"even class-level index sha256 modulo 8 == 0","primary_inflight":sorted([list(x) for x in primary_exceptions])}
    return {**data,"sha256":digest(data)}

def install(output):
    folder=Path(output);f=folder/"damage-flow-dispatch.json"
    if f.is_file():return json.loads(f.read_text("utf8"))
    active=[]
    from .store import connection
    from contextlib import closing
    with closing(connection(folder/"damage.sqlite3")) as db:
        classes={r["calculation_key"]:r["base"] for r in db.execute("SELECT * FROM identity")}
    for file in (folder/"damage-work").glob("queue-*/dispatch-*.json"):
        data=json.loads(file.read_text("utf8"))
        for who,level,*_ in data.get("active",()):
            if level%2==0:active.append((classes.get(who,who.split("/")[0]),level))
    doc=contract(set(active));part=f.with_suffix(".draft");part.write_text(json.dumps(doc,ensure_ascii=False,indent=2)+"\n","utf8");os.replace(part,f)
    return doc

def allowed(output,cls,level):
    if os.name!="posix":return True
    p=Path(output)/"damage-flow-dispatch.json"
    if not p.is_file():return True
    doc=json.loads(p.read_text("utf8"))
    if contract(doc["primary_inflight"])!=doc:raise ValueError("unverified split between the FLOW workers")
    extra=level in doc["secondary_levels"] and [cls,level] not in doc["primary_inflight"]
    pool="primary"
    if extra:pool="elastic" if int(digest((cls,level))[:16],16)%8==0 else "secondary"
    return pool==os.environ.get("DND5R_VECTOR_FLOW_LANE","primary")
