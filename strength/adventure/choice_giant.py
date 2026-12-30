"""A scored endpoint is the physical handoff, with observations for every preceding gate."""

import json
import sys
from copy import deepcopy
from pathlib import Path

from . import choice_battle as battle
from . import choice_people as teams
from . import roles_exit
from .chain_catalog import require
from .choice_passage import Journey
from .station_trials import dispatch

EXIT = ("ordinary", "outside", "walk", "tenth", "separate", "costly")
APPROACH = ("ordinary", "hold", "noSnare", "finalOnly", "jetOnly", "worn", "pooled")
ARMS = (*EXIT, *APPROACH[1:])
METRICS = (
    "den",
    "shots",
    "jet",
    "failedJet",
    "feather",
    "line",
    "up",
    "mouth",
    "engine",
    "acquired",
    "pieceOut",
    "allOut",
    "atDoor",
    "delivered",
    "returned",
    "crossed",
    "pending",
    "dead",
    "missingSecond",
    "missingStores",
    "denTurns",
    "mouthTurns",
    "snare",
    "downTrap",
    "repositions",
    "found",
    "removed",
    "barbs",
    "mouthDown",
    "denWindow",
    "mouthWindow",
    "prepaid",
    "entrySlots",
    "totalSlots",
    "otherSlots",
    "hero7",
    "insideCast",
    "paid",
    "source",
    "arrived",
    "fizzled",
    "glide",
    "blast",
    "stillInside",
    "fast",
    "secondDay",
    "hours",
    "food",
    "water",
    "lastExit",
    "aidPending",
    "doorHandoff",
    "ward",
    "attacks",
    "disengaged",
    "retrieved",
    "takenBy",
    "handoff",
    "secondHeld",
    "attemptClimb",
)


def verify_geometry():
    paths, b = roles_exit.maps()
    a = battle.verify_maps()
    bad = {**a["quarantined"], **b["quarantined"]}
    require("alternating" not in bad, "review both methods")
    return {m: p for m, p in paths.items() if m not in bad}, {
        "primary": "alternating" if bad else "square",
        "quarantined": bad,
    }


def finish(g):
    if g.steps["engine"] and g.start_escape():
        g.escape_run()
        g.finish_walk()
    events = g.steps.copy()
    events.update(g.stats)
    for p in g.party:
        p.check()
    events.update(
        totalSlots=sum(len(p.used) for p in g.party),
        otherSlots=sum(len(p.used) for p in g.party if p.i != g.hero),
        hero7=sum(rank == 7 for _, rank in g.party[g.hero].used),
        dead=sum(h.life.dead for h in g.party),
    )
    events["secondHeld"] = 1 + g.second
    events["pending"] = 4 - events["crossed"] - events["dead"]
    check(events)
    return [events[k] for k in METRICS]


def check(v):
    require(
        0
        <= v["returned"]
        <= v["delivered"]
        <= v["atDoor"]
        <= v["pieceOut"]
        <= v["acquired"]
        <= v["engine"]
        <= v["mouth"]
        <= v["up"]
        <= v["den"]
        <= 1,
        "unearned progress",
    )
    require(
        0 <= v["returned"] <= v["allOut"] <= v["pieceOut"]
        and v["returned"] == int(v["crossed"] == 4)
        and v["delivered"] == int(v["crossed"] > 0)
        and v["pending"] >= 0
        and v["dead"] + v["pending"] + v["crossed"] == 4
        and v["paid"] == v["arrived"] + v["fizzled"] <= 2
        and v["source"] <= v["paid"]
        and v["source"] <= v["hero7"] <= 1
        and v["prepaid"] <= v["totalSlots"]
        and v["otherSlots"] <= v["totalSlots"]
        and v["entrySlots"] <= v["totalSlots"]
        and v["arrived"] <= v["fast"] <= v["atDoor"]
        and v["insideCast"] <= v["arrived"]
        and v["water"] == 2 * v["food"]
        and v["hours"] <= 16
        and not (v["missingSecond"] and v["delivered"]),
        "travel or payment conflict",
    )


def replay(case, choices, options, boards, cost, *, verify=False):
    seed = case[0]
    team, hero = teams.crew(case, options)
    out = []
    for key, actor in choices.items():
        team[hero] = actor
        for mode, paths in sorted(boards.items()):
            results = {}
            for condition in ARMS if verify else APPROACH:
                try:
                    g = Journey(tuple(team), cost, mode, seed, paths, hero, condition)
                    reached = g.enter()
                    if not verify and condition == "ordinary":
                        for tag in EXIT[1:]:
                            if reached:
                                alternative = deepcopy(g)
                                alternative.plan_name = tag
                                results[tag] = finish(alternative)
                            else:
                                results[tag] = finish(g)
                    results[condition] = finish(g)
                except Exception as exc:
                    raise ValueError((key, mode, condition, case)) from exc
            out.append([key, mode, [results[k] for k in ARMS]])
    return [seed, out]


def work(args):
    kind = args[0]
    *folders, health, books, out = map(Path, args[1:-2])
    i, n = map(int, args[-2:])
    jobs, options, _, cost = teams.load(folders, health, books)
    panels, _ = verify_geometry()
    rows = []
    for case in teams.cases(kind)[i::n]:
        row = replay(case, jobs, options, panels, cost, verify=kind == "check")
        rows.append(row)
        stamp = out / f"{case[0]}.partial"
        stamp.write_text(json.dumps(row, separators=(",", ":")))
        stamp.rename(stamp.with_suffix(".done"))
    (out / f"{i}.json").write_text(json.dumps(rows, separators=(",", ":")), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("choice_giant", sys.argv[1:-1], int(sys.argv[-1]))
