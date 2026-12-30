"""Check the scout design, then the predeclared controls on two other tasks."""

import csv
import gzip
import json
import lzma
import sys
from collections import Counter
from fractions import Fraction as F
from functools import cache
from itertools import combinations
from pathlib import Path

import checkpoint as cp
from project import csv_bytes

from strength.adventure import scout_groups as sg
from strength.adventure import scout_pruning as sp
from strength.adventure import watch_cycle as wc
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.storage import ROOT

Q = ROOT / "docs/work-notes/panel-20261229"
OLD = ROOT / "docs/work-notes/scout-groups-20261227/roles.csv.gz"


def scouts(source):
    roster, _, _ = sg.project(source)
    first = wc.sequence(wc.BATCHES[0])
    panels = sg.companions(roster)
    scores = {k: sp.table(arms) for k, arms in panels.items()}

    @cache
    def series(form):
        return [sp.score(scores[t], form) for t in first]

    @cache
    def play(dist):
        return tuple(sum(w * series(p)[j] for p, w in dist) for j in range(286))

    control = play(roster["Ref", ""])
    data = {}
    with gzip.open(OLD, "rt", encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream):
            name = row["identity"], row["variant"]
            v = play(roster[name])
            result = tuple(100 * (a - b) for a, b in zip(v, control, strict=True))
            require(
                all(
                    sum(result[:n]) / n == 100 * F(row["net" + str(n)])
                    for n in (26, 52, 143, 286)
                ),
                "coverage mismatch",
            )
            data[name] = result
    require(len(data) == 547, "missing scouting routes")
    return data


def tests():
    entry = json.loads(lzma.decompress((Q / "entry.json.xz").read_bytes()))
    require(
        entry["order"] == [list(q) for q in wc.sequence(wc.BATCHES[0])],
        "different ordering",
    )
    item = {}
    for q in entry["records"]:
        label = "1E" if q["level"] == 3 else "2E+" if q["adv"] else "2E"
        item.setdefault(label, {})[q["key"], ""] = tuple(100 * F(x) for x in q["gaps"])
    require(
        set(item) == {"1E", "2E", "2E+"} and all(len(v) == 16 for v in item.values()),
        "missing challenge",
    )
    return item


def comparison(dataset, method, rows):
    pairs = {}
    records = []
    for (who, variant), full in rows.items():
        n = cp.trial_teams(full) if method == "adaptive" else int(method)
        pilot = sum(full[:n]) / n
        exact = sum(full) / 286
        pairs[who, variant] = pilot, exact
        records.append(
            {
                "scene": dataset,
                "policy": method,
                "identity": who,
                "variant": variant,
                "used": n,
                "estimate": str(pilot),
                "full": str(exact),
                "change": cp.flip(pilot, exact),
                "rankEligible": False,
            }
        )
    changed = Counter(
        cp.gate_pair(a - x, b - y) for (a, b), (x, y) in combinations(pairs.values(), 2)
    )
    mistakes = [abs(x - y) for x, y in pairs.values()]
    opposites = [abs(y) for x, y in pairs.values() if x * y < 0]
    counts = Counter(cp.flip(x, y) for x, y in pairs.values())
    summary = {
        "scene": dataset,
        "policy": method,
        "people": len(rows),
        "used": sum(q["used"] for q in records),
        "complete": sum(q["used"] == 286 for q in records),
        "meanAbsPP": float(sum(mistakes) / len(mistakes)),
        "worstPP": float(max(mistakes)),
        "reverse": len(opposites),
        "maxReversedPP": float(max(opposites, default=0)),
        "missed": counts["missed"],
        "extra": counts["extra"],
        "pairReverse": changed["reverse"],
        "tieChange": changed["tied"],
        "totalPairs": sum(changed.values()),
        "rankEligible": False,
    }
    return records, summary


def run(openings, out):
    groups = {"3A": scouts(openings), **tests()}
    labels = []
    facts = []
    for k, rows in groups.items():
        for mode in ["26", "52", "adaptive", "286"]:
            r, s = comparison(k, mode, rows)
            facts.extend(r)
            labels.append(s)
            print(
                k,
                mode,
                s["reverse"],
                s["maxReversedPP"],
                s["missed"],
                s["worstPP"],
                s["pairReverse"],
                s["used"],
                flush=True,
            )
    (out / "teams.csv").write_bytes(csv_bytes(labels))
    (out / "directions.csv.xz").write_bytes(lzma.compress(csv_bytes(facts)))
    (out / "trios.json.xz").write_bytes(
        lzma.compress(
            encode([[*k, list(map(str, v))] for k, v in groups["3A"].items()])
        )
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
