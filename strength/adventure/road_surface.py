"""Compare ground-level silhouettes to supported and stand-clear endpoints on the same terrain."""

import sys
from pathlib import Path

from . import road_edition as ed
from . import road_trials as trials
from .continuity_edition import opened, seal
from .convoy_edition import change

HERE = Path(__file__).parent
SCRIPT = "surface"


def install(files):
    files["adventure/road_ground.mjs"] = (HERE / "road_ground.mjs").read_bytes()
    change(
        files,
        "adventure/steading_geometry.mjs",
        [
            ("low=k===2?body.xy[2]:", "low=k===2?body.xy[2]+(body.surface??0):"),
            (
                "high=k===2?body.xy[2]+height:",
                "high=k===2?body.xy[2]+(body.surface??0)+height:",
            ),
            ("b.xy[2]+z]))", "b.xy[2]+(b.surface??0)+z]))"),
            ("a.xy[2]+(a.actor?.prone?", "a.xy[2]+(a.surface??0)+(a.actor?.prone?"),
        ],
    )
    change(
        files,
        ed.TURNS,
        [
            (
                "import {readFileSync}",
                "import {surface,stopBefore} from './road_ground.mjs';\nimport {readFileSync}",
            ),
            (
                " const medical=[];",
                """ const contactLog=[],placement=process.env.STEADING_BODY;
 need(['legacy','surface','edge'].includes(placement),'unknown placement');
 const medical=[];""",
            ),
            ("doors,medical,", "doors,medical,contactLog,"),
            (
                "   if(hard.length||spent+cost>budget+EPS)break;",
                """   if(hard.length||spent+cost>budget+EPS)break;
   if(placement==='edge'&&!forced&&r.pc!==undefined&&r.area==='outside'&&
       !edge&&!continuation.length&&c.some(b=>b.actor.dead)&&
       stopBefore(r,to,q,c.filter(b=>b.actor.dead&&visible(r,b)),clock(),contactLog))break;""",
            ),
            (
                "  if(feet){if(area",
                """  if(feet)surface(r,bodies(),placement,contactLog,clock());
  if(feet){if(area""",
            ),
            (
                "  note({action:'damage',id:r.id",
                """  if(a.hp===0 && before.hp>0 && (r.kind==='Hill Giant'||r.pc!==undefined)){
    contactLog.push({kind:'drop',at:clock(),id:r.id,xy:r.xy.slice(),z:r.surface??0,on:r.restingOn??null,dead:a.dead,
       by:cause,seen:witnesses.map(z=>z.id)});
  }
  note({action:'damage',id:r.id""",
            ),
        ],
    )


def build(root, base):
    files = opened(base)
    install(files)
    return seal(root / "units", files)


def subjects():
    for old in trials.originals():
        q = old["q"]
        if q["seed"] not in (27122304, 28122304):
            continue
        for model in (
            ["legacy", "surface", "edge"]
            if not old["summary"]["receipt"]
            else ["surface"]
        ):
            yield trials.fresh(q, "briefed" if "map" in q else "unknown") | {
                "terrain": model
            }


if __name__ == "__main__":
    root = Path(sys.argv[1])
    code = build(root, ed.program(root, ed.source(root)))
    trials.execute(
        root,
        int(sys.argv[2]),
        code,
        SCRIPT,
        "surface",
        sorted(
            subjects(),
            key=lambda s: s["terrain"] == "surface" and s["q"]["window"] == "split",
        ),
    )
