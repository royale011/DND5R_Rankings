"""Apply verified gains to the declared sortie, never a per-opening choice of the better ending."""

import json
from collections import Counter, defaultdict
from fractions import Fraction as Q
from itertools import combinations
from pathlib import Path

from strength.adventure import second_sortie as study
from strength.adventure import unreached_station as stops
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

PUBLIC = ROOT / "docs/work-notes/rescue-trade-20261225"


def count():
    basis = data(stops.PUBLIC / "status.csv")
    source = data(study.PUBLIC / "returns.csv.gz")
    movements = defaultdict(Counter)
    ids = defaultdict(set)
    for case in source:
        if not int(case["visible"]):
            continue
        grid, rule, i = case["grid"], case["knowledge"], int(case["index"])
        complete = case["disposition"] == "resumed"
        require(
            (case["extra"] != "") == complete == bool(case["dead"]), "pending outcome"
        )
        for batch in ("all", case["batch"]):
            for ix in (-1, i):
                key = grid, rule, batch, ix
                c = movements[key]
                c.update(
                    launch=1,
                    early=int(case["battle"] == "active"),
                    onRoute=int(case["result"] == "on"),
                    completed=int(complete),
                    other=int(not complete),
                    mishap=int(int(case["mishaps"]) > 0),
                )
                if not complete:
                    continue
                extra = int(case["extra"])
                lost = int(case["dead"])
                safe = int(case["safe"])
                pending = int(case["pending"])
                require(safe + lost + pending == 4, "lost party member")
                c.update(
                    add=extra,
                    loss=lost,
                    back=safe,
                    pending=pending,
                    rescue=int(bool(extra)),
                    sameSafety=int(extra > 0 and safe == 4),
                    savedWithoutLoss=extra * int(safe == 4),
                )
                ids[key, "encounter"].add(case["seed"])
                if extra:
                    ids[key, "success"].add(case["seed"])
    cols = sorted(set().union(*(t.keys() for t in movements.values())))
    groups = []
    turns = []
    bycase = {}
    for grid in ("square", "alternating"):
        for label in study.ORDER:
            for b in ("all", "a", "b"):
                receipt = {
                    int(r["index"]): r
                    for r in basis
                    if (r["arm"], r["grid"], r["batch"]) == ("respond", grid, b)
                }
                original = {i: int(x["earned"]) for i, x in receipt.items()}
                n = 286 if b != "all" else 572
                revised = {}
                ref = movements[grid, label, b, 0]["add"]
                for i in range(-1, 41):
                    key = grid, label, b, i
                    c = movements[key]
                    require(
                        c["launch"] == c["completed"] + c["other"]
                        and (i < 0 or c["launch"] <= int(receipt[i]["withdraw"])),
                        "unknown launch",
                    )
                    if i >= 0:
                        revised[i] = original[i] + c["add"]
                    groups.append(
                        dict(
                            grid=grid,
                            rule=label,
                            batch=b,
                            index=i,
                            **{k: c[k] for k in cols},
                            encounters=len(ids[key, "encounter"]),
                            successStarts=len(ids[key, "success"]),
                            extraNet="" if i < 0 else c["add"] - ref,
                            points=""
                            if i < 0
                            else str(Q((c["add"] - ref) * 100, n * 12)),
                            rankEligible=False,
                        )
                    )
                changed = set()
                for i, j in combinations(range(1, 41), 2):
                    old = original[i] - original[j]
                    new = revised[i] - revised[j]
                    if old * new < 0:
                        turns.append(
                            {
                                "grid": grid,
                                "rule": label,
                                "batch": b,
                                "left": i,
                                "right": j,
                                "before": old,
                                "after": new,
                            }
                        )
                        changed.add((i, j, old > 0))
                bycase[grid, label, b] = changed
    sizes = []
    for label in study.ORDER:
        joint = set.intersection(
            *(
                bycase[grid, label, b]
                for grid in ("square", "alternating")
                for b in ("a", "b")
            )
        )
        sizes.append(
            {
                "rule": label,
                "square": len(bycase["square", label, "all"]),
                "alternating": len(bycase["alternating", label, "all"]),
                "consistent": len(joint),
                "rankEligible": False,
            }
        )
    return {"choices": groups, "pairs": turns, "switches": sizes}


def meta():
    return {
        "schema": "second-rescue-1",
        "share": "1/4",
        "rankEligible": False,
        "source": [
            sha((p / "evidence.json").read_bytes())
            for p in (study.PUBLIC, stops.PUBLIC)
        ],
        "program": sha(Path(__file__).read_bytes()),
    }


def generate(target=PUBLIC, write=False):
    results = count()
    doc = meta()
    if write:
        require(
            not target.exists() and not target.resolve().is_relative_to(ROOT.resolve()),
            "external",
        )
        target.mkdir()
        doc["files"] = [save(target, k, t) for k, t in results.items()]
        (target / "evidence.json").write_bytes(encode(doc) + b"\n")
    else:
        got = json.loads((target / "evidence.json").read_bytes())
        labels = got.pop("files")
        require(doc == got, "invalid inputs")
        for (k, v), (f, n, pin) in zip(results.items(), labels, strict=True):
            require(
                f.split(".")[0] == k
                and len(v) == n
                and sha((target / f).read_bytes()) == pin
                and data(target / f)
                == [{p: str(x) for p, x in row.items()} for row in v],
                "wrong amounts " + k,
            )
    return len(results["choices"])


if __name__ == "__main__":
    import sys

    print(
        generate(Path(sys.argv[1]), len(sys.argv) > 2)
        if len(sys.argv) > 1
        else generate()
    )
