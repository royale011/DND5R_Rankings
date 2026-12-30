"""Continue a witnessed decision to retreat at H3, with a real route back to the cart."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import wagon_runs as trial
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .ritual_trials import load, record

HERE = Path(__file__).parent
ELIGIBLE = ("shaft-open", "climb-aid-open")
ARMS = trial.ARMS


def build(dest, parent):
    files = opened(parent)
    dest.mkdir(exist_ok=True)
    install(
        files,
        trial.ed.DAY,
        [
            (
                "trip.received!==null,npc.guide.rescuedAt!==null);",
                "trip.received!==null,atFoot||npc.guide.rescuedAt!==null);",
            ),
            ("  const edges=[", "  const edges=[['h8','threshold',120],"),
            (
                "  const climbs=new Map();",
                (HERE / "wagon_foot.js.inc").read_text() + "  const climbs=new Map();",
            ),
            (
                "    function approach(){",
                (HERE / "wagon_back.js.inc").read_text() + "    function approach(){",
            ),
            (
                "    if(stopped)return end(stopped);",
                "    if(stopped)return end(['shaft-open','climb-aid-open'].includes(stopped)?leaveBeforeBreach(stopped):stopped);",
            ),
            (
                "    if(z==='approach')return [{to:'junction'}];",
                "    if(atFoot&&z==='threshold')return [{to:'junction'}];\n    if(atFoot&&z==='junction')return [{to:'village'}];\n    if(z==='approach')return [{to:'junction'}];",
            ),
            ("...(permissions.freed?mobile():ids)", "...((permissions.freed||atFoot)?mobile():ids)"),
        ],
    )
    # The two travel guards have separate effects and must still agree.
    body = files[trial.ed.DAY].decode()
    require(body.count("(permissions.freed?mobile():ids)") == 2, "changed travel checks")
    files[trial.ed.DAY] = body.replace(
        "(permissions.freed?mobile():ids)", "((permissions.freed||atFoot)?mobile():ids)"
    ).encode()
    return seal(dest, files)


def run(home, out, n):
    require(
        1 <= n <= 16 and all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (home, out)),
        "external only",
    )
    out.mkdir(exist_ok=True)
    codes = {k: build(out / "programs", home / "programs" / v).name for k, v in load(home, "links").items()}
    if (out / "links.gz").exists():
        require(load(out, "links") == codes, "stage drift")
    else:
        record(out, "links", codes)
    for side in trial.SIDES:
        for name in ARMS:
            key = name + "-" + side
            qs = [x["q"] for x in load(home, key) if x["reason"] in ELIGIBLE]
            print(key, len(qs), flush=True)
            if (out / (key + ".gz")).exists():
                rows = load(out, key)
            else:
                rows = trial.ed.ed.grid.play(out, codes, qs, side, n)
                record(out, key, rows)
            require([r["q"] for r in rows] == qs, "missing withdrawal")
            print(
                key,
                sum(bool(r["haul"].get("leftShaft")) for r in rows),
                sum(r["goals"][0] is True for r in rows),
                flush=True,
            )


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
