"""Paired openings with observed language, delayed replies and stateful evacuation."""

import json
import sys
from pathlib import Path

from . import interpret_fight as fight
from . import lifeline_fresh as fresh
from .chain_catalog import require
from .station_trials import dispatch
from .validation import digest

trial = fresh.experiment.trial


def parties(case, inputs):
    seed, seats, trio = case
    hero = seats.index(0)
    jobs, options, panels, cost = inputs
    rng = trial.base.Stream(seed)
    crew = [rng.hand(options[trio[k - 1]], i) if k else None for i, k in enumerate(seats)]
    forms = [""] * 4
    for (name, _, _), hands in jobs:
        h = crew[hero] = rng.hand(hands, hero)
        forms[hero] = trial.choose(name, h)
        for mode, panel in sorted(panels.items()):
            yield name, mode, (tuple(crew), tuple(forms), hero, seed, mode, panel, cost)


def compare(case, raw, inputs):
    seed, seats, _ = case
    require(raw[:2] == [seed, seats.index(0)] and len(raw[2]) == 30, "changed seats")
    ref = {(n, m): (values, notes) for n, m, values, notes in raw[2]}
    results = []
    for name, mode, args in parties(case, inputs):
        values, notes = ref.pop((name, mode))
        active = "call" in notes.get("scene", {})
        # Only the response to this first signal changes. Replay a negative sample in both batches.
        if not active and seed % 10000 not in (2, 73, 188):
            continue
        rows = [fight.attempt(*args, arm) for arm in fight.ARMS]
        require(
            len({q[3] for q in rows}) == 1
            and all(
                digest(q[1].get("call")) == digest(notes.get("scene", {}).get("call")) and q[4] == rows[0][4]
                for q in rows
            ),
            "earlier divergence",
        )
        if active:
            results.append([name, mode, rows])
        else:
            previous = dict(zip(fresh.experiment.FIELDS, values[2][:-1], strict=True))
            require(
                all(not q[2] and q[0] == [previous[k] for k in fight.FIELDS] for q in rows),
                "anticipated signal",
            )
    require(not ref, "omitted party")
    return seed, results


def part(args):
    *folders, health, source, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    inputs = trial.load(folders, health, "old")
    data = []
    for c in list(fresh.schedule())[i::n]:
        try:
            row = compare(c, json.loads((source / f"{c[0]}.done").read_bytes()), inputs)
        except Exception as e:
            raise ValueError(c) from e
        data.append(row)
        (out / f"{c[0]}.done").write_text(json.dumps(row, separators=(",", ":")))
    (out / f"{i}.json").write_text(json.dumps(data, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        part(sys.argv[2:])
    else:
        dispatch("interpret_trials", sys.argv[1:-1], int(sys.argv[-1]))
