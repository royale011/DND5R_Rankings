"""Aid consumes the action, not any unspent movement in the chosen approach."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import raiders_duty as trial
from . import raiders_wake as clock
from . import raiders_walk as walk
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change

PLANS = ("pass/same", "chase/same", "pass/line")


def patch(parent, root):
    files = opened(parent)
    move = "if(able(a)&&choice.goal&&!gaps.size)move(pc,choice.approach??choice.goal,budget,{desired:choice.desiredRange??0,disengage:choice.main==='Disengage'});"
    require(move in files[trial.FILE].decode(), "changed normal approach")
    change(
        files,
        trial.FILE,
        [
            (
                "if(r.kind==='Orog' && !r.retreatReceived && !frame.paid && way.length>=2",
                "if(process.env.RAID_PATH==='line' && r.kind==='Orog' && !r.retreatReceived && !frame.paid && way.length>=2",
            ),
            (
                "  if(tryAid(pc,v,choice))return true;",
                """  if(tryAid(pc,v,choice)){
    const prior=pc.xy.slice();
    need(frame.paid && !choice.bonus && choice.main!=='Disengage','incompatible support action');
    const cursor=history.length;
    """
                + move
                + """
    afterAid.push({at:frame.now,rd:frame.boundary.round,seat:frame.boundary.index,
       before:prior,after:pc.xy.slice(),budget,choice,start:cursor,payment:history.slice(cursor)
            .filter(t=>t.id===pc.id&&t.action==='movement-budget')});
    return true;
  }""",
            ),
            (
                "const unitRolls=[],shifts=[];",
                "const unitRolls=[],shifts=[],afterAid=[];",
            ),
            ("shifts:()=>shifts,", "afterAid:()=>afterAid,shifts:()=>shifts,"),
        ],
    )
    (root / "programs").mkdir(exist_ok=True, parents=True)
    return seal(root / "programs", files)


def driver():
    return (
        clock.observer()
        .replace(
            "  process.env.STREET_AREA=arts==='both'?'same':arts;",
            "  process.env.RAID_PATH=arts;\n  process.env.STREET_AREA='same';",
        )
        .replace(
            "    unitRolls:h.referee.registry.unitRolls(),",
            "    afterAid:h.referee.registry.afterAid(),shifts:h.referee.registry.shifts(),unitRolls:h.referee.registry.unitRolls(),",
        )
    )


def cases(source, base, root):
    require(not root.resolve().is_relative_to(ROOT.resolve()), "external")
    root.mkdir(parents=True, exist_ok=True)
    watch = root / "raid.mjs"
    if not watch.exists():
        watch.write_text(driver())
    require(watch.read_text() == driver(), "modified approach")
    build = {}
    for q, program, parent, old in walk.cases(source, base, root.parent / "s3"):
        if program not in build:
            build[program] = patch(program, root)
        new = build[program]
        yield q, new, (parent, old), root / "results" / new.name / old.name


def jobs(source, base, root):
    for q, folder, prev, where in cases(source, base, root):
        if not q["control"]:
            yield q, folder, prev, where


def receipts(q, x, earlier):
    aid = [t for t in x["events"] if t["action"] == "Aid"]
    before = [t for t in earlier["events"] if t["action"] == "Aid"]
    require(aid == before and len(aid) <= 1, "different prior Aid")
    if q["control"]:
        require(
            not aid
            and not x["begin"]["prepared"][1]
            and not x["begin"]["team"][1][7]
            and x["begin"]["team"][1][1] == "Ref"
            and x is earlier,
            "unproved reference reuse",
        )
        return []
    followed = x["afterAid"]
    require(len(followed) == len(aid), "missed approach")
    if not aid:
        require(x["tape"] == earlier["tape"], "not an Aid opportunity")
        return []
    m = followed[0]
    t = aid[0]
    require(
        m["seat"] == 1
        and m["rd"] == t["round"]
        and m["at"] == t["at"]
        and m["before"] == t["changes"][0][1:3]
        and 0 <= m["budget"] <= 30,
        "not this turn",
    )
    for key in ("attacks", "travel", "ledger"):
        require(
            [e for e in earlier[key] if e[0] < m["start"]]
            == [e for e in x[key] if e[0] < m["start"]],
            "changed before movement",
        )
    turns = [
        z
        for z in x["turnLedger"][-1]["turns"]
        if z["rd"] == m["rd"] and z["phase"] == "turn" and z["seat"] == 1
    ]
    require(
        len(turns) == 1
        and turns[0]["actions"] == [["cleric", "Aid"]]
        and turns[0]["spells"] == [["cleric", "Aid", t["rank"]]],
        "illicit second action",
    )
    require(len(m["payment"]) <= 1, "repeated move")
    if m["payment"]:
        step = m["payment"][0]
        require(
            step["from"] == m["before"]
            and step["to"] == m["after"]
            and not step["disengage"]
            and step["cost"] == sum(step["stepCosts"]) <= m["budget"] == step["budget"],
            "unpaid advance",
        )
    else:
        require(m["before"] == m["after"], "no movement record")
    return followed


if __name__ == "__main__":
    trial.run(
        *map(Path, sys.argv[1:4]),
        int(sys.argv[4]),
        int(sys.argv[5]) if len(sys.argv) > 5 else 0,
        PLANS,
        jobs,
    )
