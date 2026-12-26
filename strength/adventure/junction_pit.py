"""A direct pursuit needs a reaction to a casualty that earlier rested groups never had."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import junction_runs as stage
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .ritual_trials import load, record


def affected(x):
    f = x["checkpoint"].get("fall")
    if not f:
        return False
    members = x["haul"]["pre"]["members"]
    return f["after"] * 2 <= next(p["max"] for p in members if p["id"] == f["id"])


def build(dest, base):
    dest.mkdir(exist_ok=True)
    files = opened(base)
    install(
        files,
        stage.ed.DAY,
        [
            (
                "  const climbs=new Map();",
                (stage.HERE / "junction_pit.js.inc").read_text() + "  const climbs=new Map();",
            ),
            ("{processCaptive,wild,recordState:", "{processCaptive,pitHelp,recheck,wild,recordState:"),
            (
                "if(!go(z)||!p.processCaptive(z)||!recoverParty())return stop('trail-open');",
                "if(!go(z)||!p.processCaptive(z)||(z==='pit'&&!p.pitHelp())||!recoverParty())return stop('trail-open');",
            ),
            (
                "if(!p.processCaptive('exit'))return stop('pit-open');",
                "if(!p.processCaptive('exit'))return stop('pit-open');p.recheck();",
            ),
        ],
    )
    install(
        files,
        stage.ed.ROOM,
        [
            (
                "  function trackLife(now,notes=[]){",
                "  const lifeRoom=id=>position(id)?.at==='pit'?'pit':current??'start';\n  function trackLife(now,notes=[]){",
            ),
            ("labelled(day.r,current??'start',0,id,'wake')", "labelled(day.r,lifeRoom(id),0,id,'wake')"),
            ("day.rd[i],current,0,id,'post-death'", "day.rd[i],lifeRoom(id),0,id,'post-death'"),
        ],
    )
    return seal(dest, files)


def run(root, n):
    require(1 <= n <= 16 and not root.resolve().is_relative_to(ROOT.resolve()), "outside")
    out = root / "care"
    out.mkdir(exist_ok=True)
    codes = {
        k: build(out / "programs", root / "direct/programs" / p).name
        for k, p in load(root / "direct", "links").items()
    }
    if (out / "links.gz").exists():
        require(codes == load(out, "links"), "stale")
    else:
        record(out, "links", codes)
    for side in stage.run.SIDES:
        qs = [x["q"] for x in load(root / "direct", side) if affected(x)]
        print(side, len(qs), flush=True)
        for k, chosen in (
            (side, qs),
            (
                "late-" + side,
                [
                    dict(x["q"], separate=True)
                    for x in load(root / "direct", side)
                    if affected(x) and not x["checkpoint"]["fall"]["after"]
                ],
            ),
        ):
            if not (out / (k + ".gz")).exists():
                record(out, k, stage.ed.ed.grid.play(out, codes, chosen, side, n))


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
