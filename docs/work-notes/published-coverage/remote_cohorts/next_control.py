"""Verify a real paid caster card using the already validated numerical worker and a new batch journal."""
import argparse
import json
from pathlib import Path
import shutil

from broker import readonly
from capsule import prepare
from commit import validated_controls
from lease import idle_official_level
from official_damage_barbs_inputs import SCRATCH
from production import dump,settle,stamp


def prior_controls(prior,work,release):
    doc=json.loads((prior/"qualifications.json").read_bytes())
    if not validated_controls(prior,release.name,doc["dice"],doc["rules"],doc["policy"]):
        raise ValueError("prior numerical worker has not been qualified")
    for h in doc["cards"]:
        dest=work/"qualification-sources"/h
        dest.mkdir(parents=True,exist_ok=True)
        for filename in ("receipt.json","commit.json"):
            shutil.copyfile(prior/"cards"/h/filename,dest/filename)
    # Controls are separate from candidates: the new ledger contains only new original keys.
    doc.update(created=stamp(),prior_control_batch=prior.name)
    dump(work/"qualifications.json",doc)
    return doc


def one(prior,work,release,who,lv,opt,lane,paid):
    work.mkdir(parents=True,exist_ok=True)
    doc=prior_controls(prior,work,release)
    cls=who.split("/")[0]
    with idle_official_level(cls,lv) as owned:
        if not owned:raise BlockingIOError("normal class/level worker has this batch")
        card=prepare(who,lv,opt,lane,paid)
        h=card["hash"]
        cache=SCRATCH/("full-"+card["rules"][:16])/f"{cls}-{lv}.sqlite3"
        with readonly(cache) as db:
            if db.execute("SELECT 1 FROM measured WHERE k=?",(h,)).fetchone() and not (work/"cards"/h/"receipt.json").is_file():
                raise ValueError("candidate is already signed")
        result=settle(card,release,work,2400,100000,True,force_reference=True)
        actual=json.loads((work/"cards"/h/"receipt.json").read_bytes())
        if not actual["absolute_equal"]:raise ValueError("the complete independent result was not checked")
        record={"key":actual["key"],"remote":actual["remote"],"reference":actual["reference"],
                "paid":actual["paid"],"independently_checked":actual["independently_checked_this_attempt"],
                "sampler_wall":actual["sample_wall"],"independent_dice_wall":actual["independent_original_node_control_wall"]}
        dump(work/"first-control.json",record)
        print(json.dumps(record,ensure_ascii=False),flush=True)
        return result


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("prior",type=Path)
    p.add_argument("work",type=Path)
    p.add_argument("release",type=Path)
    p.add_argument("who")
    p.add_argument("level",type=int)
    p.add_argument("option")
    p.add_argument("lane")
    p.add_argument("--paid",action="store_true")
    args=p.parse_args()
    one(args.prior,args.work,args.release,args.who,args.level,args.option,args.lane,args.paid)
