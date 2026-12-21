"""Preserve original flight, resources, initiative and approach. Change the runner's destination only."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import captive_runs as trial
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .ritual_trials import load, record
from .validation import verify_bundle

ed = trial.ed
PARENTS = ("ordinary", "able")
SIGNALS = ("post", "chief")


def build(dest, parent):
    files = opened(parent)
    src = files[ed.DAY].decode()
    i = src.index("  world('runner-arrives'")
    j = src.index("  world('life'", i)
    install(
        files,
        ed.DAY,
        [
            (src[i:j], ed.include("alarm")),
            (
                "  const edges=[",
                """  need(['post','chief'].includes(opt.signal)&&!deal.alert,'invalid signal');
  const edges=[['trail','outer-post',5*5280],['outer-post','h8',300],['h8','outer-post',300],""",
            ),
            ("contact:via.contact,external:deal.alert", "contact:via.contact,external:npc.interior().warned"),
        ],
    )
    install(
        files,
        ed.ROOM,
        [
            (
                "    arriveRunner(id){",
                """    postRunner(id,to){
      const r=road.find(e=>e.id===id);
      need(r&&r.escaped&&r.e.hp>0,'no live runner');
      r.zone=to;r.speedUntil=null;
    },
    heardNews(){roomState.warned=true;},
    arriveRunner(id){""",
            )
        ],
    )
    install(
        files,
        ed.grid.source.HARNESS,
        [
            (
                "  checkpoint.road=opening.battle.road;",
                """  checkpoint.road=opening.battle.road;
  checkpoint.fled=prefix.find(e=>e.detail?.action==='escaped-road')?.at??null;
  checkpoint.movements=prefix.flatMap(e=>(e.effects??[]).filter(f=>f.kind==='transfer'&&f.ids?.includes(checkpoint.alarm?.id))
    .map(f=>[e.at,f.from,f.to]));""",
            )
        ],
    )
    dest.mkdir(exist_ok=True)
    return seal(dest, files)


def parents(work, side):
    main = trial.combine(side, "ordinary", None, load(work, "ordinary-" + side))
    return {"ordinary": main, "able": trial.combine(side, "able", main, load(work, "able-" + side))}


def candidates(group, signal):
    # Some runs are shared between the two morale rules. Reuse exactly the
    # same complete request, never a row selected by its eventual outcome.
    requests = {}
    for cases in group.values():
        for x in cases.values():
            if x["checkpoint"]["bolted"]:
                q = x["q"]
                requests[trial.addr(x), q["captive"]["flight"]] = {
                    **q,
                    "captive": {**q["captive"], "signal": signal},
                }
    return list(requests.values())


def run(work, out, n):
    require(
        1 <= n <= 16 and all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (work, out)),
        "external cache",
    )
    out.mkdir(exist_ok=True)
    codes = {
        k: build(out / "programs", work / "programs" / code).name for k, code in load(work, "links").items()
    }
    if (out / "links.gz").exists():
        require(load(out, "links") == codes, "stage drift")
    else:
        record(out, "links", codes)
    for side in trial.SIDES:
        group = parents(work, side)
        for signal in SIGNALS:
            qs = candidates(group, signal)
            for flight in ("living", "fighting"):
                key = side + "-" + signal + "-" + flight
                part = [q for q in qs if q["captive"]["flight"] == flight]
                print(key, len(part), flush=True)
                if (out / (key + ".gz")).exists():
                    require([x["q"] for x in load(out, key)] == part, "changed sample")
                    continue
                rows = ed.grid.play(out, codes, part, side, n)
                record(out, key, rows)
                print(key, sum(x["delivered"] for x in rows), flush=True)
    for code in codes.values():
        verify_bundle(out / "programs" / code, code)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
