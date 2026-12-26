"""A separate last-sighting probe on the unresolved lip of the stream."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import custody_lane as lane
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import verify_bundle

c, f = lane.c, lane.f
MODES = ("single", "watch", "follow")


def bind(root, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    dest = out / "programs"
    dest.mkdir(exist_ok=True, parents=True)
    codes = {}
    for k, h in load(root / "line", "links").items():
        folder = root / "line" / "programs" / h
        verify_bundle(folder, h)
        files = opened(folder)
        f.change(
            files,
            "adventure/ambush_turns.mjs",
            [
                (
                    "    const ledge=note.extract=[];",
                    """    const ledge=note.extract=[];
    const motion=note.motion=[];
    const movedBody=new Map();
    function observePull(patient,origin,rd){
      if(deal.cuePolicy==='single')return;
      for(const w of activeWolves()){
        const from=pos(w);
        if(movedBody.has(w.id)||dist(from,origin)!==5||!wolfLine(from,origin))continue;
        const receipt={by:w.id,at:frame.now,rd,from,origin,lit:bright(origin),patient};
        movedBody.set(w.id,receipt);motion.push(receipt);
      }
    }""",
                ),
                (
                    "      pc[ids.indexOf(patient)]=[...to,0];",
                    "      observePull(patient,origin,rd);pc[ids.indexOf(patient)]=[...to,0];",
                ),
                (
                    "      const stepTarget=aim;",
                    """      const motionCue=movedBody.get(id);
      if(!aim&&!paid&&motionCue&&!motionCue.tried&&rd<=motionCue.rd+1){
        motionCue.tried=rd;
        if(dist(start,motionCue.origin)===5){
          step(p=>dist(p,motionCue.origin)===0);
          aim=pick(here,5);
          Object.assign(motionCue,{end:here,checked:frame.now,paid,reacquired:aim??null});
        }
      }
      const stepTarget=aim;""",
                ),
                (
                    "if(crew.length!==4||!pack.arrival||up().length!==2)return false;",
                    """const alone=up().length===1&&deal.cuePolicy!=='watch';
      if(crew.length!==4||!pack.arrival||!alone&&up().length!==2)return false;""",
                ),
                (
                    "if(casualties.length!==2||hostiles(id).length",
                    "if(casualties.length!==(alone?3:2)||hostiles(id).length",
                ),
                (
                    "const near=casualties.filter(k=>board.mouth(spot(k)));",
                    """let near=casualties.filter(k=>board.mouth(spot(k)));
      if(alone&&near.length){
        const blocked=casualties.filter(k=>spot(k)[0]===10&&spot(k)[1]===12);
        if(blocked.length)near=blocked;
      }""",
                ),
            ],
        )
        codes[k] = seal(dest, files).name
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "changed cue")
    return codes


def pending(root, k):
    return [
        x
        for x in load(root / "line", k)
        if x["q"]["lanePlan"] == "both" and not c.v.op(x)["stop"]
    ]


def run(root, n):
    out = root / "last"
    codes = bind(root, out)
    for k, code in codes.items():
        group = pending(root, k)
        if group:
            c.launch(
                out,
                k,
                code,
                [dict(x["q"], cuePolicy=mode) for x in group for mode in MODES],
                n,
            )


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
