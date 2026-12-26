"""Build only the six L1–2 parents and the two signed opening sets.

No actor choices are borrowed from a previous team's successful attempts.
"""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import crag_edition as crag
from . import shaft_edition, shaft_order, shaft_reference, shaft_results, shaft_revision
from .chain_catalog import require
from .ritual_trials import load, record
from .validation import digest, verify_bundle


def run(b, n):
    require(1 <= n <= 16 and not b.resolve().is_relative_to(ROOT.resolve()), "external folder")
    b.mkdir()
    p = shaft_edition.edition(b / "programs", crag.build(b / "code"))
    record(b, "package", p.name)
    refs = {level: shaft_reference.edition(b / "refs", p, level) for level in (1, 2)}
    record(b, "refs", {str(k): v.name for k, v in refs.items()})
    parents = {"full": p, **{str(k): v for k, v in refs.items()}}
    record(b, "order", {k: shaft_order.edition(b / "offshoot", v).name for k, v in parents.items()})
    branches = shaft_revision.fresh(b)
    engine = shaft_revision.common
    starts = list(engine.field_window.cases("1A"))
    folder = branches["main"] / "adventure"
    items = engine.jobs([*engine.NODE, str(folder / "check-start.mjs"), str(folder)], starts, n, 2)
    record(b, "react-start", items)
    record(b, "react", {k: v.name for k, v in branches.items()})
    old = {}
    for level, parent in refs.items():
        qs = [q for q in starts if q["level"] == level]
        rows = engine.jobs(
            [*engine.NODE, str(shaft_reference.HERE / "den_checkpoint.mjs"), str(parent / "adventure")],
            qs,
            n,
            2,
        )
        require([x["q"] for x in rows] == qs, "different opening")
        old.update({(x["q"]["level"], x["q"]["seed"]): x for x in rows})
    record(b, "old-ref", [old[q["level"], q["seed"]] for q in starts])
    meta = shaft_results.public()
    for name, i in (("old-ref", 1), ("react-start", 2)):
        require(digest(load(b, name)) == meta["parents"][i], "different arrival")
    for key, attr in (("order", "orders"), ("react", "reaction"), ("refs", "refs")):
        require(load(b, key) == meta[attr], "different " + key)
    for source in [*parents.values(), *branches.values()]:
        verify_bundle(source, source.name)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
