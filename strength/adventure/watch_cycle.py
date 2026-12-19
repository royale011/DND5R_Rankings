"""A growing, predeclared sample of same-level trios. One trio per opening."""

import json
import sys
from collections import Counter
from itertools import combinations
from pathlib import Path

from . import watch_day as day
from . import watch_panels as panels
from . import watch_support as support
from . import watch_teams as teams
from .chain_catalog import require
from .fort_trials import SIGNATURE, load
from .station_trials import dispatch
from .watch_cover import Cover
from .watch_pursuit import Pursuit
from .watch_trail import Ambush

BATCHES = (541999, 542021)
ORDERS = ("alone", "screen", "assist")
COUNTS = ("court", "roof", "opened", "dead", "patrolLoss", "sent", "window", "late")
EVENTS = ("trail", "continued", "dead", "selfDead", "split", "noWalker", "noWalk", "trailWindow")


def orbit(trio):
    labels = teams.CLASSES
    return tuple(
        sorted({tuple(sorted(labels[(labels.index(t) + shift) % 13] for t in trio)) for shift in range(13)})
    )


def sequence(batch):
    # Each 13-row orbit contains every label exactly three times.
    # Choose the two starter orbits and the tail before seeing any rolls.
    orbits = sorted({orbit(group) for group in teams.TRIOS})
    starter = sorted({orbit(group) for group in panels.registered()})
    tail = [g for g in orbits if g not in starter]
    blocks = panels.cycle(starter, batch, "first") + panels.cycle(tail, batch, "more")
    rows = [t for j, g in enumerate(blocks) for t in panels.cycle(g, batch, f"orbit/{j}")]
    require(len(rows) == len(set(rows)) == 286 and set(rows) == set(teams.TRIOS), "incomplete cycle")
    require(set(rows[:26]) == set(panels.REDUCED), "changed prefix")
    for i in range(13, len(rows) + 1, 13):
        counts = Counter(k for t in rows[:i] for k in t)
        require(len(counts) == 13 and len(set(counts.values())) == 1, "unequal teammates")
    pairs = Counter(p for t in rows[:26] for p in combinations(t, 2))
    require(pairs == Counter(combinations(teams.CLASSES, 2)), "missing pair")
    return rows


def schedule(batch):
    require(batch in BATCHES, "unknown seed")
    series = sequence(batch)
    for j, trio in enumerate(series):
        if j % 24 == 0:
            order = panels.cycle(teams.POSITIONS, batch, f"seat/{j}")
        if j < 26:
            fixed = trio
        else:
            if j % 26 == 0:
                repeat = panels.cycle(panels.REDUCED, batch, f"short/{j}")
            fixed = repeat[j % 26]
        yield batch * 10000 + j, order[j % 24], trio, fixed


def cell(crew, idx, seed, mode, panel):
    g = Ambush(crew, seed, mode, panel)
    g.play()
    road, walk = day.junction(g, idx)
    results = []
    if walk is not None:
        for arm, controller in (("closed", Pursuit), ("escort", Cover), ("escort", Pursuit)):
            record, _ = support.trial(g, crew, idx, mode, panel, seed, walk, arm, controller=controller)
            results.append([record[support.FIELDS.index(k)] for k in COUNTS])
    return [road[k] for k in EVENTS], results


def one(seed, positions, full, fixed, maps, choices):
    out = {}
    for mode, panel in maps.items():
        for tag, trio in (("cycle", full), ("repeat", fixed)):
            if full == fixed and tag == "repeat":
                out[mode, tag] = out[mode, "cycle"]
                continue
            series = []
            for name in teams.OPTIONS:
                crew, idx = teams.arrange(trio, name, choices, seed, positions)
                try:
                    series.append(cell(crew, idx, seed, mode, panel))
                except Exception as exc:
                    raise ValueError((seed, positions, mode, trio, name)) from exc
            out[mode, tag] = series
    return seed, positions, full, fixed, {"/".join(key): values for key, values in out.items()}


def work(args):
    *paths, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    options = teams.choices(load(paths, SIGNATURE))
    maps, _ = day.fields()
    jobs = [plan for b in BATCHES for plan in schedule(b)]
    result = [one(*plan, maps, options) for plan in jobs[i::n]]
    (out / f"{i}.json").write_text(json.dumps(result), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("watch_cycle", sys.argv[1:-1], int(sys.argv[-1]))
