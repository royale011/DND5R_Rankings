"""Return to a cleared zone. Conditional patrols share the original party, clock and guards."""

import json
import sys
from pathlib import Path

from . import court_patrol, court_report, handoff_door
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

HERE = Path(__file__).parent
PARENT = court_report.PROGRAMS["watch"]
BOOK = "adventure/adventure-tftyp-dit.json"
ZONE = "/adventureData/0/data/1/entries"


def inputs():
    return {
        suffix: read(BOOK, ZONE + suffix)
        for suffix in (
            "/5/entries/6/entries/3",
            "/5/entries/6/entries/4",
            "/5/entries/7",
            "/9/entries/6",
        )
    }


def files_at(parent):
    require(parent.name == PARENT, "2E guards")
    files = opened(parent)
    files["roving.json"] = encode(inputs())
    f = "doomvault_approach.mjs"
    change(
        files,
        f,
        [
            (
                "  const plan=w.proposal.dispatch;",
                (HERE / "roving.js.inc").read_text()
                + "  const plan=w.proposal.dispatch;",
            ),
            (
                "    for(const k of keys)held.get",
                """    for(const id of column){
      spawn(id,patrolSpec.type,'bend34');
      hostile.get(id).ready=false;
    }
    addKey('wandering-key',column[0],[A],'area33');
    for(const k of keys)held.get""",
            ),
            (
                "    registerRelief(npcAction,yes);",
                "    movement(npcAction,yes);\n    registerRelief(npcAction,yes);",
            ),
            ("      nextPatrol();", "      nextPatrol();\n      closeDistance();"),
            (
                "  function crossed(id,route){",
                "  function crossed(id,route){\n    postReturn(id,route);",
            ),
            (
                "  function view(id){return {",
                """  function view(id){return {
    hearsMovement:advanceAt!==null&&area(id)==='33'&&able(id),""",
            ),
            (
                "profile==='Wight'?Math.floor",
                "profile==='Wight'&&start!=='bend34'?Math.floor",
            ),
            ("r?.profile==='Wight'?2:0", "r?.profile==='Wight'&&r.home!=='bend34'?2:0"),
            (
                "  function weapon(id,target){",
                """  function weapon(id,target){
    if(column.includes(id)&&patrolSpec.type==='Wight')return longbow;""",
            ),
            (
                "  const rangedProfile=id=>attacks",
                """  const longbow=[4,dicePart(1,8,2),150,600,2];
  const rangedProfile=id=>column.includes(id)&&patrolSpec.type==='Wight'?longbow:attacks""",
            ),
            (
                "&&dist(id,g)<=5&&(remaining.get(g)",
                "&&dist(id,g)<=(column.includes(id)&&patrolSpec.type==='Wight'?600:5)&&(remaining.get(g)",
            ),
            (
                "const damage=roll.hit?lane('shortbow'",
                "const rawShot=roll.hit?lane('shortbow'",
            ),
            (
                "      const hits=damage?[hit(target,damage,'piercing'",
                """      const damage=column.includes(target)&&patrolSpec.type==='Wight'?Math.floor(rawShot/2):rawShot;
      const hits=damage?[hit(target,damage,'piercing'""",
            ),
            (
                "advantage,ambush,damage},[roll]",
                "advantage,ambush,damage,rawShot},[roll]",
            ),
        ],
    )
    change(
        files,
        "doomvault.mjs",
        [
            (
                "bindApproach({proposal,pickup:",
                "bindApproach({proposal,book:()=>bookAlert,pickup:",
            )
        ],
    )
    return files


def build(root):
    parent = root / "vault" / PARENT
    if not parent.exists():
        parent = court_patrol.build(root)
    return seal(root / "vault", files_at(parent))


def driver():
    code = court_patrol.driver()
    before = "return {q,patrol,duty,shiftEnd,"
    require(code.count(before) == 1 and code.count("proposal:{lag:") == 1, "driver")
    return code.replace("proposal:{lag:", "proposal:{detail:q.detail,lag:").replace(
        before,
        """const boundary=r.history.filter(e=>['return-check','footsteps','patrol-enters'].includes(e.kind));
 const arrows=r.history.filter(e=>e.kind==='shoot'&&e.target.startsWith('roaming-')).map(e=>[e.at,e.target,e.rawShot,e.damage,e.ammo]);
 const visitors=r.positions.filter(e=>e.id.startsWith('roaming-'));
 const extraKey=r.keys.find(e=>e.id==='wandering-key');
 const orders=audit.filter(e=>e.type==='completion'&&e.actorId?.startsWith('roaming-')).map(e=>[e.at,e.actorId,e.adapterId,e.channel,e.declaration?.to??e.declaration?.target??null]);
 return {q,boundary,arrows,visitors,extraKey,orders,patrol,duty,shiftEnd,""",
    )


def first(v):
    return next(
        (r for r in v["receipts"] if r[2] == "cross-black" and r[5] == "g31"), None
    )


def sources():
    rows = {}
    late = {}
    for entry in court_report.data(court_report.PUBLIC / "replays.csv.gz"):
        if entry["group"] not in ("inquiry", "watch"):
            continue
        v = json.loads(entry["payload"])
        q = v["q"]
        if (
            q["tactic"] != "defend-chase"
            or q["policy"] != "assured"
            or q["source"] != "d9"
        ):
            continue
        require(
            entry["key"] == digest(q) and entry["stamp"] == digest(v), "corrupt source"
        )
        k = q["level"], q["seed"]
        if entry["group"] == "inquiry":
            for mode in ["post", "entrance"]:
                rows[mode, *k] = v
        elif q["dispatch"] != "court":
            late[q["dispatch"], *k] = v
    require(
        len(rows) == 256 and len(late) == 42 and all(k in rows for k in late),
        "wrong book cohort",
    )
    return rows | late


def face(q, index):
    return (
        int(
            digest(["2E/roam/v1", q["level"], q["seed"], "party", "g31-g33", 1, index])[
                :8
            ],
            16,
        )
        % 4
        + 1
    )


def option(v, mode, kind="file", rule="once"):
    q = v["q"]
    require(kind in ("file", "single") and rule in ("once", "vacant"), "unknown patrol")
    spec = dict(rule=rule, type="Wight", count=1)
    if kind == "file":
        spec.update(
            type="Gnoll" if face(q, 2) in (1, 2) else "Orc",
            count=face(q, 4) + face(q, 5),
        )
    return q | dict(lag=3600, dispatch=mode, detail=spec)


def cases(rows):
    for (mode, level, seed), v in sorted(rows.items()):
        if not first(v):
            continue
        # Same opening, dispatch cannot act before the loss timer has expired.
        if mode == "entrance" and "lag" not in v["q"]:
            continue
        for kind in ["file", "single"]:
            yield option(v, mode, kind)
        if mode == "entrance":
            yield option(v, mode, "file", "vacant")


def run(root, n):
    code = build(root)
    print(code.name, flush=True)
    handoff_door.execute(root, n, code, driver(), "roving", cases(sources()))


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
