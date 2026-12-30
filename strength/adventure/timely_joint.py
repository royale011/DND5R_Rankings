"""Cross the retreat and treatment decisions on the very same openings."""

import json
import sys
from pathlib import Path

from . import secure_portal as portal
from . import timely_cost as price
from . import timely_estimate as sized
from . import timely_station as station
from . import timely_trials as trial
from .chain_catalog import require
from .roles_loadout import choose
from .station_trials import dispatch

MIX = (
    ("plain", "standard"),
    ("plain", "protect"),
    ("estimate", "standard"),
    ("estimate", "protect"),
    ("sixth", "standard"),
    ("sixth", "protect"),
)


class Measured(sized.Estimate):
    control = False


def run(case, jobs, options, panels, cost):
    seed, seats, trio = case
    pos = seats.index(0)
    rng = trial.base.Stream(seed)
    actors = [rng.hand(options[trio[k - 1]], i) if k else None for i, k in enumerate(seats)]
    forms = [""] * 4
    rows = []
    for key, hands in jobs:
        h = actors[pos] = rng.hand(hands, pos)
        forms[pos] = choose(key[0], h)
        crew = tuple(actors)
        for m, panel in sorted(panels.items()):
            game, route = trial.path(crew, forms, pos, seed, m, panel, cost, False)
            if not (route and route.ready):
                continue
            batch = []
            for method, trigger in MIX:
                controller = {"plain": station.Timing, "estimate": Measured, "sixth": price.Invest}[method]
                cls = type("Joint", (controller,), {"tendency": trigger, "hero": pos, "budget": "sixth"})
                book = portal.run(game, crew, pos, seed, panel, route, "first", behaviour=cls)
                batch.append([book[k] for k in (*trial.FIELDS, *price.COST)])
            rows.append([key[0], m, batch])
    return seed, rows


def work(args):
    *folders, health, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    inputs = trial.load(folders, health, "old")
    rows = [run(c, *inputs) for c in sorted(trial.cases("old") + trial.cases("new"))[i::n]]
    require(rows, "empty shard")
    (out / f"{i}.json").write_text(json.dumps(rows, separators=(",", ":")), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("timely_joint", sys.argv[1:-1], int(sys.argv[-1]))
