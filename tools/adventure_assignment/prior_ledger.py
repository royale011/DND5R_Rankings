"""Optional consistency check against the earlier observation which lacked full actor balances."""

import gzip
import json
import sys
from collections import Counter
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode

from witness import read


def get(folder, number, proof):
    record = json.loads(gzip.decompress((folder / f"{number}.gz").read_bytes()))
    require(record[0] == number and digest(record) == proof, "invalid group")
    return record


def check(old, current, target):
    counts = Counter()
    pairs = []
    for tag in ("PriorA", "PriorB", "MainA", "MainB"):
        a = old / ("choose" + tag)
        b = current / ("price" + tag)
        x, y = read(a / "done.json"), read(b / "done.json")
        require(
            x["sources"] == y["sources"]
            and x["kind"] == y["kind"]
            and x["wave"] == y["wave"]
            and len(x["receipts"]) == 286
            and all(
                x["protocol"][k] == y["protocol"][k] for k in ("plan.md", "custody.py")
            ),
            "different design",
        )
        pairs.append([tag, digest(x["receipts"]), digest(y["receipts"])])
        for (j, h), (n, k) in zip(x["receipts"], y["receipts"], strict=True):
            u, v = get(a, j, h), get(b, n, k)
            require(u[:2] == v[:2], "different opening")
            for p, q in zip(u[2], v[2], strict=True):
                counts["paired"] += 1
                require(
                    p[:-1] == q[:-1] and p[-1].keys() == q[-1].keys(),
                    "different choice",
                )
                for arm, reply in p[-1].items():
                    second = q[-1][arm]
                    require(reply == second[:-1], "different movement or cost")
                    counts["responses"] += 1
                    counts["priorLines"] += len(reply[3])
                    for _, who, spell, rank in second[-1][1]:
                        counts["ledgerLines"] += 1
                        counts[spell] += 1
    require(counts["paired"] == 52624, "incomplete")
    with target.open("xb") as f:
        f.write(encode(dict(eligible=False, bindings=pairs, totals=dict(counts))))
    print(counts)


if __name__ == "__main__":
    check(*(Path(z) for z in sys.argv[1:]))
