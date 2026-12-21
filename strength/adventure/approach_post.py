"""H1/H2 boundary: actual opening shots, no fabricated later moves or grade."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import approach_runs as main
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

HERE = Path(__file__).parent
I = main.I
ARMS = ("camp", "wade", "scout", "camp-bow", "camp-cover", "camp-hidden")
N = 16


def build(work, parent):
    files = opened(parent)
    day = main.ed.ed.DAY
    main.ed.change(
        files,
        day,
        [
            (
                "perimeter({post:false,quietLook:true})",
                "perimeter({post:true,noise:deal.posture.startsWith('camp'),cross:deal.posture.startsWith('camp')?'none':deal.posture})",
            ),
            (
                "safeMeeting:true,canHelp:",
                "underAttack:look.sight.event==='bows',intercepted:['contact','initiative'].includes(look.sight.event),safeMeeting:false,canHelp:",
            ),
            (
                "    need(['meet','intervene'].includes(decision),'unresolved entrance');",
                "    need(decision==='contact','expected guard contact');",
            ),
            (
                "    return decision;\n  }\n  function meet(){",
                """    need(s.startNative({zone:'threshold',npcOperationId:'h2'}),'post refused');
    while(s.nativeActive)wait(s.now+1);
    return decision;
  }
  function meet(){""",
            ),
            (
                "    if(p.checkMouth()==='meet'){",
                "    if(p.checkMouth()==='contact')return stop('response');\n    {",
            ),
            ("当地人已清通 H1–H5。", "H1 与 H2 恢复原作岗哨，本次只到先行队第一个回合。"),
        ],
    )
    main.ed.change(
        files,
        "adventure/battle_clock.mjs",
        [
            (
                "if(driver)must(npc&&['h6','h7','h8'].includes(zone)&&",
                "if(driver)must(npc&&npcOperationId==='h2'&&zone==='threshold'&&",
            )
        ],
    )
    main.ed.change(
        files,
        "adventure/ambush_turns.mjs",
        [
            (
                "  function open(which,zone,now,positions){",
                (HERE / "approach_watch.js.inc").read_text()
                + "  function open(which,zone,now,positions){\n    if(which==='h2')return watch(which,zone,now,positions);",
            ),
            ("actors:[...all.map(r=>r.actor)", "actors:[...sentries.map(r=>r.actor),...all.map(r=>r.actor)"),
        ],
    )
    files[main.ed.ed.CASE] = (HERE / "approach_open.mjs").read_bytes()
    return seal(work, files)


def programs(root, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external only")
    directory = out / "programs"
    directory.mkdir(parents=True, exist_ok=True)
    versions = {k: build(directory, root / "programs" / v).name for k, v in load(root, "links").items()}
    if (out / "links.gz").exists():
        require(versions == load(out, "links"), "wrong watch version")
    else:
        record(out, "links", versions)
    return versions


def queries(side, arm, n=N):
    require(arm in ARMS and 1 <= n <= N, "unbound watch")
    return [
        dict(q, posture=arm)
        for src, blocks in I.BLOCKS.items()
        for q in main.questions(src, side, "assemble")
        if any(0 <= q["seed"] - b < n for b in blocks)
    ]


def run(root, out, workers, n, arms):
    require(1 <= workers <= 16, "physical only")
    codes = programs(root, out)
    for arm in arms or ARMS:
        for side in I.SIDES:
            qs = queries(side, arm, n)
            tag = arm + "-" + side
            if not (out / (tag + ".gz")).exists():
                rows = I.j.stage.ed.ed.grid.play(out, codes, qs, side, workers)
                record(out, tag, rows)
            rows = load(out, tag)
            require([x["q"] for x in rows] == qs, "incomplete watch")
            print(tag, len(rows), sum(bool(x["contact"]["shots"]) for x in rows), digest(rows), flush=True)
    for code in codes.values():
        verify_bundle(out / "programs" / code, code)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5:])
