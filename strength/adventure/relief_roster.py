"""Reopen every station dispatch. Store only rows with an actual alternative."""

import csv
import gzip
import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import relief_trials as experiments
from . import timely_trials as trial
from .chain_catalog import require
from .live_pilot import sha
from .station_trials import dispatch
from .timely_review import SIZE, decode

BASE = ROOT / "docs/work-notes/timely-20261219"


def archive():
    source = BASE / "seats.csv.gz"
    audit = json.loads((BASE / "audit.json").read_bytes())
    require(
        sha(source.read_bytes()) == next(h for name, n, h in audit["files"] if name == source.name),
        "station receipt changed",
    )
    rows = {}
    with gzip.open(source, "rt", encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream):
            key = (row["identity"], row["role"], row["variant"]), row["mode"], int(row["batch"])
            raw = bytes.fromhex(row["data"])
            require(key not in rows and len(raw) == 286 * len(trial.TRAITS) * SIZE, "receipt size")
            rows[key] = raw
    require(len(rows) == 548 * 4, "incomplete panel")
    return rows


def prior(data, key, mode, seed):
    batch, j = divmod(seed, 10000)
    size = SIZE * len(trial.TRAITS)
    return decode(data[key, mode, batch][j * size : (j + 1) * size].hex())["standard"]


def roster(case, jobs, options, panels, cost, data):
    seed, seats, trio = case
    hero = seats.index(0)
    rng = trial.base.Stream(seed)
    fixed = [rng.hand(options[trio[k - 1]], i) if k else None for i, k in enumerate(seats)]
    forms = [""] * 4
    cache = {}
    count = 0
    repeats = 0
    out = []
    strict = seed in trial.base.SAMPLE
    for j, (key, hands) in enumerate(jobs):
        card = fixed[hero] = rng.hand(hands, hero)
        name = key[0]
        extra = name in trial.more.PACKAGES
        forms[hero] = trial.more.prepared(name, card) if extra else trial.choose(name, card)
        mark = trial.base.hand_group(card, cost, forms[hero]), extra
        for mode, panel in sorted(panels.items()):
            expected = prior(data, key, mode, seed)
            if not strict and not expected[4]:
                continue
            count += 1
            if (mark, mode) not in cache or strict:
                game, route = trial.path(tuple(fixed), forms, hero, seed, mode, panel, cost, extra)
                cache[mark, mode] = experiments.compare(
                    game, tuple(fixed), hero, seed, panel, route, extra, strict
                )
                repeats += 1
            first, values = cache[mark, mode]
            require(bytes(values[0][:SIZE]) == expected, f"changed standard {seed} {key} {mode}")
            if first:
                out.append([j, mode, first, bytes(x for r in values for x in r).hex()])
    return [seed, count, repeats, out]


def work(args):
    *folders, health, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    inputs = trial.load(folders, health, "whole")
    data = archive()
    rows = []
    for case in sorted(trial.cases("whole"))[i::n]:
        row = roster(case, *inputs, data)
        rows.append(row)
        (out / f"{case[0]}.done").write_text(json.dumps(row, separators=(",", ":")))
    (out / f"{i}.json").write_text(json.dumps(rows, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("relief_roster", sys.argv[1:-1], int(sys.argv[-1]))
