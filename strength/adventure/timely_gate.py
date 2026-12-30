"""Compare two actual guard-turn windows on the original same-level crews."""

import json
import sys
from pathlib import Path

from . import timely_colossus as room
from . import timely_trials as t
from .chain_catalog import require
from .roles_exit import maps
from .roles_loadout import choose
from .station_trials import dispatch

MASKS = ("fallen", "downBeforeAttempt", "gotTurn", "raised", "healedTooLate")


def trial(case, jobs, options, panels, cost):
    seed, seats, trio = case
    hero = seats.index(0)
    stream = t.base.Stream(seed)
    crew = [stream.hand(options[trio[k - 1]], i) if k else None for i, k in enumerate(seats)]
    forms = [""] * 4
    output = []
    for key, weights in jobs:
        crew[hero] = stream.hand(weights, hero)
        forms[hero] = choose(key[0], crew[hero])
        for m, paths in sorted(panels.items()):
            values = []
            for policy in room.POLICIES:
                try:
                    game = room.Gate(crew, forms, cost, m, seed, paths, policy=policy, hero=hero)
                    result = game.checkpoint()
                    values.extend(result[k] for k in room.READOUT)
                except Exception as e:
                    raise ValueError((key, seed, m, policy)) from e
            output.append([key[0], m, bytes(values).hex()])
    return seed, output


def work(args):
    *folders, health, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    jobs, options, _, cost = t.load(folders, health, "old")
    panels, _ = maps()
    results = [trial(c, jobs, options, panels, cost) for c in list(t.base.independent())[i::n]]
    (out / f"{i}.json").write_text(json.dumps(results, separators=(",", ":")), encoding="utf8")


def decode(txt):
    a = bytes.fromhex(txt)
    n = len(room.READOUT)
    require(len(a) == n * len(room.POLICIES), "truncated window")
    return {
        name: dict(zip(room.READOUT, a[i * n : (i + 1) * n], strict=True))
        for i, name in enumerate(room.POLICIES)
    }


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("timely_gate", sys.argv[1:-1], int(sys.argv[-1]))
