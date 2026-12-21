"""Two additional, disjoint batches. Choose replay eligibility before scoring the outcome."""

import sys
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import well_follow as advance
from . import well_runs as base
from .chain_catalog import require
from .grid_policy import MODES
from .ritual_trials import load, record
from .validation import digest

STARTS = (116221001, 119221001)
COUNT = 128
SIDES = ("full", "ref")
CONDITIONS = ("closed", "exit", "open", "hands", "bump", "sides", "noAid", "reserve", "fall", "cover")


def address(q):
    return q["level"], q["seed"], q["grid"]


def batches():
    seen = {q["seed"] for q in base.questions("open", "full")}
    seq = [(s + i, l) for s, i, l in product(STARTS, range(COUNT), (1, 2))]
    require(len(set(seq)) == len(seq) and all(k not in seen for k, _ in seq), "reused openings")
    return seq


def cases(tag, side):
    qs = advance.questions(tag, side) if tag in advance.ARMS else base.questions(tag, side)
    by = {(v["level"], v["grid"]): v for v in qs}
    require(
        all(q == dict(by[q["level"], q["grid"]], seed=q["seed"]) for q in qs), "non-interchangeable input"
    )
    return [dict(by[l, r], seed=s) for s, l in batches() for r in MODES]


def witnessed(x):
    return any(v and v.get("action") == "lip-contact" for *_, v, _ in x["steps"])


def cohort(source):
    # Join both sides and both rulers. No use of the result, survival,
    # kill count, chosen spell, or direction of the difference.
    return {address(x["q"])[:2] for side in SIDES for x in load(source, side + "-exit") if witnessed(x)}


def run(first, second, out, n, keys):
    require(
        1 <= n <= 16
        and set(keys) <= set(CONDITIONS)
        and all(not w.resolve().is_relative_to(ROOT.resolve()) for w in (first, second, out)),
        "external runs",
    )
    out.mkdir(exist_ok=True)
    active = None
    for key in keys or CONDITIONS:
        if key not in ("closed", "exit") and active is None:
            active = cohort(out)
        home = second if key in advance.ARMS else first
        programs = load(home, "links")
        for side in SIDES:
            qs = cases(key, side)
            if key not in ("closed", "exit"):
                qs = [q for q in qs if address(q)[:2] in active]
            rows = base.play(home, programs, "open", side, n, qs)
            record(out, side + "-" + key, rows)
            print(side, key, len(rows), sum(t["delivered"] for t in rows), digest(rows), flush=True)


if __name__ == "__main__":
    run(*(Path(s) for s in sys.argv[1:4]), int(sys.argv[4]), sys.argv[5:])
