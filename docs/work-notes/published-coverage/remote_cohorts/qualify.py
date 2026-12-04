"""Enable deterministic routine audits only after two formally accepted, independently reconstructed heavy lanes."""
import argparse
import json
from pathlib import Path

from broker import readonly
from commit import validated_controls
from official_damage_barbs_inputs import SCRATCH
from production import dump,stamp


def qualify(work,release):
    accepted=[]
    for path in sorted((work/"cards").glob("*/receipt.json")):
        row=json.loads(path.read_bytes())
        key=row["key"]
        if (row["release"]!=release or row.get("absolute_equal") is not True
                or row["remote"].get("queried",0)<10000 or row["remote"]["answer"]!=row["reference"].get("sha256")
                or not (path.parent/"commit.json").is_file()):
            continue
        dbpath=SCRATCH/("full-"+key["rules"][:16])/f"{key['cls']}-{key['lv']}.sqlite3"
        with readonly(dbpath) as db:
            if db.execute("SELECT 1 FROM measured WHERE k=?",(key["hash"],)).fetchone() is None:
                raise ValueError("missing published control lane")
        accepted.append(row)
    if len({r["key"]["lv"] for r in accepted})<2:
        raise ValueError("heavy controls from two levels are not yet complete")
    chosen=[accepted[0],next(r for r in accepted[1:] if r["key"]["lv"]!=accepted[0]["key"]["lv"])]
    key=chosen[0]["key"]
    if any((r["key"]["rules"],r["key"]["dice"],r["key"]["policy"])!=(key["rules"],key["dice"],key["policy"])
           for r in chosen):raise ValueError("mixed numerical versions")
    doc={"created":stamp(),"release":release,"dice":key["dice"],"rules":key["rules"],"policy":key["policy"],
         "cards":[r["key"]["hash"] for r in chosen]}
    dump(work/"qualifications.json",doc)
    if doc["cards"]!=validated_controls(work,release,key["dice"],key["rules"],key["policy"]):
        raise ValueError("qualifying markers could not be read back")
    return doc


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("work",type=Path)
    p.add_argument("release")
    args=p.parse_args()
    print(json.dumps(qualify(args.work,args.release),ensure_ascii=False))
