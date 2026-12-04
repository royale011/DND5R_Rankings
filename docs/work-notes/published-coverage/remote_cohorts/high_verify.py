"""Separate adopted paid/unpaid returns, previously finished work and economically deferred partitions."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path
from functools import lru_cache
from broker import readonly
from official_damage_barbs_inputs import SCRATCH,key_digest
from official_dpr_party_policies import path_for
from production import dump,stamp
from verify import export


@lru_cache(maxsize=2)
def full_receipt(path):
    return json.loads(gzip.decompress(path.read_bytes())) if path.is_file() else None


def finish(work,index,summary):
    plans=[json.loads(gzip.decompress(p.read_bytes())) for p in sorted((work/"plans").glob("*.json.gz"))]
    if len(plans)!=15 or any(not (work/"complete"/f"{k}.json").is_file() for k in ("a","b")):
        raise ValueError("producer/cohort inventory is incomplete")
    scope={}
    states=Counter()
    families=Counter()
    paid=Counter()
    by_class={}
    for plan in plans:
        cls,lv=plan["cls"],plan["lv"]
        parent=SCRATCH/("full-"+plan["rules"][:16])
        db=readonly(parent/f"{cls}-{lv}.sqlite3")
        po=path_for("official",cls,lv)
        proof=readonly(po) if po.is_file() else None
        try:
            for row in plan["rows"]:
                h=row["h"]
                if h in scope:raise ValueError(("duplicate high-resource lease",h))
                scope[h]=row
                if (work/"cards"/h/"commit.json").is_file():
                    state="distributed"
                elif db.execute("SELECT 1 FROM measured WHERE k=?",(h,)).fetchone():
                    has_proof=proof and proof.execute("SELECT 1 FROM decisions WHERE h=?",(h,)).fetchone()
                    state="other_price_and_proof" if has_proof else "other_price"
                else:
                    known=full_receipt(parent/(key_digest(row["who"])[:18]+f"-{lv}.json.gz"))
                    a=work/"controls"/(cls+("-paid" if row["paid"] else "-unpaid")+".json")
                    if known is not None and h in known["values"]:
                        state="other_complete_identity"
                    elif a.is_file() and not json.loads(a.read_bytes())["keep"]:
                        state="ordinary_queue_preferred"
                    else:
                        raise ValueError(("unresolved eligible ticket",cls,lv,row["who"],row["option"],row["paid"],h))
                states[state]+=1
                families[cls]+=1
                by_class.setdefault(cls,Counter())[state]+=1
                if row["paid"]:paid[cls]+=1
        finally:
            db.close()
            if proof:proof.close()
    sealed=export(work,index,funding=True)
    agg=Counter()
    checked=Counter()
    phases=Counter()
    for cf in (work/"cards").glob("*/commit.json"):
        row=json.loads(cf.with_name("receipt.json").read_bytes());r=row["remote"]
        agg["price_requests"]+=r["queried"]
        agg["returned_physical_events"]+=r.get("returned_physical_events",r.get("guarded",0))
        agg["full_local_controls"]+=int(row["absolute_equal"] is True)
        agg["remote_cpu_seconds"]+=r["worker"]["cpu"]
        agg["host_price_cpu_seconds"]+=r["host_cpu"]
        agg["new_canonical_physical_rows"]+=json.loads(cf.read_bytes())["new_physical"]
        phases.update(row["paid"])
        checked.update(row.get("independently_checked_this_attempt",{}))
    first=json.loads((work/"first-control.json").read_bytes())
    # A control that was adopted before its plans were materialized may be
    # absent from the outstanding list while still belonging to this release.
    first_extra=int(first["key"]["hash"] not in scope)
    if sealed["cards"]!=states["distributed"]+first_extra:raise ValueError("cross-batch receipt count")
    anchors={a.stem:json.loads(a.read_bytes()) for a in sorted((work/"controls").glob("*.json"))}
    rec={"finished":stamp(),"plans":len(plans),"initial_unique_keys":len(scope),"payment_keys":dict(paid),
         "scoped_by_class":dict(families),"disposition":dict(states),"disposition_by_class":by_class,
         "control_outside_initial_queue":first_extra,"published":sealed,"checked":dict(agg),
         "paid_by_trials":dict(phases),"independent_dice_by_trials":dict(checked),"local_method_controls":anchors}
    dump(summary,rec)
    return {k:rec[k] for k in ("initial_unique_keys","disposition","published","checked")}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("work",type=Path)
    p.add_argument("index",type=Path)
    p.add_argument("summary",type=Path)
    a=p.parse_args()
    print(json.dumps(finish(a.work,a.index,a.summary),ensure_ascii=False))
