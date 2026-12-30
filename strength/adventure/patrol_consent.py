"""An understood call to regroup does not establish willingness to leave the district."""

import json
import sys
from pathlib import Path
from unittest.mock import patch

from . import lifeline_appeal as ask
from . import lifeline_play as play
from .chain_catalog import require
from .station_trials import dispatch

ARMS = ("single", "advantage", "urgent")


class Regroup(ask.Talk):
    def player_turn(self, p):
        # Follow the positioning request normally on a soldier's own turn.
        # Only the departure request, paid for separately, can update yes.
        if p.i >= 4:
            return play.Battle.player_turn(self, p)
        return super().player_turn(p)


def compare(case, raw, inputs):
    seed, seats, trio = case
    jobs, options, panels, cost = inputs
    hero = seats.index(0)
    require(seed == raw[0], "wrong audience")
    prior = {(n, m): x for n, m, x in raw[1]}
    rng = ask.study.experiment.trial.base.Stream(seed)
    crew = [rng.hand(options[trio[k - 1]], i) if k else None for i, k in enumerate(seats)]
    forms = [""] * 4
    results = []
    for key, hands in jobs:
        name = key[0]
        h = crew[hero] = rng.hand(hands, hero)
        forms[hero] = ask.study.experiment.trial.choose(name, h)
        for mode, panel in sorted(panels.items()):
            if (name, mode) not in prior:
                continue
            earlier = prior.pop((name, mode))
            if not earlier[0][1].get("call"):
                continue
            with patch.object(ask, "Talk", Regroup):
                by = [
                    ask.attempt(crew, forms, seed=seed, hero=hero, mode=mode, panel=panel, cost=cost, arm=arm)
                    for arm in ARMS
                ]
            require(all(row[3] == earlier[0][3] for row in by), "replaced group before invitation")
            results.append([name, mode, by])
    require(not prior, "omitted speaker")
    return seed, results


def work(args):
    *folders, health, source, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    inputs = ask.study.experiment.trial.load(folders, health, "old")
    rows = []
    for c in list(ask.study.schedule())[i::n]:
        prior = json.loads((source / f"{c[0]}.done").read_bytes())
        rows.append(compare(c, prior, inputs))
    (out / f"{i}.json").write_text(json.dumps(rows, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("patrol_consent", sys.argv[1:-1], int(sys.argv[-1]))
