"""Current Pyarados observation. Prior results and tactical alternatives stay separate."""

import json
import sys
from pathlib import Path

from . import secure_day as day
from . import secure_features as more
from . import secure_station
from . import secure_trials as cases
from .chain_catalog import require
from .roles_loadout import choose
from .station_trials import dispatch

base = cases.t
STANDARD = secure_station.actors()
EXTENDED = (more.Trail, more.Keep)


def enact(crew, hero, key, seed, mode, panel, cost, *, disable=False, trace=False):
    identity = key[0]
    forms = [""] * 4
    if identity in more.PACKAGES:
        forms[hero] = more.prepared(identity, crew[hero]) if not disable else ""
        actors = EXTENDED
    else:
        require(not disable, "use only for paired supplementary cases")
        forms[hero] = choose(identity, crew[hero])
        actors = STANDARD
    return day.battle(crew, forms, hero, seed, mode, panel, cost, classes=actors, trace=trace)


def replay(case, options, maps, jobs, cost):
    seed, seats, trio = case
    rng = base.Stream(seed)
    hero = seats.index(0)
    team = [rng.hand(options[trio[k - 1]], i) if k else None for i, k in enumerate(seats)]
    out = []
    for key, hands in jobs.items():
        if key[0] not in more.PACKAGES:
            continue
        team[hero] = rng.hand(hands, hero)
        for m, panel in maps.items():
            try:
                on, _, record, s, f = enact(tuple(team), hero, key, seed, m, panel, cost)
                off = enact(tuple(team), hero, key, seed, m, panel, cost, disable=True)[0]
                actor = f.party[hero] if f else s.team[hero]
                out.append(
                    [
                        key[0],
                        m,
                        off.hex(),
                        on.hex(),
                        dict(sorted(record.items())),
                        [actor.stock[x] for x in ("focus", "soul", "channel", "rage")],
                    ]
                )
            except Exception as exc:
                raise ValueError((seed, key, m)) from exc
    return [seed, out]


def work(args):
    *paths, health, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    cards = base.trials.load(paths, base.trials.SIGNATURE)
    jobs = dict(base.pick(cards, "whole"))
    require(set(more.PACKAGES) <= {k[0] for k in jobs}, "ineligible sources")
    options = base.trials.teams.choices(cards)
    cost = base.profile.catalogue(health, cards)
    maps, _ = base.trials.day.fields()
    rows = [replay(case, options, maps, jobs, cost) for case in cases.series("all")[i::n]]
    (out / f"{i}.json").write_text(json.dumps(rows, separators=(",", ":")), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("secure_current", sys.argv[1:-1], int(sys.argv[-1]))
