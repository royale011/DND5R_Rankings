"""Independent replay verification from the earlier 572 paired starts."""

import json
import sys
from collections import Counter
from pathlib import Path

import branch
import cases
import ledger
import review

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.storage import ROOT, checksum

PUBLIC = ROOT / "docs/work-notes/dispatch-20261228"
LAB = Path(__file__).resolve().parent
EXPECTED = {"2A": 192, "2E": 52, "doors": 256}
METHODS = {
    "2A": ["original", "fast", "verify", "single", "read", "solo"],
    "2E": ["original", "map", "fast", "verify"],
    "doors": ["original", "fast", "verify"],
}
RECHECK = {"2E": ["fast", "reverse"], "doors": ["fast", "verify"]}


def code():
    rel = [
        "cases.py",
        "tariff.py",
        "terrain.mjs",
        "plan.inc",
        "accelerate.py",
        "history.mjs",
        "validate.py",
    ]
    return {n: checksum(LAB / n) for n in rel}


def proofbook(source):
    rows, by = review.index(review.load(review.DEST))
    results = {}
    for day, n in EXPECTED.items():
        selected = sorted(k for k, r in rows.items() if r["day"] == day)
        require(len(selected) == n, "lost trial")
        modes = {}
        for m in ("parent", "orders", "team"):
            events = []
            for i in selected:
                h, j, _, record = by[i, m, 0]
                require(j["mode"] == m, "moved actor")
                ledger.validate(j)
                events.append([i, m, h, digest(j)])
            modes[m] = events
        joint = [
            line
            for pair in zip(modes["parent"], modes["team"], strict=True)
            for line in pair
        ]
        lanes = Counter()
        for i in selected:
            q = rows[i]["request"]
            lane = q["mode"] if day == "2A" else q["lane"]
            prior = next(
                (
                    a
                    for a in ("parent", "orders")
                    if "team" not in by[i, a, 0][1]["first"]
                ),
                None,
            )
            if prior:
                h, j, _, record = by[i, prior, 0]
                child, c, _, proof = by[i, "team", 0]
                require(
                    h == child and record == proof and j | {"mode": "team"} == c,
                    "incorrect projection",
                )
            lanes[lane, prior or "new"] += 1
        require(
            {a for a, b in lanes} == {"square", "alternating"}
            and sum(lanes.values()) == n,
            "ruler changed",
        )
        source_rows = source[day]
        require(set(source_rows) == set(METHODS[day]), "missing control")
        for m, row in source_rows.items():
            solo = m in ("read", "single", "solo")
            target = modes["team"] if solo else joint
            require(
                row["day"] == day
                and row["method"] == m
                and row["rankEligible"] is False
                and row["count"] == len(target)
                and row["proof"] == digest(target)
                and row["rulers"] == ["alternating", "square"]
                and 0 < row["seconds"] <= row["wall"]
                and row["after"] > 0
                and row["shared"]
                == (
                    n - sum(c for (_, owner), c in lanes.items() if owner == "new")
                    if m == "read"
                    else 0
                ),
                ("different result", day, m),
            )
            control = source_rows["verify"]["queries"]
            if m in ("fast", "verify"):
                stat = row["queries"]
                if day == "2A":
                    require(
                        stat["sightReuse"] > 0 and stat["planReuse"] > 0, "unused plans"
                    )
                    for pair in [("sightNew", "sightReuse"), ("planNew", "planReuse")]:
                        require(
                            sum(stat[k] for k in pair) == sum(control[k] for k in pair),
                            "dropped queries",
                        )
                else:
                    require(
                        stat["rangeReuse"] > 0
                        and stat["segments"] == n
                        and stat["prefixEvents"] == control["prefixEvents"] > 0,
                        "lost prefix",
                    )
        results[day] = {
            "ordered": digest(joint),
            "lanes": {
                a: {b: lanes[a, b] for b in ("parent", "orders", "new")}
                for a in ("square", "alternating")
            },
        }
    return results


def report(folder):
    cache = json.loads((folder / "times.json").read_bytes())
    require(
        set(cache) == {"raw", "stream"}
        and set(cache["raw"]) == set(METHODS)
        and set(cache["stream"]) == set(RECHECK),
        "wrong scope",
    )
    info = proofbook(cache["raw"])
    for day, methods in RECHECK.items():
        require(set(cache["stream"][day]) == set(methods), "second pass")
        for method in methods:
            r = cache["stream"][day][method]
            require(
                r["day"] == day
                and r["method"] == method
                and 0 < r["seconds"] <= r["wall"]
                and not r["rankEligible"]
                and r["rulers"] == ["alternating", "square"]
                and r["queries"]["reused"] > 0
                and r["proof"] == info[day]["ordered"]
                and r["count"] == 2 * EXPECTED[day]
                and r["queries"]["segments"] == EXPECTED[day],
                "new observer changed the record",
            )
    return {
        "program": code(),
        "index": checksum(folder / "times.json"),
        "reference": branch.CACHE,
        "outcomes": info,
        "rankEligible": False,
    }


def collect(first, second, folder):
    cases.restrict(folder)
    folder.mkdir()
    stats = {}
    for source, group, name in ((first, METHODS, "raw"), (second, RECHECK, "stream")):
        stats[name] = {
            day: {
                m: json.loads((source / (day + "-" + m) / "result.json").read_bytes())
                for m in modes
            }
            for day, modes in group.items()
        }
    (folder / "times.json").write_bytes(encode(stats))
    (folder / "summary.json").write_bytes(encode(report(folder)))


if __name__ == "__main__":
    if len(sys.argv) == 4:
        collect(*map(Path, sys.argv[1:]))
    else:
        folder = Path(sys.argv[1]) if len(sys.argv) > 1 else PUBLIC
        require(
            encode(report(folder)) == (folder / "summary.json").read_bytes(),
            "stale report",
        )
        print("verified", sum(EXPECTED.values()), "starts")
