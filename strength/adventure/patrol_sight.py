"""Audit the S2/S3 interface on actual turns. No invented evacuation or ally agreement."""

import gzip
import json
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path
from unittest.mock import patch

from . import interpret_bank as bank
from . import lifeline_grid as square
from .chain_catalog import read, require
from .fort_aid import Aid
from .fort_map import cells, gap
from .grid_policy import consistent
from .station_lines import COVER, START
from .station_trials import dispatch
from .validation import digest

ORIGIN = (1088, 1902)
OPENINGS = (((1243, 980), (1347, 1162)), ((1326, 966), (1405, 1097)))
SOURCE = ("adventure/adventure-aud.json", "/adventureData/0/data/4/entries/9/entries/4/entries/1/images/0")
PLANS = ("old", "shift", "opening", "south")
SEATS = {
    "old": ((4, 10), (4, 12)),
    "shift": ((4, 10), (5, 13)),
    "opening": ((4, 10), (5, 13)),
    "south": ((4, 9), (4, 12)),
}
BASE = Aid.command_reach


def point(at):
    return ORIGIN[0] + 96 * at[0], ORIGIN[1] - 96 * at[1]


def crosses(a, b, c, d):
    def side(x, y, z):
        return (y[0] - x[0]) * (z[1] - x[1]) - (z[0] - x[0]) * (y[1] - x[1])

    # A ray that only grazes a jamb isn't a clear path.
    return side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0


def registration():
    pic = read(*SOURCE)
    require(
        pic["width"] == 4096
        and pic["height"] == 2650
        and pic["grid"]["size"] == 192
        and pic["grid"]["scale"] == 2,
        "recheck map 4.2",
    )
    poly = next(q["points"] for q in pic["mapRegions"] if q["area"] == "190")
    for x, y in {point(v) for locations in SEATS.values() for v in locations}:
        require(
            sum(
                (d > y) != (b > y) and x < (c - a) * (y - b) / (d - b) + a
                for (a, b), (c, d) in zip(poly, poly[1:] + poly[:1], strict=True)
            )
            % 2,
            "outside S3",
        )
    require((START[0], COVER[0]) == ((30, 0), (30, 15)), "check defender movement")
    values = {}
    for mode in ("square", "alternating"):
        values[mode] = {name: gap(mode, *pair) for name, pair in SEATS.items()}
        require(values[mode] == {"old": 10, "shift": 15, "opening": 15, "south": 15}, "reconcile distance")
    return values


@lru_cache(None)
def link(mode, position, size, moved, feet, plan):
    target = SEATS[plan][moved]
    for tile in cells(position, size):
        length = gap(mode, tile, target)
        consistent(square.feet(mode, tile, target) == length, "inconsistent distance")
        if length > feet:
            continue
        if plan == "shift" or all(crosses(point(tile), point(target), a, b) for a, b in OPENINGS):
            return True
    return False


def replay(args, plan, *, extra=False, battle=bank.Mind):
    numbers = Counter()
    evidence = None

    def observe(g, p, feet):
        nonlocal evidence
        prior = BASE(g, p, feet)
        if g.room.gate.blocked or p.pos[1] <= 0:
            require(not prior, "closed gate")
            return False
        moved = g.room.position & 1
        require(g.command_pos() == SEATS["old"][moved], "legacy changed")
        # Keep old reach for the shift-only control apart from the new seat.
        values = [prior] + [link(g.mode, p.pos, p.size, moved, feet, k) for k in PLANS[1:]]
        numbers["calls"] += 1
        if moved:
            numbers["moved"] += 1
        if len(set(values)) > 1 and not evidence:
            evidence = [g.tick, p.i, p.pos, feet, moved, values]
        for k, v in zip(PLANS, values, strict=True):
            if v != prior:
                numbers[k] = 1
        return values[PLANS.index(plan)]

    with patch.object(Aid, "command_reach", observe):
        result = bank.fight.attempt(*args, bank.ARM, battle=battle, extra=extra)
    return result, numbers, evidence


def part(args):
    whole = args[0] == "whole"
    require(whole or args[0] == "pilot", "unknown set")
    args = args[1:]
    *folders, health, bankdir, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    jobs, options, panels, cost = bank.trial.load(folders, health, "whole")
    book = dict(json.loads((bankdir / "sums.json").read_bytes()))
    subjects = [
        (j, k[0], deck) for j, (k, deck) in enumerate(jobs) if whole or k[0] in bank.trial.study.CANDIDATES
    ]
    result = []
    for s, seats, trio in sorted(bank.trial.cases("whole"))[i::n]:
        archive = json.loads(gzip.decompress((bankdir / f"{s}.json.gz").read_bytes()))
        require(digest(archive) == book[s], "archive changed")
        saved = list(bank.expand(archive[2]))
        hero = seats.index(0)
        rng = bank.trial.base.Stream(s)
        crew = [rng.hand(options[trio[k - 1]], j) if k else None for j, k in enumerate(seats)]
        forms = [""] * 4
        cases = []
        cache = {}
        for j, name, deck in subjects:
            h = crew[hero] = rng.hand(deck, hero)
            extra = name in bank.trial.more.PACKAGES
            forms[hero] = bank.trial.more.prepared(name, h) if extra else bank.trial.choose(name, h)
            for index, (mode, panel) in enumerate(sorted(panels.items())):
                first, updated = saved[2 * j + index]
                before = updated or first
                if not before[0][bank.fight.FIELDS.index("station")]:
                    continue
                marker = bank.trial.base.hand_group(h, cost, forms[hero]), extra, mode
                if whole and marker in cache and s not in bank.trial.base.SAMPLE:
                    refdata = cache[marker]
                    require(before[0] == refdata[-1][0], "different receipt")
                    cases.append((j, mode, *refdata))
                    continue
                context = (crew, forms, hero, s, mode, panel, cost)
                row, seen, log = replay(context, "old", extra=extra)
                require(digest(row) == digest(before), "observer changed outcome")
                outcomes = [row[0]]
                for label in PLANS[1:]:
                    if seen[label] or s in bank.trial.base.SAMPLE:
                        after = replay(context, label, extra=extra)[0]
                        require(
                            after[3] == row[3] and (seen[label] or digest(after) == digest(row)),
                            "changed before access",
                        )
                        outcomes.append(after[0])
                    else:
                        outcomes.append(row[0])
                cache[marker] = (seen, log, outcomes)
                cases.append((j if whole else name, mode, seen, log, outcomes))
        result.append((s, cases))
    (out / f"{i}.json").write_text(json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    registration()
    if sys.argv[1] == "part":
        part(sys.argv[2:])
    else:
        dispatch("patrol_sight", sys.argv[1:-1], int(sys.argv[-1]))
