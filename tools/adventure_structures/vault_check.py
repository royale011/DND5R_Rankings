"""Compare complete journals, never turn a returned key into a complete campaign."""

import gzip
import json
import sys
from collections import Counter
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode


def read(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def first(a, b):
    for i, (u, v) in enumerate(zip(a, b)):
        if u != v:
            return [i, min(u[0], v[0])]
    if len(a) == len(b):
        return None
    k = min(len(a), len(b))
    return [k, (a if len(a) > len(b) else b)[k][0]]


def compare(root, base, path):
    expected = sorted(p.relative_to(base) for p in base.glob("*/*.gz"))
    require(len(expected) == 104, "incomplete comparison")
    methods = ["none-fast", "old-fast", "new-fast", "new-map", "old-map"]
    stats = [
        json.loads((root / (name + "-52") / "time.json").read_bytes())
        for name in methods
    ]
    results = []
    counts = Counter()
    for f in expected:
        current, old, new, direct, former = [
            read(root / (m + "-52") / f) for m in methods
        ]
        probe = current["record"].pop("probe")
        require(
            current == read(base / f)
            and probe["opening"]["grant"] is None
            and probe["opening"]["seconds"] == 6,
            "original trace not restored",
        )
        require(direct == new and former == old, "unequal independent continuation")
        records = [v["record"] for v in (current, old, new)]
        left, right = [p["probe"]["opening"]["grant"] for p in records[1:]]
        require(
            left["faces"] == right["faces"][:2]
            and left["after"]["hitDice"] == 7
            and right["after"]["hitDice"] == 9
            and right["after"]["uses"] == 3
            and all(
                g["accepted"]
                and not g["after"]["bonus"]
                and g["amount"] == sum(g["faces"]) + 5
                for g in (left, right)
            ),
            "payment",
        )
        require(
            all(
                t["q"] == records[0]["q"] and t["rankEligible"] is False
                for t in records
            ),
            "input drift",
        )
        summary = []
        for p in records:
            final = {a["id"]: a for a in p["final"]}
            require(
                set(final) == {"wizard", "cleric", "warlock", "rogue"},
                "unidentified party",
            )
            w = final["wizard"]
            item = p["proof"]
            summary.append(
                {
                    "dead": w["dead"],
                    "deaths": sum(a["dead"] for a in final.values()),
                    "standing": sum(a["hp"] > 0 for a in final.values()),
                    "hp": w["hp"],
                    "key": (item["custodian"] if item else None),
                    "at": p["at"],
                    "ownDelivery": bool(item and item["custodian"] in final),
                }
            )
        for tag, row in zip(["none", "old", "new"], summary, strict=True):
            for label in ["dead", "deaths", "standing", "ownDelivery"]:
                counts[tag + "_" + label] += row[label]
        changed = {k: summary[1][k] != summary[2][k] for k in summary[0]}
        for k, v in changed.items():
            counts["different_" + k] += v
        results.append(
            {
                "name": f.as_posix(),
                "lane": records[0]["q"]["lane"],
                "faces": right["faces"],
                "total": [left["temp"], right["temp"]],
                "states": summary,
                "endHD": [
                    probe["hd"],
                    records[1]["probe"]["hd"],
                    records[2]["probe"]["hd"],
                ],
                "firstDamageChange": first(records[1]["injury"], records[2]["injury"]),
                "firstActionChange": first(records[1]["turns"], records[2]["turns"]),
                "proofs": [digest(o) for o in (current, old, new)],
            }
        )
    require({v["lane"] for v in results} == {"square", "alternating"}, "missing ruler")
    info = {
        "count": len(results),
        "timing": stats,
        "totals": dict(counts),
        "rows": results,
        "rankEligible": False,
    }
    path.write_bytes(encode(info))
    print(counts, flush=True)


if __name__ == "__main__":
    compare(*map(Path, sys.argv[1:]))
