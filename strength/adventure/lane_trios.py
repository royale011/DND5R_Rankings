"""Re-evaluate T3 with the same 286 trios twice and both rulers, no post hoc role swaps."""

import json
import sys
from collections import Counter
from pathlib import Path

from . import choice_continue as return_trip
from . import choice_people, choice_station, timely_trials
from .chain_catalog import require
from .grid_policy import MODES
from .lane_position import plans, policy
from .secure_people import Status
from .station_trials import dispatch

ROLES = ("Wizard", "Ref")
DAYS = ("station", "colossus")
NAMES = ["hands", "body", "casts", "party", "prices", "stock", "controls", "arms"]
METRICS = (
    "patrol",
    "arrived",
    "clear",
    "home",
    "den",
    "mouth",
    "acquired",
    "task",
    "safe",
    "dead",
    "open",
    "slots",
)
OBSERVED = (
    "trailTies",
    "fortTies",
    "denTies",
    "mouthTies",
    "walks",
    "feet",
    "cutShort",
    "partialFeet",
    "sharedStop",
    "sharedEnd",
    "fallen",
    "stood",
    "reroutes",
    "lessRisk",
    "space",
    "incoming",
    "atMilitia",
    "outgoing",
    "blocked",
    "packFirst",
    "gazeTies",
    "trapTies",
)


def load(root):
    jobs, opt, panels, cost = timely_trials.load([root / n for n in NAMES], root / "health", "new")
    cards = {k[0]: v for k, v in jobs if k[0] in ROLES}
    maps, policy = return_trip.full.verify_geometry()
    require(len(jobs) == len({k[0] for k, v in jobs}) and set(cards) == set(ROLES), "ambiguous role")
    require(set(maps) == set(panels) == set(MODES) and not policy["quarantined"], "inspect prior measurement")
    return cards, opt, panels, cost, maps


def station(team, slot, seed, mode, panel, cost):
    game, route = timely_trials.path(team, [""] * 4, slot, seed, mode, panel, cost, False)
    v = choice_station.finish(game, team, slot, seed, panel, route, "ordinary")
    state = Status.reconcile(15, v["safe"], v["dead"])
    return Counter(
        patrol=v["patrol"],
        arrived=v["arrived"],
        clear=v["clear"],
        task=v["delivery"],
        home=v["home"],
        slots=v["slots"],
        safe=state.safe.bit_count(),
        dead=state.dead.bit_count(),
        open=state.open.bit_count(),
    )


def colossus(team, slot, seed, mode, paths, cost):
    g = return_trip.Remainder(team, cost, mode, seed, paths, slot, "ordinary")
    entered = g.enter()
    if g.steps["mouth"] and not entered:
        g.restart(Counter())
    v = dict(zip(return_trip.full.METRICS, return_trip.full.finish(g), strict=True))
    return Counter(
        den=v["den"],
        mouth=v["mouth"],
        acquired=v["acquired"],
        task=v["delivered"],
        slots=v["totalSlots"],
        safe=v["crossed"],
        dead=v["dead"],
        open=v["pending"],
    )


def replay(case, cards, options, panels, cost, maps):
    seed = case[0]
    party, hero = choice_people.crew(case, options)
    rows = []
    for role in ROLES:
        party[hero] = timely_trials.base.Stream(seed).hand(cards[role], hero)
        for name in DAYS:
            for mode in MODES:
                for arm in plans(name):
                    stats = Counter()
                    try:
                        with policy(arm, seed, stats):
                            if name == "station":
                                r = station(tuple(party), hero, seed, mode, panels[mode], cost)
                            else:
                                r = colossus(tuple(party), hero, seed, mode, maps[mode], cost)
                        require(r["safe"] + r["dead"] + r["open"] == 4, "missing person")
                    except Exception as e:
                        raise ValueError((seed, role, name, mode, arm)) from e
                    rows.append(
                        [role, name, mode, arm, [int(r[k]) for k in METRICS], [stats[k] for k in OBSERVED]]
                    )
    return [seed, rows]


def work(args):
    folder, out, i, n = args
    inputs = load(Path(folder))
    rows = [replay(c, *inputs) for c in choice_people.cases("fresh")[int(i) :: int(n)]]
    (Path(out) / f"{i}.json").write_text(json.dumps(rows, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("lane_trios", sys.argv[1:-1], int(sys.argv[-1]))
