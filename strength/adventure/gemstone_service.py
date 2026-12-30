"""A relief guard retains its native patrol and cannot cross a triggered lock by key."""

import json
import sys
from pathlib import Path

from . import gemstone_batch as batch
from . import reacquire_batch as parent
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PRIMARY = {
    "grasp": "a3947f96d173a66e8af460a8eb717c806421d80b2cc58164b751b614f1c150ba",
    "none": "5f4b54edac235df7d488cded817321b9165307edfbd74ca0ba4e29a4362ff3be",
}
HERE = Path(__file__).parent


def code(root, plan):
    p = batch.build(root, plan)
    require(p.name == PRIMARY[plan], "different gallery")
    f = opened(p)
    mark = "  const galleryHits=[];"
    change(
        f,
        "museum.mjs",
        [
            (mark, (HERE / "gemstone_service.js.inc").read_text() + "\n" + mark),
            (
                "['wing-guard','wing-partner'].includes(id)",
                "['wing-guard','wing-partner',relief[1]].includes(id)",
            ),
            ("galleryHits,foot:balance()", "arrivals,galleryHits,foot:balance()"),
        ],
    )
    return seal(root / "museum-code", f)


def driver(plan):
    return batch.driver(plan).replace(
        "galleryHits:r.galleryHits,", "arrivals:r.arrivals,galleryHits:r.galleryHits,"
    )


def run(root, workers):
    parent.old.prepare(root, workers)
    jobs = {"grasp": {}, "none": {}}
    for key, _, _, _, _, _, qs in batch.groups(batch.earlier.party(), ("lock", "pass")):
        for q in qs.values():
            if "relief" in q["expedition"]:
                jobs[key[-1]][digest(q)] = q
            else:
                record = json.loads(
                    (root / ("gallery-" + key[-1]) / (digest(q) + ".json")).read_bytes()
                )
                require(
                    record["q"] == q and record["edition"] == PRIMARY[key[-1]],
                    "changed unaffected route",
                )
    for plan, qs in jobs.items():
        edition = code(root, plan)
        parent.old.gate.receipt.execute(
            root, workers, edition, "service-" + plan, driver(plan), list(qs.values())
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
