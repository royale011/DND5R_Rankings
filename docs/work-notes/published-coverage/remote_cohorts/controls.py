"""Exercise idempotency, stale leases, altered packets and multi-store conflicts in private SQLite."""
import argparse
import copy
import gzip
import json
from pathlib import Path
import sqlite3
import time
import zlib

from broker import Staging, canon, digest, readonly
from commit import commit_stage, write_group


def check(folder,out):
    c=json.loads(gzip.decompress((folder/"input.json.gz").read_bytes()))
    h=c["hash"]
    report={}
    with readonly(folder/"staged.sqlite3") as db:
        witness=db.execute("SELECT payload FROM leases WHERE h=?",(h,)).fetchone()
    payload=json.loads(zlib.decompress(witness[0]))
    truth=digest(canon(payload))
    checks=Staging(out/"claims.sqlite3")
    token,req=checks.begin(c,lifetime=100)
    reply={"hash":h,"rules":c["rules"],"dice":c["dice"],"policy":c["policy"],"payload":payload,
           "type":"done","code":"example","lease":token,"input_sha":req,"sha256":truth}
    def rejected(name,fn):
        try:fn()
        except ValueError:
            report[name]=True
        else:raise AssertionError(name+" was accepted")
    rejected("active_duplicate",lambda:checks.begin(c))
    rejected("wrong_lease",lambda:checks.accept(c,{**reply,"lease":"stale"},code="example",oracle=truth))
    rejected("wrong_worker",lambda:checks.accept(c,reply,code="other",oracle=truth))
    changed=copy.deepcopy(reply)
    changed["payload"]["value"]["base"]+=1
    rejected("edited_payload",lambda:checks.accept(c,changed,code="example",oracle=truth))
    with checks.db:
        checks.db.execute("UPDATE leases SET expires=? WHERE h=?",(int(time.time())-1,h))
    rejected("expired",lambda:checks.accept(c,reply,code="example",oracle=truth))
    token,req=checks.begin(c)
    reply.update(lease=token,input_sha=req)
    report["first_received"]=checks.accept(c,reply,code="example",oracle=truth)
    report["identical_retry"]=not checks.accept(c,reply,code="example",oracle=truth)
    checks.db.close()
    dry=out/"merge"
    first=commit_stage(folder,preview=dry)
    second=commit_stage(folder,preview=dry)
    if first["new_measured"]!=1 or second["new_measured"] or second["new_policy"] or second["new_physical"]:
        raise AssertionError("original/new/duplicate append rows")
    report.update(atomic_insert=first,same_receipt=second)
    # An existing physical row disagrees after the hypothetical first INSERT.
    # The new physical row, the new policy and the new measured row must all roll back.
    dbpaths=[dry/n for n in ("measured.sqlite3","policy.sqlite3","dice.sqlite3")]
    wrong=b"-"*16
    with sqlite3.connect(dbpaths[2]) as db:
        db.execute("INSERT INTO dice VALUES (?,?)",(wrong,"[10]"))
    new_h="c"*64
    rejected("conflicting_physical",lambda:write_group(*dbpaths,new_h,payload,[(b"."*16,"[7]"),(wrong,"[11]")]))
    with readonly(dbpaths[0]) as db:
        assert db.execute("SELECT 1 FROM measured WHERE k=?",(new_h,)).fetchone() is None
    with readonly(dbpaths[1]) as db:
        assert db.execute("SELECT 1 FROM decisions WHERE h=?",(new_h,)).fetchone() is None
    with readonly(dbpaths[2]) as db:
        assert db.execute("SELECT 1 FROM dice WHERE h=?",(b"."*16,)).fetchone() is None
        assert db.execute("SELECT v FROM dice WHERE h=?",(wrong,)).fetchone()==("[10]",)
    report["cross_store_rollback"]=True
    (out/"checks.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("stage",type=Path)
    p.add_argument("scratch",type=Path)
    args=p.parse_args()
    args.scratch.mkdir(parents=True,exist_ok=False)
    print(json.dumps(check(args.stage,args.scratch),ensure_ascii=False))
