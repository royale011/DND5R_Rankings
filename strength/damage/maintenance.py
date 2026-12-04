"""Queue already-signed predecessors that need a source correction, without retaking active cases."""
from collections import defaultdict
from contextlib import closing
import json
import os
from pathlib import Path
from .assignment import policy,slot_for
from .source_revision import stale,needed
from .store import connection,digest

def submit(root):
    root=Path(root);queue=root/"damage-work/priority";pending=queue/"pending";pending.mkdir(parents=True,exist_ok=True)
    pc=defaultdict(list);flow=defaultdict(list);queued=set()
    for status in ("pending","claimed"):
        for f in (queue/status).glob("source-rule-*.json"):
            try:q=json.loads(f.read_text("utf8"))
            except FileNotFoundError:continue
            queued.update(tuple(v) for v in q["cases"])
    with closing(connection(root/"damage.sqlite3")) as db:
        entries=stale(db,policy()["edition"],root)
        for who,shelf,lv,lane,cls,proof in entries:
            if (who,shelf,lv,lane) in queued:continue
            slot=slot_for(who,cls,lv,shelf)
            if slot is not None:pc[slot].append((who,shelf,lv,lane));continue
            group="primary" if lv%2 else "elastic" if int(digest((cls,lv))[:16],16)%8==0 else "secondary"
            flow[group,who,shelf,lv].append((who,shelf,lv,lane))
    added=0
    for (pool,who,shelf,lv),rows in flow.items():
        ident="source-rule-"+digest((needed(who,lv),sorted(rows)))[:20]+".json"
        if any((queue/status/ident).exists() for status in ("pending","claimed","complete","failed")):continue
        body={"operation":"printed-source-revision","flow_pool":pool,"cases":rows}
        dst=pending/ident;part=dst.with_suffix(".new");part.write_text(json.dumps(body,ensure_ascii=False),"utf8");os.replace(part,dst);added+=1
    from .locked_receipts import enroll
    transient=enroll(root) if os.name=='posix' else {}
    return {"new_flow_subject_levels":added,"source_cells":len(entries),"pc_source_cells":{k:len(v) for k,v in pc.items()},
            "sqlite_recoveries":{k:v for k,v in transient.items() if k!='incomplete'}}
