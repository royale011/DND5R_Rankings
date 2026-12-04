"""Read compact counters from original-key commits without querying either live computer."""
import argparse
from collections import Counter
import json
from pathlib import Path


def status(root):
    rows=[]
    open_cards=[]
    for claim in (root/"cards").glob("*/claim.json"):
        folder=claim.parent
        if not (folder/"commit.json").is_file():
            key=json.loads(claim.read_bytes())["key"]
            open_cards.append([key["who"],key["lv"],key["option"],key["lane"]])
            continue
        obj=json.loads((folder/"receipt.json").read_bytes())
        meta=json.loads((folder/"commit.json").read_bytes())
        if obj["key"]["hash"]!=folder.name or meta["new_measured"] not in (0,1):
            raise ValueError(("receipt/key mismatch",folder.name))
        rows.append((obj,meta))
    levels=Counter(obj["key"]["lv"] for obj,_ in rows)
    paid=Counter()
    for obj,_ in rows:paid.update(obj["paid"])
    return {"complete_cards":len(rows),"levels":dict(sorted(levels.items())),"different_price_requests":sum(
        obj["remote"].get("queried",0) for obj,_ in rows),"paid_by_precision":dict(paid),
        "full_independent_replays":sum(obj["absolute_equal"] is True for obj,_ in rows),
        "new_measured":sum(m["new_measured"] for _,m in rows),"new_policy":sum(m["new_policy"] for _,m in rows),
        "new_canonical_dice":sum(m["new_physical"] for _,m in rows),"pending_after_admission":open_cards}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("work",type=Path)
    a=p.parse_args()
    print(json.dumps(status(a.work),ensure_ascii=False))
