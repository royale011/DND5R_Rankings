"""One test case per opening, team, clock, and ruler. Do not reuse a strong team's path for its control."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import crag_runs as engine
from . import lane_edition
from . import shaft_order as order
from . import shaft_revision as paid
from . import shaft_runs as before
from .chain_catalog import require
from .ritual_trials import load, record
from .validation import digest, verify_bundle

TESTS = {
    "old": ("shelf", "fixed", "wait"),
    "watch": ("shelf", "watch", "wait"),
    "normal": ("shelf", "watch", "usual"),
    "careful": ("shelf", "watch", "safe"),
    "push": ("shelf", "watch", "press"),
    "leave": ("shelf", "watch", "withdraw"),
    "blind": ("shelf", "blind", "wait"),
    "grip": ("grip", "watch", "usual"),
    "quick": ("press", "watch", "usual"),
    "second": ("second", "watch", "usual"),
    "last": ("last", "watch", "usual"),
    "early": ("second", "watch", "wait"),
    "late": ("last", "watch", "wait"),
}


def questions(tag, side):
    root, arrival, lane = TESTS[tag]
    if side == "full":
        base = paid.questions(root)
    elif root in order.PLANS:
        src, seats = order.PLANS[root]
        base = [dict(q, seats=seats) for q in before.cases(src)]
    else:
        base = before.cases(root)
    return [dict(q, arrival=arrival, lane=lane) for q in base]


def run(parent, work, n, keys):
    require(
        all(not f.resolve().is_relative_to(ROOT.resolve()) for f in (parent, work))
        and 1 <= n <= 16
        and set(keys) <= TESTS.keys(),
        "use external inputs",
    )
    work.mkdir(exist_ok=True)
    if not (work / "programs.gz").exists():
        roots = lane_edition.ancestors(parent)
        record(work, "programs", {k: lane_edition.build(work / "stage", v).name for k, v in roots.items()})
    sites = {k: work / "stage" / sig for k, sig in load(work, "programs").items()}
    for tag in keys or TESTS:
        swap = TESTS[tag][0] in order.PLANS
        for side in ("full", "ref"):
            batch = {}
            qlist = questions(tag, side)
            for level in (0,) if side == "full" else (1, 2):
                folder = sites[("order" + str(level or "")) if swap else str(level or "main")]
                verify_bundle(folder, folder.name)
                for t in engine.work(folder, [q for q in qlist if not level or q["level"] == level], n):
                    q = t["q"]
                    batch[q["level"], q["seed"], q["grid"]] = t
                verify_bundle(folder, folder.name)
            rows = [batch[q["level"], q["seed"], q["grid"]] for q in qlist]
            name = side + "-" + tag
            record(work, name, rows)
            print(name, len(rows), sum(r["delivered"] for r in rows), digest(rows), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), sys.argv[4:])
