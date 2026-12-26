"""Hold out independent full cycles with the same baseline abilities in all four seats."""

import json
import sys
from pathlib import Path

from . import relay_traits as action
from . import relay_trials as study
from .chain_catalog import require
from .fort_trials import SIGNATURE, load
from .landro_return import Stream
from .relay_march import depart
from .relay_station import resume
from .station_trials import dispatch

BATCHES = (811081, 811099, 811123, 811133, 811147, 811159, 811163, 811181, 811193, 811207, 811211, 811229)
SUBJECTS = (*study.teams.OPTIONS, action.ASSASSIN, action.BERSERKER)
SKILLS = {"Rogue": "aim", "Barbarian": "thrown", action.ASSASSIN: "assassinate", action.BERSERKER: "both"}
COUNTS = (
    "trail",
    "continued",
    "four",
    "court",
    "roof",
    "joined",
    "heroDied",
    "fighterDead",
    "casualties",
    "patrolLoss",
    "atRisk",
    "window",
    "trailWindow",
    "prayer",
    "escape",
    "partialJoined",
)


def schedule(batch):
    require(batch in BATCHES, "not held out")
    for j, trio in enumerate(study.cycle.sequence(batch)):
        if j % 24 == 0:
            orders = study.cycle.panels.cycle(study.teams.POSITIONS, batch, f"holdout/{j}")
        yield batch * 10000 + j, orders[j % 24], trio


def case(options, mode, panel, plan, subject):
    seed, seats, trio = plan
    roster = (subject, *trio)
    actor = seats.index(0)
    stream = Stream(seed)
    crew = tuple(stream.hand(options[roster[n]], j) for j, n in enumerate(seats))
    g = action.Road(crew, seed, mode, panel)
    for q, n in zip(g.team, seats, strict=True):
        q.probe = SKILLS.get(roster[n], "legacy")
    g.play()
    stats, s = study.settle(g, study.BASE, actor)
    stats["casualties"] = stats["roadDeath"]
    stats["fighterDead"] = stats["heroDied"]
    if stats["trail"]:
        route = depart(s)
        if route.ready:
            final, _ = resume(s, crew, actor, seed, panel, route, controller=action.Fort)
            for k, v in final.items():
                stats[k] = v
            stats["partialJoined"] = stats["joined"] * stats["partial"]
    return [stats[k] for k in COUNTS]


def one(options, panels, plan):
    data = {}
    for m, p in panels.items():
        series = []
        for k in SUBJECTS:
            try:
                series.append(case(options, m, p, plan, k))
            except Exception as exc:
                raise ValueError((plan, m, k)) from exc
        data[m] = series
    return plan[0], data


def work(args):
    *paths, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    cards = load(paths, SIGNATURE)
    choices = {**study.teams.choices(cards), **action.picks(cards)}
    maps, _ = study.day.fields()
    plans = [plan for b in BATCHES for plan in schedule(b)]
    records = [one(choices, maps, plan) for plan in plans[i::n]]
    (out / f"{i}.json").write_text(json.dumps(records), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("relay_repeat", sys.argv[1:-1], int(sys.argv[-1]))
