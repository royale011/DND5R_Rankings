"""Bound which victory claims depend on ending a day, without predicting anyone's decision."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

from strength.adventure import road_safety as gate
from strength.adventure import stages_report as prior
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/unfinished-road-20261225"
PATHS = ("done", "field", "fortLoss", "halted", "down", "gone", "abandoned", "withdraw")
COPY = (
    "n",
    "first",
    "dead",
    "unknown",
    "lost",
    "pending",
    "safe",
    "delivered",
    "ready",
)
PANELS = ("stand", "respond")


def location(people, trip, end, witness):
    require(
        people["dead"] + people["open"] + people["saved"] == 4
        and not (trip and people["arrived"])
        and people["finish"] <= people["arrived"],
        "impossible endpoint",
    )
    if people["finish"]:
        return "done"
    if people["arrived"]:
        return "fortLoss" if people["dead"] == 4 else "field"
    if trip:
        return "withdraw"
    if end == "cleared":
        return "halted"
    if people["dead"] == 4:
        return "gone"
    if end == "incapacitated":
        require(
            not people["saved"]
            and not witness[1]
            and not witness[4]
            and witness[8] > 0,
            "early exit",
        )
        return "down"
    require(end == "window", "unexplained omission")
    return "abandoned"


def study():
    count = defaultdict(Counter)
    totals = defaultdict(Counter)
    with (
        lzma.open(prior.SOURCE / prior.play.archived.TAPE) as archive,
        lzma.open(gate.PUBLIC / gate.TAPE) as scenes,
    ):
        for j, case in enumerate(gate.engine.replay.model.fresh()):
            seed, withdraw, stand, edits = json.loads(next(archive))
            current, records = json.loads(next(scenes))
            require(current == case[0] == seed and len(records) == 164, "lost openings")
            slot = case[1].index(0)
            changed = {(a, i, g): v for a, i, g, v in edits}
            for pos, (i, hand, grid, arm, status, *frame) in enumerate(records):
                k = arm, i, grid
                take, unit, raw = (withdraw if arm == "respond" else stand)[pos // 2]
                require(
                    take == hand
                    and unit == grid
                    and raw[0] == status
                    and i == pos // 4,
                    "wrong subject",
                )
                s, answer = prior.play.archived.apply_guard(Counter(), raw, changed, k)
                result = prior.assess(s[:11], answer, slot)
                end, after = frame[1]
                obs = gate.admit("same-session", s, frame, bool(result["finish"]))
                require(
                    obs["first"] == result["first"]
                    and obs["unknown"] == result["unresolved"],
                    "lost rescue",
                )
                path = location(result, answer is None, end, after)
                for batch in ("all", "ab"[j // 286]):
                    z = grid, batch, arm, i
                    count[z, path].update(
                        n=1,
                        first=result["first"],
                        dead=result["losses"],
                        unknown=result["unresolved"],
                        lost=result["dead"],
                        pending=result["open"],
                        safe=result["saved"],
                        delivered=result["finish"],
                        ready=int(result["saved"] > 0),
                    )
                    totals[z].update(result)
            require(not changed, "missed arrivals")
        require(not archive.read(1) and not scenes.read(1), "extra events")
    census = []
    summaries = []
    for v in data(prior.OUTPUT / "groups.csv"):
        if v["arm"] not in PANELS:
            continue
        grid, batch, arm, i = v["grid"], v["batch"], v["arm"], int(v["index"])
        k = grid, batch, arm, i
        row = totals[k]
        require(
            all(
                int(v[q]) == row[q]
                for q in (
                    "first",
                    "finish",
                    "saved",
                    "dead",
                    "open",
                    "lower",
                    "upper",
                    "n",
                )
            ),
            "changed outcomes",
        )
        bucket = {p: count[k, p]["n"] for p in PATHS}
        require(
            sum(bucket.values()) == row["n"]
            and bucket["done"] == row["finish"]
            and bucket["done"] + bucket["fortLoss"] + bucket["field"] == row["arrived"],
            "missing contact",
        )
        for name in PATHS:
            item = count[k, name]
            if item["n"]:
                census.append(
                    dict(
                        grid=grid,
                        batch=batch,
                        arm=arm,
                        index=i,
                        path=name,
                        **{x: item[x] for x in COPY},
                    )
                )
        closed = bucket["gone"] + bucket["fortLoss"]
        post = closed + bucket["down"]
        halt = post + bucket["withdraw"]
        levels = [row["upper"] - 9 * m for m in (0, closed, post, halt)]
        require(all(x >= row["lower"] for x in levels), "removed prior credit")
        summaries.append(
            dict(
                grid=grid,
                batch=batch,
                arm=arm,
                index=i,
                **bucket,
                earned=row["lower"],
                original=levels[0],
                deadEnd=levels[1],
                noRecovery=levels[2],
                noReturn=levels[3],
                noLateDelivery=row["lower"] + row["unresolved"],
                rankEligible=False,
            )
        )
    paired = []
    for (grid, batch, arm, i), a in sorted(totals.items()):
        if not i:
            continue
        b = totals[grid, batch, arm, 0]
        diff = a["lower"] - b["lower"]
        weak = a if diff < 0 else b
        # Each further handoff contributes nine twelfths. Ties and strict
        # reversals are separate. Do not assume any handoff is achievable.
        required = abs(diff) // 9 + 1
        available = weak["n"] - weak["finish"]
        paired.append(
            {
                "grid": grid,
                "batch": batch,
                "arm": arm,
                "index": i,
                "rescue": a["first"] - b["first"],
                "delivery": a["finish"] - b["finish"],
                "earned12": diff,
                "otherDeliveriesToPass": required,
                "withinUnknown": int(required <= available),
                "rankEligible": False,
            }
        )
    bounds = []
    for grid in prior.play.MODES:
        for batch in ("all", "a", "b"):
            for a in PANELS:
                seats = {
                    v["index"]: v
                    for v in summaries
                    if (v["grid"], v["batch"], v["arm"]) == (grid, batch, a)
                }
                require(len(seats) == 41, "not all subjects")
                for upper in (
                    "original",
                    "deadEnd",
                    "noRecovery",
                    "noReturn",
                    "noLateDelivery",
                ):
                    wins = [
                        v["earned"] > seats[0][upper] for k, v in seats.items() if k
                    ]
                    losses = [
                        v[upper] < seats[0]["earned"] for k, v in seats.items() if k
                    ]
                    ordered = sum(
                        v["earned"] > u[upper] or u["earned"] > v[upper]
                        for u, v in combinations([x for k, x in seats.items() if k], 2)
                    )
                    bounds.append(
                        {
                            "grid": grid,
                            "batch": batch,
                            "arm": a,
                            "bound": upper,
                            "above": sum(wins),
                            "below": sum(losses),
                            "pairsOrdered": ordered,
                            "pairs": 780,
                            "rankEligible": False,
                        }
                    )
    return {
        "status": summaries,
        "stops": census,
        "sensitivity": paired,
        "bounds": bounds,
    }


def metadata():
    pages = read("adventure/adventure-aud.json", "/adventureData/0/data/4")
    require(
        "in 10 minutes" in str(pages)
        and "If no other militia members survive" in str(pages),
        "scenario changed",
    )
    return {
        "schema": "fort-boundary-v1",
        "rankEligible": False,
        "chapter": digest(pages),
        "programs": {
            p.name: sha(p.read_bytes())
            for p in map(Path, (__file__, prior.__file__, gate.__file__))
        },
        "files": [
            sha((m / "evidence.json").read_bytes())
            for m in (gate.PUBLIC, prior.OUTPUT, prior.SOURCE)
        ],
    }


def run(folder=PUBLIC, write=False):
    meta = metadata()
    work = study()
    if write:
        require(
            not folder.exists() and not folder.resolve().is_relative_to(ROOT.resolve()),
            "external outputs",
        )
        folder.mkdir()
        meta["inventory"] = [save(folder, k, t) for k, t in work.items()]
        (folder / "evidence.json").write_bytes(encode(meta) + b"\n")
        return
    report = json.loads((folder / "evidence.json").read_bytes())
    labels = report.pop("inventory")
    require(report == meta, "changed scores")
    for (k, v), (f, n, s) in zip(work.items(), labels, strict=True):
        require(
            f.split(".")[0] == k
            and n == len(v)
            and sha((folder / f).read_bytes()) == s
            and [{q: str(w) for q, w in x.items()} for x in v] == data(folder / f),
            "wrong " + k,
        )
    return sum(x["n"] for x in work["stops"] if x["batch"] == "all")


if __name__ == "__main__":
    print(run(Path(sys.argv[1]), len(sys.argv) > 2) if len(sys.argv) > 1 else run())
