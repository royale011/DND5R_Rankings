"""One independent Perception check on the published six/four L28 panels."""

import csv
import gzip
import json
import sys
from collections import Counter
from pathlib import Path

from ..storage import ROOT
from .chain_catalog import require
from .rally_trials import Rescue, basecases, checked, inspect, people, replay
from .station_trials import dispatch


def check(game):
    active = [p for p in game.party if p.awake]
    best = max(
        active,
        key=lambda p: (
            p.h.entry.seat.actor["Perception"].modifier,
            p.h.entry.seat.actor["Perception"].floor,
            -p.i,
        ),
    )
    skill = best.h.entry.seat.actor["Perception"]
    helped = any(p is not best and p.h.entry.seat.actor["Perception"].trained for p in active)
    faces = [game.rng.number(f"wall/{best.i}/{j}", 20) for j in (0, 1)]
    first, second = (max(skill.floor, x) + skill.modifier >= 17 for x in faces)
    actual = inspect(game, active)
    require(actual == (first or (skill.advantage or helped) and second), "changed outcome")
    return [
        int(x)
        for x in (
            helped,
            first or skill.advantage and second,
            actual,
            skill.modifier >= 10,
            skill.floor + skill.modifier >= 17,
        )
    ]


def work(args):
    *folders, health, books, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    jobs, opts, _, price = people.load(folders, health, books)
    maps, _ = checked()
    require("square" in maps, "recheck this ruler")
    rows = []
    for group in ("six", "four"):
        for case in sorted(basecases(group))[i::n]:
            seed = case[0]
            team, hero = people.crew(case, opts)
            for k, body in jobs.items():
                team[hero] = body
                g = Rescue(tuple(team), price, "square", seed, maps["square"], hero, "ordinary")
                g.cautious = True
                g.enter()
                g.again = []
                g.waiting = False
                replay(g, "restDivine")
                if g.waiting:
                    rows.append((group, seed, k, check(g)))
    (out / f"{i}.json").write_text(json.dumps(rows, separators=(",", ":")))


def compare(folder):
    rows = json.loads((folder / "sums.json").read_bytes())
    require(len({(g, s, k) for g, s, k, v in rows}) == len(rows), "duplicate wall")
    expected = {}
    with gzip.open(ROOT / "docs/work-notes/rally-20261219/paths.csv.gz", "rt", encoding="utf-8-sig") as f:
        for v in csv.DictReader(f):
            if (v["mode"], v["plan"], v["policy"]) == ("square", "restDivine", "coord_inspect"):
                expected[v["sample"], v["path"]] = (int(v["inspect"]), int(v["hollow"]))
    actual = Counter()
    counts = Counter()
    for group, seed, k, values in rows:
        counts[group, k] += 1
        actual[group, k] += values[2]
    require({p: (n, actual[p]) for p, n in counts.items()} == expected, "unmatched cases")
    for group in ("six", "four"):
        tests = [v for g, s, k, v in rows if g == group]
        print(group, len(tests), *[sum(col) for col in zip(*tests, strict=True)])


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("landro_walls", sys.argv[1:-1], int(sys.argv[-1]))
        compare(Path(sys.argv[-2]))
