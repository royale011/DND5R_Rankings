"""Paired replay with unchanged admission, seating, road, treatment and exit spell."""

import json
import sys
from pathlib import Path

from . import relief_station as station
from . import timely_trials as trial
from .chain_catalog import require
from .roles_loadout import choose
from .station_trials import dispatch

FIELDS = trial.FIELDS + (
    "revived",
    "opportunities",
    "firstMove",
    "disengage",
    "blocked",
    "walked",
    "next",
    "fellAgain",
    "clear",
    "norDead",
    "afterLoss",
    "spareDivine",
    "patrolDeaths",
)


def compare(game, crew, hero, seed, panel, route, extra, strict):
    rows = {}
    first = None
    for method in station.PLANS:
        if not route or not route.ready:
            book = trial.transfer(game, crew, hero, seed, panel, route, "standard", extra)
        else:
            book = station.run(
                game, crew, hero, seed, panel, route, method, trial.more.Powers if extra else None
            )
        if method == "stay":
            first = book.get("relief")
        require(book.get("relief") == first, "regroup changed the approach")
        if first:
            require(book["cue"] == first["known"] or method == "public", "order leak")
            if method == "public":
                announced = book["cue"]
        rows[method] = [book[k] for k in FIELDS]
        if not strict and first is None:
            break
    if first is None:
        require(all(v == rows["stay"] for v in rows.values()), "unexplained change")
        return None, [rows["stay"]]
    return dict(first, public=announced), list(rows.values())


def run(case, jobs, options, panels, cost):
    seed, seats, trio = case
    hero = seats.index(0)
    rng = trial.base.Stream(seed)
    crew = [rng.hand(options[trio[k - 1]], i) if k else None for i, k in enumerate(seats)]
    forms = [""] * 4
    out = []
    for key, hands in jobs:
        card = crew[hero] = rng.hand(hands, hero)
        name = key[0]
        extra = name in trial.more.PACKAGES
        forms[hero] = trial.more.prepared(name, card) if extra else choose(name, card)
        for mode, panel in sorted(panels.items()):
            try:
                game, route = trial.path(tuple(crew), forms, hero, seed, mode, panel, cost, extra)
                prefix, values = compare(
                    game, tuple(crew), hero, seed, panel, route, extra, seed % 10000 in (0, 40, 122, 240)
                )
                out.append([name, mode, prefix, values])
            except Exception as exc:
                raise ValueError((seed, name, mode)) from exc
    return seed, hero, out


def work(args):
    *folders, health, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    inputs = trial.load(folders, health, "old")
    rows = [run(c, *inputs) for c in sorted(trial.cases("old") + trial.cases("new"))[i::n]]
    (out / f"{i}.json").write_text(json.dumps(rows, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("relief_trials", sys.argv[1:-1], int(sys.argv[-1]))
