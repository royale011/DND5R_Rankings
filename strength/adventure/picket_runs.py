"""Rebuild from the verified H2 first round with no new initiative or rest."""

import sys
from collections import Counter
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import approach_first as first
from . import approach_response as old
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

I = old.I
HERE = Path(__file__).parent
CASES = ("scout", "wade", "camp")
STYLES = (
    "routine",
    "stand",
    "none",
    "press",
    "withdraw",
    "commit",
    "chief",
    "chiefStand",
    "chiefPress",
    "chiefNone",
    "straight",
    "clear",
    "shield",
    "brush",
    "deep",
    "long",
    "brief",
)


def build(work, path):
    files = opened(path)
    for k in ("picket_board.mjs", "picket_policy.mjs"):
        files["adventure/" + k] = (HERE / k).read_bytes()
    assembly = I.trial.ed
    patch = (
        (HERE / "picket_foes.js.inc").read_text()
        + (HERE / "picket_party.js.inc").read_text()
        + (HERE / "picket_resolution.js.inc").read_text()
    )
    assembly.change(
        files,
        "adventure/ambush_turns.mjs",
        [
            (
                "import {settings,",
                "import * as board from './picket_board.mjs';\nimport * as decision from './picket_policy.mjs';\nimport {settings,",
            ),
            (
                "    function respond(_,i){",
                patch
                + "    function respond(_,i){\n      if(frame.boundary.round>1||style==='straight')return second(i,frame.boundary.round);",
            ),
            (
                "    function shoot(_,e,rd){",
                "    function shoot(_,e,rd){\n      if(rd>1||style==='straight')return enemyStep(sentries[foes.indexOf(e)],rd);",
            ),
            ("foes,options:{rounds:1,reach:30}", "foes,options:{rounds:limit,reach:30}"),
            (
                "sceneSafe:()=>false,\n      finished:()=>false",
                "sceneSafe:()=>false,\n      finished:()=>!!note.stop",
            ),
            (
                "          if(boundary.index===0)shieldOn=false;\n          if(boundary.index<4&&observedPost.first",
                """          if(boundary.index===0)shieldOn=false;
          defending.delete(who);
          for(const r of sentries)if(r.speedUntil===boundary.index)r.speedUntil=null;
          if(boundary.index<4&&observedPost.first""",
            ),
            (
                "        observedPost.kits=stock.kit;",
                """        observedPost.kits=stock.kit;
        assess();
        note.end=orders();""",
            ),
        ],
    )
    return seal(work, files)


def versions(home, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external work")
    root = out / "programs"
    root.mkdir(exist_ok=True, parents=True)
    p = load(home, "links")
    require(first.public()["programs"] == p, "not the verified encounter")
    codes = {k: build(root, home / "programs" / v).name for k, v in p.items()}
    if (out / "links.gz").exists():
        require(codes == load(out, "links"), "changed policy")
    else:
        record(out, "links", codes)
    return codes


def queries(side, case, style, n=old.post.N):
    require(style in STYLES and case in CASES, "unsupported case")
    return [
        dict(q, response="aid", picket=style, hook="deep" if style == "deep" else "far")
        for q in old.post.queries(side, case, n)
    ]


def run(home, out, workers, n, arms):
    require(1 <= workers <= 16 and 1 <= n <= old.post.N, "unsupported sample")
    codes = versions(home, out)
    for style, case, side in product(arms or STYLES, CASES, I.SIDES):
        qs = queries(side, case, style, n)
        key = f"{style}-{case}-{side}"
        if not (out / (key + ".gz")).exists():
            data = I.j.stage.ed.ed.grid.play(out, codes, qs, side, workers)
            record(out, key, data)
        rows = load(out, key)
        require([x["q"] for x in rows] == qs, "partial batch")
        print(
            key, len(qs), Counter(v["contact"]["operation"]["stop"] for v in rows), digest(rows), flush=True
        )
    for v in codes.values():
        verify_bundle(out / "programs" / v, v)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5:])
