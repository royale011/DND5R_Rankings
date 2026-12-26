"""Bind the party's captured blade before any surviving traveler can see a snare."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import junction_clock as timing
from . import junction_runs as stage
from . import wagon_survivors as previous
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .ritual_trials import load, record

D = stage.ed.DAY
ARMS = ("loop", "anchor")


def build(dest, parent):
    files = opened(parent)
    dest.mkdir(exist_ok=True)
    s = files[D].decode()
    edits = [
        (
            "    if(!who)return;\n    const d=view(who).attempts.find(e=>e.adapterId==='take-cutter');",
            """    if(!who){
      const id=mobile()[0];
      if(mobile().length!==1||!id||cutter()===id||roomFor(id)<3)return;
      const take=view(id).attempts.find(d=>d.adapterId==='take-cutter');
      need(take,'unavailable shared cutter');
      const n=start(id,take);wait(s.now+n);
      need(lastAction(id)?.status==='completion'&&cutter()===id,'missing scimitar');
      return;
    }
    const d=view(who).attempts.find(e=>e.adapterId==='take-cutter');""",
        ),
        (
            stage.ed.span(s, "  action('road-cut'", "  action('road-land'"),
            (stage.HERE / "junction_snare.js.inc").read_text(),
        ),
        (
            "if(id===cutter()||!cutting(stage))return false;",
            """if(!cutting(stage))return false;
      need(mobile().length===1&&cutter()===id,'not the last adventurer');
      if(deal.snare==='anchor'&&!doRoad(id,'hand-blade'))return false;""",
        ),
        ("doRoad(cutter(),'cut')", "doRoad(id,'cut')"),
        (
            "wait(s.now+12);j.released=s.now;",
            """if(deal.snare==='anchor'){
        const a=actor(id);
        const amount=roadRoll(6,'snare','drop');
        const before=a.hp;
        a.hit(amount,h.day.rd[ids.indexOf(id)]);
        npc.prone.add(id);
        j.drop={id,before,amount,after:a.hp};
        if(!able(a))return false;
        wait(s.now+3);npc.prone.delete(id);
        if(!doRoad(id,'give-back'))return false;
      }else wait(s.now+12);
      j.released=s.now;""",
        ),
    ]
    install(files, D, edits)
    return timing.build(dest, seal(dest, files))


def subset(base, side):
    return [
        x
        for name in previous.street.TIMES
        for x in load(base, name + "-" + side)
        if len(x["haul"]["street"]["survivors"]) == 1
    ]


def run(base, out, n):
    require(1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external")
    out.mkdir(exist_ok=True)
    versions = {
        k: build(out / "programs", base / "programs" / code).name for k, code in load(base, "links").items()
    }
    if (out / "links.gz").exists():
        require(versions == load(out, "links"), "drift")
    else:
        record(out, "links", versions)
    for name in previous.street.TIMES:
        for side in previous.trial.SIDES:
            xs = [x for x in subset(base, side) if x["q"]["street"] == name]
            for arm in ARMS:
                key = f"{name}-{side}-{arm}"
                qs = [dict(x["q"], snare=arm) for x in xs]
                rows = stage.ed.ed.grid.play(out, versions, qs, side, n)
                print(
                    key,
                    len(rows),
                    sum(x["checkpoint"]["openH6"] for x in rows),
                    sum(x["delivered"] for x in rows),
                    flush=True,
                )
                record(out, key, rows)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
