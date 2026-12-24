"""Try the module's explicit Strength check, with no assumed magical clearance."""

import sys
from pathlib import Path

from . import gemstone_batch as batch
from . import gemstone_service as service
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest


def build(root, plan):
    f = opened(batch.build(root, plan))
    mark = "  const galleryHits=[];"
    change(
        f,
        "museum.mjs",
        [
            (mark, (service.HERE / "gemstone_force.js.inc").read_text() + "\n" + mark),
            (
                "['wing-guard','wing-partner'].includes(id)",
                "['wing-guard','wing-partner',guardId].includes(id)",
            ),
            (
                "galleryHits,foot:balance()",
                "arrivals:findings,galleryHits,foot:balance()",
            ),
        ],
    )
    return seal(root / "museum-code", f)


def run(root, n):
    batch.earlier.prepare(root, n)
    jobs = {"grasp": {}, "none": {}}
    for key, _, _, _, _, _, qs in batch.groups(batch.earlier.party(), ("force",)):
        for q in qs.values():
            if q["expedition"].get("tests"):
                jobs[key[-1]][digest(q)] = q
    for plan, packets in jobs.items():
        batch.gate.receipt.execute(
            root,
            n,
            build(root, plan),
            "force-" + plan,
            service.driver(plan),
            list(packets.values()),
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
