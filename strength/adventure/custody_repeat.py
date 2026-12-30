"""Conditional H2 continuations at a shared knockdown. No new road samples."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import custody_prize as prize
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import verify_bundle

f, c = prize.f, prize.c
MODES = ("roam", "guard", "secure")
STARTS = ("down", "rise")
# A disjoint, deterministic range. Both seats and all policies see the
# same continuation at the same event. No winner selection.
FACES = range(818300001, 818300129)


def bind(root, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "outside only")
    dest = out / "programs"
    dest.mkdir(exist_ok=True, parents=True)
    codes = {}
    for key, h in load(root / "guard", "links").items():
        if key not in ("aid-main", "aid-2"):
            continue
        path = root / "guard" / "programs" / h
        verify_bundle(path, h)
        files = opened(path)
        f.change(
            files,
            "adventure/ambush_turns.mjs",
            [
                (
                    "    function recoverPrize(r){",
                    "    function recoverPrize(r){\n      if(deal.ground==='roam')return false;",
                ),
                (
                    "  const deathRoll=(i,n)=>labelled(day.rd[i],current,n,ids[i],'death');",
                    """  let extraStream=null;
  const deathRoll=(i,n)=>{
     const d=labelled(day.rd[i],current,n,ids[i],'death');
     if(current!=='threshold')return d;
     return {die:sides=>{
       const original=d.die(sides);
       const next=extraStream===null?original:face(extraStream,sides,'revive',n,ids[i]);
       (observed.post.extraSaves??=[]).push({id:ids[i],n,original,next,stream:extraStream});
       return next;
     }};
  };""",
                ),
                (
                    "face(deal.seed,sides,'post-entry',...tags);",
                    "face(extraStream??deal.seed,sides,'post-entry',...tags);",
                ),
                (
                    "      arrest.push(e);",
                    """      arrest.push(e);
      if(arrest.length===1&&deal.restart==='down')extraStream=deal.repeat;""",
                ),
                (
                    "    function second(i,rd){",
                    """    function second(i,rd){
      if(deal.restart==='rise'&&arrest.length&&extraStream===null){
        need(rd===13&&i===3&&hero(ids[i]).hp===1,'not the same recovery');
        extraStream=deal.repeat;
      }""",
                ),
            ],
        )
        codes[key] = seal(dest, files).name
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "different trial")
    return codes


def opening(root, k):
    samples = [
        x
        for x in prize.inputs(root, k)
        if x["q"]["level"] == 2
        and x["q"]["route"] == "split"
        and x["q"]["seed"] == 119221007
        and x["q"]["posture"] == "scout"
        and x["q"]["grid"] == "square"
    ]
    require(len(samples) == 1 and c.v.wave(samples[0])["asked"] == 1, "changed roll")
    return samples[0]


def requests(x):
    return [
        dict(x["q"], ground=mode, restart=phase, repeat=n)
        for n in FACES
        for phase in STARTS
        for mode in MODES
    ]


def run(root, n, probe):
    out = root / ("try-again" if probe else "repeat")
    codes = bind(root, out)
    for k in ("aid-2", "aid-main"):
        base = opening(root, k)
        req = requests(base)
        c.launch(out, k, codes[k], req[:6] if probe else req, n)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]))
