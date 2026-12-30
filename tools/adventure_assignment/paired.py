"""Count once per original opening. Turning a role into a second sample would understate dependence."""

import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.grid_policy import MODES
from strength.adventure.live_pilot import sha
from strength.adventure.validation import digest, encode

from compare_paths import observe
from decisions import proof
from witness import read, rows, verify


def pairs(a, b):
    return "11" if a and b else "10" if a else "01" if b else "00"


def build(base, out, early, late):
    reference = read(base / "evidence.json")
    require(
        reference["protocol"] == proof()
        and not reference["eligible"]
        and all(
            sha((base / f).read_bytes()) == h for f, h in reference["hashes"].items()
        ),
        "unaudited",
    )
    docs = rows("current")
    counts = defaultdict(Counter)
    views = []
    grouping = defaultdict(Counter)
    peaks = {}
    watch = defaultdict(Counter)
    for w, folder in enumerate((early, late)):
        meta = read(folder / "done.json")
        require(
            meta["kind"] == "current"
            and meta["wave"] == w
            and len(meta["receipts"]) == 286
            and any(
                s == "current" and i == w and h == digest(meta["receipts"])
                for s, i, h, *_ in reference["runs"]
            ),
            "mismatch",
        )
        for j, stamp in meta["receipts"]:
            k, case, raw = next(docs)
            entry = json.loads(gzip.decompress((folder / f"{j}.gz").read_bytes()))
            require(
                k == j and entry[:2] == [j, case] and digest(entry) == stamp, "case"
            )
            trials = {}
            for row in entry[2]:
                role, grid = row[:2]
                prior = raw.pop((role, grid))
                witness = row[-2]
                info, checks = verify(case, row, prior)
                reason, evals, n = observe(witness, info)
                trials[role, grid] = (n, evals)
                if (
                    j == 307
                    and role == 1
                    and grid == "square"
                    or j == 380
                    and role == 25
                    and grid == "square"
                ):
                    peaks[str(j)] = dict(roster=case, sample=row)
                if n["eligible"]:
                    other = "same" if reason == "switch" else "fast"
                    for wave in ("all", str(w + 1)):
                        q = counts[grid, wave, other]
                        q["changedPlan"] += 1
                        q["fieldOpen"] += evals["field"]["noDecision"]
                        q["otherOpen"] += evals[other]["noDecision"]
                        q["fieldDead"] += evals["field"]["endedDead"]
                        q["otherDead"] += evals[other]["endedDead"]
                if n["eligible"]:
                    theKey = (grid, reason)

                    def confirmed(evals=evals):
                        return "".join(
                            str(evals[t]["delivered"])
                            for t in ("same", "touch", "key", "fast")
                        )

                    grouping[theKey][confirmed()] += 1
                    a, b = evals["same"], evals["fast"]
                    for wave in ("all", str(w + 1)):
                        q = counts[grid, wave, "eligibility"]
                        q["transferChanged"] += int(
                            row[-1]["same"][2][3] != row[-1]["fast"][2][3]
                        )
                        q["thirdSame"] += int(a["takenBy"] == b["takenBy"] != 0)
                        q["transportReady"] += int(bool(witness["teleport"]))
                        if reason == "transport":
                            q["sameAttempt"] += int(bool(a["paid"]))
                            q["sameTransport"] += int(bool(a["arrived"]))
                            q["fastAttempt"] += int(bool(b["paid"]))
                            q["fastTransport"] += int(bool(b["arrived"]))
                            if a["arrived"] and b["arrived"]:
                                q["transportBoth"] += 1
                            if b["delivered"] and not a["delivered"]:
                                q["lossBothTried"] += int(a["paid"] and b["paid"] > 0)
                                q["lossBothMissed"] += int(
                                    bool(
                                        a["paid"]
                                        and b["paid"]
                                        and not a["arrived"]
                                        and not b["arrived"]
                                    )
                                )
                                q["lossNotTried"] += int(not a["paid"])
            require(not raw and len(trials) == 82, "missing member")
            for g in MODES:
                for guest in ("same", "fast"):
                    delta = []
                    for i in range(41):
                        _, v = trials[i, g]
                        delta.append(v["field"]["delivered"] - v[guest]["delivered"])
                    views.append(
                        [j, g, guest, sum(delta), delta[0], delta[14], delta[25]]
                    )
                    for wave in ("all", str(w + 1)):
                        q = counts[g, wave, guest]
                        net = sum(delta)
                        q[
                            "positive" if net > 0 else "negative" if net < 0 else "flat"
                        ] += 1
                        q["bothWays"] += int(min(delta) < 0 < max(delta))
                        q["positiveRoles"] += delta.count(1)
                        q["negativeRoles"] += delta.count(-1)
                        q["total"] += net
                        q["min"] = min(q["min"], net)
                        q["max"] = max(q["max"], net)
                        q["any"] = q["positive"] + q["negative"] + q["flat"]
                # Post-hoc diagnostic only. These three hands improved in
                # each split. Count their shared starts before interpreting it.
                a = tuple(
                    trials[i, g][1]["field"]["delivered"]
                    - trials[i, g][1]["fast"]["delivered"]
                    for i in (9, 28, 29)
                )
                watch[g][",".join(map(str, a))] += 1
                if "Bard" not in case[2]:
                    a, b = [trials[i, g][1] for i in (25, 14)]
                    src = pairs(a["same"]["delivered"], b["same"]["delivered"])
                    for strategy in ("same", "field", "fast"):
                        dest = pairs(a[strategy]["delivered"], b[strategy]["delivered"])
                        counts[g, "noBard", strategy][src + "/" + dest] += 1
    require(len(views) == 2288 and next(docs, None) is None, "wrong group")
    doc = dict(
        eligible=False,
        reference=digest(reference),
        roles=["same", "touch", "key", "fast"],
        observations=[[*k, v] for k, v in sorted(counts.items())],
        joints=[[*k, v] for k, v in sorted(grouping.items())],
        unit=[
            "position",
            "grid",
            "comparedTo",
            "allPositions",
            "Ref",
            "Berserker",
            "Devotion",
        ],
        cases=peaks,
        rangerPositions=[9, 28, 29],
        rangerOverlap=watch,
        rows=views,
    )
    with out.open("xb") as f:
        f.write(encode(doc))
    print(len(views), digest(doc))


if __name__ == "__main__":
    build(*(Path(k) for k in sys.argv[1:]))
