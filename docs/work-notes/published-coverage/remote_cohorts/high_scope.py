"""Select an independent high-level cohort using the earlier physical lane-cost index."""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
import json
import os
from pathlib import Path
import sqlite3

from broker import readonly
from capsule import pack,prepare,sheet_parts
from dpr.resource_matrix.subclasses.adoption import probabilities
from dpr.resource_matrix.subclasses.catalog import catalog
from official_damage import CACHE
from official_damage_barbs_actions import present
from official_damage_barbs_full import revision
from official_damage_barbs_inputs import OLD_DICE,OLD_RULES,SCRATCH,entry,key_digest,original
from official_damage_barbs_kernel import program
from official_damage_barbs_null import observed
from official_damage_barbs_run import archived
from official_dpr_party_policies import policy
from production import prior_donor,stamp


LANES=("close_sustained","ranged_sustained","close_burst","ranged_burst","close_aoe","ranged_aoe")
CLASSES=("Bard","Wizard","Sorcerer","Fighter")
DISCIPLINE="high-caster-martial-index-1"


def admission(cls,lane,native_n,routes,finalists):
    if routes is None:
        return native_n>=800 if not lane.endswith("aoe") else native_n>=2000
    if lane.endswith("aoe"):
        return finalists>=3500
    if cls=="Fighter":
        return routes>=5000 or finalists>=2500
    return routes>=2600 or finalists>=1300


def plan(cls,level,work):
    current=json.loads((CACHE/"active-run.json").read_bytes())
    if (current.get("rules"),current.get("dice"))!=(OLD_RULES,OLD_DICE):
        raise ValueError("scheduling index not from the sealed original edition")
    cost_db=CACHE/current["folders"][cls]/f"{cls}-{level}-lanes.sqlite3"
    if not cost_db.is_file():raise ValueError(("missing signed physical cost index",cls,level))
    folder=SCRATCH/("full-"+revision()[:16])
    state=folder/f"{cls}-{level}.sqlite3"
    local=readonly(state) if state.is_file() else sqlite3.connect(":memory:")
    if not state.is_file():local.execute("CREATE TABLE measured(k TEXT PRIMARY KEY,v BLOB)")
    specs={s.key:s for s in catalog() if s.cls==cls}
    roster=[k for k in archived(cls,level) if (k,level,LANES[0]) in original()
            and not k.startswith("Fighter/Eldritch Knight/")]
    favored=("Valor","Bladesinger","Battle Master","Draconic Sorcery")
    roster.sort(key=lambda k:(k!=cls,getattr(specs.get(k),"short",None) not in favored,k))
    counts=Counter()
    uniq=set()
    out=[]
    with readonly(cost_db) as costs:
        for who in roster:
            if (folder/(key_digest(who)[:18]+f"-{level}.json.gz")).is_file():
                counts["already_complete_identity"]+=1
                continue
            share,payers,_=entry(who,level)
            fee=next(iter(payers),"")
            opts=probabilities(cls,level,specs.get(who))
            for option,weight in opts.items():
                if weight<=0:continue
                _,_,ports,_,keys=sheet_parts(who,level,option)
                for lane in LANES:
                    old=costs.execute("SELECT json_extract(value,'$.routes'),json_extract(value,'$.finalists') "
                                      "FROM result WHERE key=?",(repr(keys[lane]),)).fetchone()
                    routes,finals=old if old else (None,None)
                    if not admission(cls,lane,len(ports[lane]),routes,finals):
                        counts["short"]+=1
                        continue
                    visible=observed(ports[lane]) or lane.startswith("ranged")
                    for paid in ([False,True] if share else [False]):
                        if not visible and not (paid and any(present(r,fee) for r in ports[lane])):
                            counts["null_guard"]+=1
                            continue
                        card=prepare(who,level,option,lane,paid)
                        h=card["hash"]
                        if h in uniq:
                            counts["shared_key"]+=1
                            continue
                        uniq.add(h)
                        if local.execute("SELECT 1 FROM measured WHERE k=?",(h,)).fetchone() or prior_donor(card,keys):
                            counts["already_signed"]+=1
                            continue
                        out.append({"cls":cls,"lv":level,"who":who,"option":option,"lane":lane,"paid":paid,
                                    "paid_share":share,"fee":fee if paid else "","h":h,
                                    "old_routes":routes,"old_finalists":finals,"native":len(ports[lane])})
    local.close()
    info={"tag":DISCIPLINE,"cls":cls,"lv":level,"rules":revision(),"dice":program()[1],"policy":policy(),
          "parent_rules":OLD_RULES,"parent_dice":OLD_DICE,"built":stamp(),"counts":dict(counts),"rows":out}
    dest=work/"plans"/f"{cls}-{level}.json.gz"
    dest.parent.mkdir(parents=True,exist_ok=True)
    temp=dest.with_suffix(f".{os.getpid()}.tmp")
    temp.write_bytes(pack(info))
    os.replace(temp,dest)
    print(stamp(),cls,level,len(out),sum(r["paid"] for r in out),dict(counts),flush=True)
    return info


def load(work,cls,lv):
    path=work/"plans"/f"{cls}-{lv}.json.gz"
    if not path.is_file():return None
    d=json.loads(gzip.decompress(path.read_bytes()))
    if (d["tag"],d["rules"],d["dice"],d["policy"])!=(DISCIPLINE,revision(),program()[1],policy()):
        raise ValueError(("stale work plan",path))
    return d


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("work",type=Path)
    ap.add_argument("units",nargs="+",help="Bookkeeping identities of the form Class-level")
    a=ap.parse_args()
    for item in a.units:
        cls,level=item.rsplit("-",1)
        if cls not in CLASSES:raise ValueError(cls)
        plan(cls,int(level),a.work)
