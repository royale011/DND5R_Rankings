"""Repeat H2 exit with item custody and an optional staffed relay."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import duty_move as moves
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import verify_bundle

f = moves.f


def patch(files):
    f.change(
        files,
        "adventure/duty_pairs.mjs",
        [
            ("partners({crew,grid})", "partners({crew,grid,extra=[]})"),
            (".map(v=>v[1]);", ".map(v=>v[1]).concat(extra);"),
        ],
    )
    f.change(
        files,
        "adventure/ambush_turns.mjs",
        [
            (
                "    pickups:(id,zone)=>",
                """    looseAt(id,point){
      return [...dropped].filter(([name,t])=>t.owner===id&&t.zone==='threshold'&&position(name)?.at==='threshold'&&
          position(name).holder===null&&t.point[0]===point[0]&&t.point[1]===point[1]).map(([name])=>name);
    },
    pickups:(id,zone)=>""",
            )
        ],
    )
    f.change(
        files,
        "adventure/ambush.mjs",
        [
            (
                "  function movePatients(){",
                (moves.visit.HERE / "duty_relay.js.inc").read_text() + "  function movePatients(){",
            ),
            ("ordered:s.now,pairs:[],ready:false", "ordered:s.now,pairs:[],equipment:[],ready:false"),
            (
                "    if(!plan)return false;\n    function act(id,action){",
                "    if(!plan)return relayCarry(crew);\n    function act(id,action){",
            ),
            (
                "      evacuation.next=p;act(p.by,'take-companion');",
                "      preparePatient(p);evacuation.next=p;act(p.by,'take-companion');",
            ),
            ("checkMouth,movePatients,meet", "checkMouth,movePatients,finishCarry,meet"),
            (
                "    if(status==='stop')return stop('response');\n    if(!recoverParty())return;",
                "    if(status==='stop')return stop('response');\n    if(!recoverParty())return;\n    p.finishCarry();",
            ),
        ],
    )


def binding(source, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    root = out / "programs"
    root.mkdir(exist_ok=True, parents=True)
    codes = {}
    for key, code in load(source, "links").items():
        parent = source / "programs" / code
        verify_bundle(parent, code)
        files = opened(parent)
        patch(files)
        codes[key] = seal(root, files).name
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "changed assistance")
    return codes


def run(home, root, n):
    require(1 <= n <= 16, "physical")
    dest = root / "relay"
    codes = binding(root / "care", dest)
    for tag, s, l, kind, key, mode, source in moves.tasks(home):
        qs = [dict(x["q"], duty=mode) for x in source]
        folder = dest / "programs" / codes[key]
        verify_bundle(folder, codes[key])
        if not (dest / (tag + ".gz")).exists():
            record(dest, tag, f.engine.run_block(folder, qs, n) if qs else [])
        data = load(dest, tag)
        require([x["q"] for x in data] == qs, "missing crew")
        if data:
            print(
                tag,
                len(data),
                sum(bool(x.get("retiring", {}).get("moves")) for x in data),
                sum("open" in x for x in data),
                flush=True,
            )


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
