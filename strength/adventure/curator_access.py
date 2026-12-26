"""1C. A usable key, a ward pass, a studied roster and a free passage are different facts.

The comparison starts with a specified inventory in V15. It never grants the
items, applies a chance of holding them, or imports a delivery from the vent.
"""

import json
import sys
from collections import Counter
from dataclasses import dataclass
from itertools import product
from pathlib import Path

from strength.adventure import gala_aisle as tour
from strength.adventure import gala_aisle_report as earlier
from strength.adventure import night_watch
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/curator-20261226"
TURN = (-1, -1, 0)
FROM = (-1, 4, 0)
GRID = tour.grid
FLOOR = tour.floor
ENTRY = tour.fork
WALK = FLOOR.steps(tour.STAGE, TURN, FROM, ENTRY.DOOR, FLOOR.STAND)
SETTLED = 7470
WATCH = 7488
SOURCE = (
    "6/entries/4/entries/5/entries/1",
    "6/entries/4/entries/7/entries/1/items/1",
    "6/entries/4/entries/7/entries/1/items/2",
    "6/entries/5/entries/7/entries/2",
    "7/entries/1/entries/1/items/1",
    "7/entries/2/entries/6/entries/3",
    "7/entries/2/entries/8/entries/2",
    "7/entries/2/entries/13/entries/3",
    "7/entries/2/entries/13/entries/5",
    "7/entries/2/entries/14/entries/4",
)


@dataclass(frozen=True)
class State:
    card: bool = False
    key: bool = False
    study: int | None = None
    kit: str = ""

    def __post_init__(self):
        require(
            type(self.card) is bool
            and type(self.key) is bool
            and self.kit in ("", "guide", "extra")
            and (
                self.study is None or type(self.study) is int and 0 <= self.study <= 60
            ),
            "unknown inventory",
        )


CASES = {
    "none": State(),
    "map": State(study=60),
    "key": State(key=True),
    "card": State(card=True),
    "kit": State(kit="extra"),
    "guide": State(card=True, kit="guide"),
    "extra": State(card=True, kit="extra"),
    "both": State(True, True),
    "brief": State(True, True, 59),
    "studied": State(True, True, 60),
}


def authority():
    b = ENTRY.book
    x = [read(b.CH, b.ENTRY + k) for k in SOURCE]
    require(
        x[0]["id"] == "024"
        and "touching the door" in str(x[0])
        and "{@dc 14}" in str(x[1])
        and "at least 1 minute" in str(x[2])
        and x[3]["id"] == "02f"
        and all(t in str(x[3]) for t in ("map", "master key", "pass card"))
        and "{@dc 12}" in str(x[4])
        and "thieves' tools" in str(x[4])
        and "patrol routes" in str(x[5])
        and "three palm-sized" in str(x[6])
        and x[7]["id"] == "061"
        and x[8]["id"] == "063"
        and "{@dc 10}" in str(x[8])
        and x[9]["id"] == "067"
        and "{@dc 20}" in str(x[9]),
        "reread museum chapter",
    )
    return {b.ENTRY + k: digest(t) for k, t in zip(SOURCE, x, strict=True)}


def audit(grid, _, steps):
    middle = steps.index(FROM)
    alt = grid == "alternating"
    traced = tour.legs(grid)[0]
    GRID.consistent(
        steps[: middle + 1] == traced[: middle + 1]
        and steps[middle : middle + 3] == tuple(reversed(ENTRY.PUBLIC[-3:]))
        and steps[middle + 1] == ENTRY.DOOR
        and steps[-1] == FLOOR.STAND
        and steps.count(ENTRY.DOOR) == 1
        and len(set(steps)) == len(steps)
        and all(
            t[:2] not in ENTRY.museum_path.TABLES
            and FLOOR.lane.span(t, FLOOR.lane.GRAND, alt) > 5
            for t in steps
        )
        and FLOOR.cost(steps[: middle + 1], alt)
        == FLOOR.cost(steps[middle:], alt)
        == 30
        and FLOOR.cost(steps, alt) == 60,
        "illegal door line",
    )
    # The prior sentry placement and the paired pedestal posts are alternatives.
    fixed = {night_watch.START[k] for k in ("V12-1", "V12-2")} | set(
        tour.day.room.POSTS.values()
    )
    patrol = {night_watch.START[k] for k in night_watch.ACTIVE}
    GRID.consistent(
        fixed.isdisjoint(steps) and patrol.intersection(steps) == {(1, 4, 0)},
        "blocked route",
    )


def corners(seed, n, advantage):
    keep = []
    for j in range(2):
        die = tour.museum_floor.die
        first = die(seed, n, "privies/hide/" + str(j))
        second = die(seed, n, "privies/hide/" + str(j) + "/other") if advantage else 0
        keep.append((first, second))
        if max(first, second) + 5 >= 15:
            return keep, True
    return keep, False


def gate(seed, n, items, *, rounds, post, space=60):
    """Door only. Stop at detection, lock, first occupied square or available pickup action."""
    require(
        rounds in (1, 2, 3)
        and post in ("entrance", "pedestal")
        and type(space) is int
        and space >= 0
        and 0 <= n < tour.REPS,
        "unknown opportunity",
    )
    study = min(space, items.study or 0)
    hiding, ok = corners(seed, n, study >= 60)
    record = {
        "study": study,
        "hide": hiding,
        "tools": [],
        "ring": False,
        "opened": False,
        "paid": 0,
        "stand": False,
        "action": False,
        "at": WATCH,
        "post": post,
    }

    def end(stop):
        return {**record, "stop": stop}

    if not ok:
        return end("hide")
    record.update(paid=30, at=WATCH + 6)
    if not items.key and items.kit != "extra":
        return end("no-key-or-kit")
    # This is the deliberate touch control. With warning, an alternative is to avoid this door.
    if not items.card:
        record["ring"] = True
        return end("ward")
    if items.key:
        # One action using the key. Open as the next turn's object interaction.
        attempts = 1
    else:
        for i in range(min(rounds, 2)):
            roll = tour.museum_floor.die(seed, n, "privies/pick/" + str(i))
            record["tools"].append(roll)
            record["at"] = WATCH + 6 * (i + 1)
            if roll + 3 >= 12:
                break
        if record["tools"][-1] + 3 < 12:
            return end("lock")
        attempts = len(record["tools"])
    if rounds == 1:
        return end("threshold")
    record.update(opened=True, at=WATCH + 12)
    if post == "entrance":
        return end("guard")
    record.update(stand=True, paid=60)
    if attempts == 2:
        if rounds < 3:
            return end("action-used")
        record["at"] += 6
    record["action"] = True
    return end("action-available")


def stock():
    cards = tour.day.gem.earlier.party()
    p = cards["Ranger"]
    require(
        (p["speed"], p["stealth"], p["dex"], p["athletics"], p["tools"])
        == (30, 5, 3, 0, False),
        "different ranger",
    )
    starts = Counter()
    for row, _, _, resolved in tour.active():
        free = SETTLED - max(
            ENTRY.end, resolved["worn"] or 0, resolved["handover"] or 0
        )
        require(
            free >= 60 and resolved["ground"] <= SETTLED and resolved["stall"],
            "cannot study safely",
        )
        starts[row["grid"], int(row["seed"])] += 1
    require(
        sum(starts.values()) == 896
        and all(starts[g, k] == v for (m, k), v in starts.items() for g in GRID.MODES),
        "unpaired opening",
    )
    return starts, digest(p)


def compute():
    starts, card = stock()
    measurements = GRID.choose({g: {"cross": WALK} for g in GRID.MODES}, audit)
    records = []
    counters = []
    for name, state in CASES.items():
        for post, rounds in product(("pedestal", "entrance"), (1, 2, 3)):
            claims = Counter()
            for seed, n in product(sorted({k[1] for k in starts}), range(tour.REPS)):
                facts = gate(seed, n, state, rounds=rounds, post=post)
                claims.update(
                    draws=1,
                    passed=int(bool(facts["action"])),
                    reached=int(facts["stand"]),
                    guard=int(facts["stop"] == "guard"),
                    ward=int(facts["ring"]),
                    hidden=int(facts["stop"] != "hide"),
                    picks=len(facts["tools"]),
                    missing=int(facts["stop"] == "no-key-or-kit"),
                )
                require(
                    not facts["action"]
                    or facts["opened"]
                    and not facts["ring"]
                    and facts["at"] <= WATCH + 6 * rounds,
                    "out of time",
                )
                if name == "none":
                    old = tour.attempt(seed, n, 3)
                    require(
                        [t[0] for t in facts["hide"]] == old[0], "changed common dice"
                    )
                if post == "pedestal" and rounds == 3:
                    records.append(
                        {
                            "case": name,
                            "seed": seed,
                            "roll": n,
                            "study": facts["study"],
                            "hide": str(facts["hide"]),
                            "picks": str(facts["tools"]),
                            "at": facts["at"],
                            "feet": facts["paid"],
                            "end": facts["stop"],
                            "related": starts["square", seed],
                            "rankEligible": False,
                        }
                    )
            counters.append(
                {
                    "case": name,
                    "post": post,
                    "rounds": rounds,
                    **claims,
                    "rankEligible": False,
                }
            )
    meta = {
        "script": sha(Path(__file__).read_bytes()),
        "ranger": card,
        "source": authority(),
        "linked": sha((earlier.PUBLIC / "evidence.json").read_bytes()),
        "measurement": measurements,
        "path": WALK,
        "rankEligible": False,
    }
    return meta, {"results": counters, "doors": records}


def publish(out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external folder",
    )
    meta, rows = compute()
    out.mkdir()
    meta["tables"] = [save(out, k, t) for k, t in rows.items()]
    (out / "evidence.json").write_bytes(encode(meta) + b"\n")


def verify(folder=PUBLIC):
    meta, rows = compute()
    raw = json.loads((folder / "evidence.json").read_bytes())
    tables = raw.pop("tables")
    require(encode(meta) == encode(raw), "changed source")
    for (k, values), (name, n, h) in zip(rows.items(), tables, strict=True):
        require(
            k + ".csv" == name
            and len(values) == n
            and sha((folder / name).read_bytes()) == h
            and data(folder / name)
            == [{k: str(x) for k, x in v.items()} for v in values],
            "changed trace",
        )
    return sum(x[1] for x in tables)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "build":
        publish(Path(sys.argv[2]))
    else:
        print(verify(*map(Path, sys.argv[1:])))
