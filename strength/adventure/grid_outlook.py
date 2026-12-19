"""4E at level 18, only the conversation and mapped floor at the threshold."""

import argparse
import json
import subprocess
from pathlib import Path

from . import outlook_edition
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .grid_policy import MODES
from .live_pilot import HERE, ROOT
from .validation import verify_bundle


def build(work, base, mode):
    require(
        mode in MODES and not work.resolve().is_relative_to(ROOT),
        "external child required",
    )
    files = {k: (base / k).read_bytes() for k in verify_bundle(base, base.name)}
    files["adventure/grid_geometry.mjs"] = (HERE / "grid_geometry.mjs").read_bytes()
    target = "adventure/outlook_geometry.mjs"
    install(
        files,
        target,
        [
            (
                "export const distance=(a,b)=>5*Math.hypot(a[0]-b[0],a[1]-b[1]);",
                """import {grid} from './grid_geometry.mjs';
const rule=grid('"""
                + mode
                + """');
const cell=([x,y])=>[5*x,5*y,0];
export const distance=(a,b)=>rule.distance(cell(a),cell(b));
export const cost=(a,b,carry)=>rule.cost(cell(a),cell(b),carry);""",
            ),
            (
                "export const neighbors=p=>[[1,0],[-1,0],[0,1],[0,-1]].map(([x,y])=>[p[0]+x,p[1]+y]);",
                """export const neighbors=(p,z)=>[[1,0],[-1,0],[0,1],[0,-1],[1,1],[1,-1],[-1,1],[-1,-1]]
  .map(([x,y])=>[p[0]+x,p[1]+y])
  .filter(to=>bound(z,to)&&rule.walk([cell(p),cell(to)],{blocked:([x,y])=>!bound(z,[x/5,y/5])}));""",
            ),
        ],
    )
    install(
        files,
        "adventure/outlook_policy.mjs",
        [
            (
                "export function nextOutlookAction",
                "import {distance} from './outlook_geometry.mjs';\nexport function nextOutlookAction",
            ),
            (
                "Math.hypot(...here.position.cell.map((v,i)=>v-here.Malaina.cell[i]))<=2",
                "distance(here.position.cell,here.Malaina.cell)<=10",
            ),
            (
                "const dist=p=>Math.abs(p[0]-here.doorFace[0])+Math.abs(p[1]-here.doorFace[1]);",
                "const dist=p=>distance(p,here.doorFace);",
            ),
            (
                "view.legalSteps.find(p=>dist(p)<dist(here.position.cell))",
                "[...view.legalSteps].sort((a,b)=>dist(a)-dist(b)).find(p=>dist(p)<dist(here.position.cell))",
            ),
        ],
    )
    install(
        files,
        "adventure/outlook.mjs",
        [
            ("starts,distance,same", "starts,distance,cost,same"),
            (
                "const secondsForStep=id=>",
                """const walking=new Map();
  const phase=id=>{const r=walking.get(id);return r&&clock()-r.at<6?r.carry:0;};
  const secondsForStep=(id,feet)=>""",
            ),
            ("Math.ceil(6*5/v)", "Math.ceil(6*feet/v)"),
            ("need(neighbors(p).some", "need(neighbors(p,z).some"),
            ("[]:neighbors(p).filter", "[]:neighbors(p,z).filter"),
            (
                "return plan(secondsForStep(id),{z:z2,to,onInterrupt:true});",
                """const price=op==='step'?cost(p,to,phase(id)):{feet:5,carry:phase(id)};
      return plan(secondsForStep(id,price.feet),{z:z2,to,carry:price.carry,onInterrupt:true});""",
            ),
            (
                "moving.delete(id);if(phase==='interrupt')return;",
                "moving.delete(id);if(phase==='interrupt')return;walking.set(id,{at:clock(),carry:p.carry});",
            ),
        ],
    )
    for k in outlook_edition.FILES[:3]:
        require(b"Math.hypot" not in files["adventure/" + k], "inconsistent floor")
    return seal(work, files)


def run(work, base=None):
    require(not work.resolve().is_relative_to(ROOT), "external directory required")
    if base is None:
        base = outlook_edition.build(work)
    children = [build(work, base, m) for m in MODES]
    batch = [base, *children]
    rows = json.loads(
        subprocess.check_output(
            [
                "node",
                "--v8-pool-size=1",
                str(HERE / "grid_outlook.mjs"),
                *map(str, batch),
            ],
            timeout=60,
        )
    )
    for path in batch:
        verify_bundle(path, path.name)
    return {"editions": [x.name for x in batch], "rows": rows, "rankEligible": False}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    print(json.dumps(run(p.parse_args().work), sort_keys=True))
