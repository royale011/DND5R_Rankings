"""Two clear targets or three with a friendly in the blast, same party and clock."""

import sys
from pathlib import Path

from . import friendly_grid as mesh
from . import friendly_trial as trial
from . import rejoin
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

PARENT = "ab4031f127a88ba7e0b5c23ec3ac22f08c9e183975f1efa51aec5900a0a3f853"
POINT = "court-north-aim"
ORIGINS = {**mesh.ORIGINS, POINT: (7.5, -17.5)}
ANCHORS = {**mesh.DIRECTIONS, POINT: [5, -20, 0]}


def build(root):
    orig = root / "vault" / PARENT
    if not orig.exists():
        orig = mesh.build(root)
    require(orig.name == PARENT, "wrong fire template")
    f = opened(orig)
    name = "doomvault_approach.mjs"
    before = encode(mesh.ORIGINS).decode()
    after = encode(ORIGINS).decode()
    change(
        f,
        name,
        [
            (before, after),
            ("const edgePoint='court-east-aim';", "const edgePoint='court-north-aim';"),
            ("loc(edgePoint,'32',B,[20,0,0]);", "loc(edgePoint,'32',B,[5,-20,0]);"),
            ("opt.rule==='edge'&&area(id)==='32'", "area(id)==='32'"),
            (
                "const pick=clean??(opt.rule==='risk'?mixed:null);",
                """const extra=mixed&&(!clean||mixed.cluster.length>clean.cluster.length);
    const pick=opt.rule==='risk'&&extra?mixed:clean;""",
            ),
        ],
    )
    change(f, "intersection.json", [(before, after)])
    return seal(root / "vault", f)


def driver():
    return mesh.driver()


def cases(inputs):
    for q in trial.cases(inputs):
        if q["rule"] == "spare":
            yield q | {"rule": "flank"}
        if q["rule"] == "risk" and q["retry"] in (2, 41):
            yield q


if __name__ == "__main__":
    work = Path(sys.argv[1])
    p = build(work)
    print(p.name, digest(driver()), flush=True)
    rejoin.execute(
        work, int(sys.argv[2]), p, driver(), "flank", list(cases(rejoin.frozen()))
    )
