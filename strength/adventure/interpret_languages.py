"""Cross every speaker assignment. Explicit XPHB roll scenario, never inferred play rates."""

import gzip
import json
import sys
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

from . import interpret_fight as fight
from . import interpret_trials as trials
from .chain_catalog import read, require
from .station_trials import dispatch
from .validation import digest

LANGUAGE_TABLE = "/bookData/0/data/2/entries/3/entries/4/entries/6/entries/2"
ENVS = ("common", "either")


def chance():
    rows = read("book/book-xphb.json", LANGUAGE_TABLE)["rows"]
    faces = set()
    other = []
    elvish = 0
    for cell, name, _ in rows[1:]:
        dice = cell["roll"]
        a, b = (dice["exact"],) * 2 if "exact" in dice else (dice["min"], dice["max"])
        group = set(range(a, b + 1))
        require(faces.isdisjoint(group), "duplicate table row")
        faces.update(group)
        if name == "{@language Elvish|XPHB}":
            elvish = len(group)
        else:
            other.append(len(group))
    require(elvish == 2 and faces == set(range(1, 13)), "recheck starting languages")
    # Redraw only a duplicate within this PC's two languages. No cross-party redraw.
    return Fraction(elvish, 12) + sum(Fraction(i, 12) * Fraction(elvish, 12 - i) for i in other)


def mass(mask, p):
    require(0 <= mask < 16 and 0 <= p <= 1, "speaker mask")
    return p ** mask.bit_count() * (1 - p) ** (4 - mask.bit_count())


@lru_cache(16)
def specify(mask):
    class Party(fight.Meeting):
        def contact(self, p, t, *, gesture=False):
            if not gesture and t.i == 6 and p.i < 4 and mask >> p.i & 1:
                return p.awake and t.awake and not p.silenced and self.sight(p, t, 60)
            return super().contact(p, t, gesture=gesture)

    return Party


def translate(mask, seats):
    require(sorted(seats) == list(range(4)), "missing seat")
    return sum(((mask >> role) & 1) << i for i, role in enumerate(seats))


def run(case, inputs, previous):
    s, seats, _ = case
    require(previous[0] == s, "wrong party")
    prior = {(n, m): r for n, m, r in previous[1]}
    expand = [translate(mask, seats) for mask in range(16)]
    results = []
    for n, m, args in trials.parties(case, inputs):
        if (n, m) not in prior:
            continue
        baseline = dict(zip(fight.ARMS, prior.pop((n, m)), strict=True))
        rows = []
        for label in ENVS:
            records = []
            for mask in expand:
                row = fight.attempt(*args, label, battle=specify(mask))
                require(row[3:] == baseline[label][3:], "different signal")
                if not mask:
                    require(digest(row) == digest(baseline[label]), "no speaker changed")
                if mask == 15:
                    require(row[0] == baseline["direct"][0], "all speakers changed")
                records.append(row)
            rows.append(records)
        results.append([n, m, rows])
    require(not prior, "unmatched request")
    return s, results


def part(args):
    *folders, health, prior, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    inputs = trials.trial.load(folders, health, "old")
    results = []
    for case in list(trials.fresh.schedule())[i::n]:
        seed = case[0]
        row = run(case, inputs, json.loads((prior / f"{seed}.done").read_bytes()))
        (out / f"{seed}.json.gz").write_bytes(
            gzip.compress(json.dumps(row, separators=(",", ":")).encode(), compresslevel=2, mtime=0)
        )
        results.append([seed, digest(row)])
    (out / f"{i}.json").write_text(json.dumps(results))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        part(sys.argv[2:])
    else:
        dispatch("interpret_languages", sys.argv[1:-1], int(sys.argv[-1]))
