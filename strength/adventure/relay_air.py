"""Replay each real S5 activation, never just the successes in the first branch."""

import json
import sys
from collections import defaultdict
from pathlib import Path

from . import relay_all as census
from . import relay_profile as profile
from . import relay_trials as trials
from .chain_catalog import require
from .fort_trials import SIGNATURE, load
from .landro_return import Stream
from .relay_march import depart
from .relay_rescue import Rescue
from .relay_station import AIR, resume
from .station_trials import dispatch
from .validation import digest

CENSUS = "3acf65ebea692e9234fb2917e39f5600aa6f375ef0538455e8faaae396ca0409"


def openings(path):
    data = json.loads((path / "whole.json").read_bytes())
    require(digest(data) == CENSUS, "different conditions")
    seen = defaultdict(list)
    for key, m, b, row in data[0]:
        mask = row["roofBits"]
        while mask:
            bit = mask & -mask
            s = b * 10000 + bit.bit_length() - 1
            seen[s, m].append((tuple(key), int(bool(row["joinedBits"] & bit))))
            mask -= bit
    return seen


def replay(crew, idx, s, m, panel, info):
    g = Rescue(crew, s, m, panel)
    for j, h in enumerate(crew):
        g.party[j] = profile.Adventurer(j, g.party[j].pos, h, info[profile.key(h)])
    g.team = g.party[:4]
    require(g.play() == "cleared", "lost road")
    _, r = trials.settle(g, trials.BASE, idx)
    move = depart(r)
    branches = []
    for air in AIR:
        if branches and not branches[0][1]:
            branches.append(branches[0])
            continue
        v, f = resume(r, crew, idx, s, panel, move, flight=air)
        require(
            v["roof"] == 1
            and v["fly"] <= v["atRisk"]
            and (not branches or f.committed.elapsed + f.roofAt - f.start == branches[0][-1]),
            "changed preflight path",
        )
        branches.append(
            (
                v["joined"],
                v["atRisk"],
                v["fly"],
                v["casualties"],
                v["patrolLoss"],
                v["window"],
                f.committed.elapsed + f.roofAt - f.start,
            )
        )
    return branches


def work(args):
    *paths, health, prev, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    subjects = load(paths, SIGNATURE)
    options = trials.teams.choices(subjects)
    price = profile.catalogue(health, subjects)
    member = dict(census.jobs(subjects))
    maps, _ = trials.day.fields()
    selected = openings(prev)
    schedule = {s: (order, trio) for s, order, trio in trials.schedule("fresh")}
    results = []
    for (seed, mode), keys in sorted(selected.items())[i::n]:
        order, trio = schedule[seed]
        rng = Stream(seed)
        pos = order.index(0)
        team = [rng.hand(options[trio[k - 1]], j) if k else None for j, k in enumerate(order)]
        cache = {}
        games = []
        for key, ok in keys:
            team[pos] = rng.hand(member[key], pos)
            signature = census.unique(team[pos], price[profile.key(team[pos])])
            if signature not in cache:
                cache[signature] = replay(tuple(team), pos, seed, mode, maps[mode], price)
            arms = cache[signature]
            require(arms[0][0] == ok, "different terminal outcome")
            games.append([key, arms])
        results.append([seed, mode, games])
    (out / f"{i}.json").write_text(json.dumps(results), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("relay_air", sys.argv[1:-1], int(sys.argv[-1]))
