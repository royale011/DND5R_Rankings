"""Full 2E control for the two pursuit routes, including every earlier interruption."""

import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import handoff_door as door
from . import handoff_guard as guard
from .captive_report import data
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .handoff_report import PUBLIC
from .validation import digest


def subjects():
    # Selection takes place only for analysis, outside the player controller.
    for r in data(PUBLIC / "receipts.csv.gz"):
        if r["name"] != "guards":
            continue
        v = json.loads(r["payload"])
        if v["q"]["tactic"] not in ("chase", "defend-chase"):
            continue
        require(r["stamp"] == digest(v) and r["key"] == digest(v["q"]), "foreign route")
        yield v


def build(root):
    require(not root.resolve().is_relative_to(ROOT.resolve()), "external")
    parent = guard.build(root)
    require(
        parent.name
        == json.loads((PUBLIC / "evidence.json").read_bytes())["programs"]["guards"],
        "parent",
    )
    files = opened(parent)
    change(
        files,
        "doomvault_approach_policy.mjs",
        [
            (
                "function march(p,path,group=party){",
                "function march(p,path,group=party,onArrival=()=>null){",
            ),
            (
                "      const i=path.indexOf(v.visible.at);",
                "      if(v.visible.at===path.at(-1))return onArrival(id,v);\n      const i=path.indexOf(v.visible.at);",
            ),
            (
                "  if(!march(p,['area32','area31'],others.slice(0,3)))",
                """  // A prearranged signal: back a present ally against an active
  // opponent. No exact HP, threshold number, spell budget or future
  // refusal is reported to the cleric and warlock.
  let supported=false;
  function cover(id,v){
    if(supported||process.env.BARGAIN_PLAN!=='team')return null;
    if(!v.visible.people.some(a=>a.id==='wizard'&&a.conscious)||
       !v.visible.enemies.some(a=>a.id==='phaia'&&!a.bloodied&&!a.down))return null;
    const pick=v.attempts.find(d=>['cast-sacred-flame','cast-eldritch-blast'].includes(d.adapterId)&&d.target==='phaia');
    if(!pick)return null;
    supported=true;return pick;
  }
  if(!march(p,['area32','area31'],others.slice(0,3),cover))""",
            ),
            (
                "missiles(v,4)??missiles(v,3)??null:null",
                """missiles(v,4)??missiles(v,3)??missiles(v,2)??missiles(v,1)??missiles(v,5)??
        v.attempts.find(is('cast-fire-bolt',{target:'phaia'}))??null:null""",
            ),
        ],
    )
    return seal(root / "vault", files)


def driver():
    raw = guard.driver()
    require(
        raw.count("process.env.VAULT_POLICY=q.tactic;") == 1
        and raw.count("return {q,start,phases,stop,line,") == 1,
        "wrong driver",
    )
    return raw.replace(
        "process.env.VAULT_POLICY=q.tactic;",
        "process.env.BARGAIN_PLAN=q.plan;process.env.VAULT_POLICY=q.tactic;",
    ).replace(
        "return {q,start,phases,stop,line,",
        """const leverage=r.damage.filter(e=>e.id==='phaia').map(e=>[e.at,e.by,e.before.hp,e.amount,e.after.hp]);
 const terms=r.history.filter(e=>['phaia-assesses','phaia-bargain','phaia-flees'].includes(e.kind)).map(e=>[e.at,e.actor??null,e.kind]);
 return {q,leverage,terms,start,phases,stop,line,""",
    )


def trials():
    for v in subjects():
        for label in ("self", "team"):
            yield v["q"] | {"plan": label}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    door.execute(root, int(sys.argv[2]), build(root), driver(), "parley", trials())
