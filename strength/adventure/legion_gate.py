"""Bounded recovery after an observed failure. Only change the actual gate window."""

import json
import sys
from pathlib import Path

from . import handoff_door, roving
from . import legion_cure as medic
from . import legion_field as field
from . import legion_results as prior
from . import legion_stock as stock
from .captive_report import data
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

HERE = Path(__file__).parent
MODES = ("retry", "relay", "higher")


def driver():
    old = medic.driver()
    before = "function gateWork(p,name,kind,record){"
    support = "phase.support=!!select(p,C,'cast-dispel-magic',{target:name,route:'slot',rank:3});"
    last = " if(id===A&&carries(p.view(A),key)){"
    require(all(old.count(k) == 1 for k in (before, support, last)), "different gate")
    return (
        old.replace(before, "let rescue;\n" + before)
        .replace("function trial(q){", "function trial(q){\n rescue=q.recovery;")
        .replace(
            support,
            """if(rescue!=='higher'){"""
            + support
            + """}
    else{
      let chosen=null;
      p.turn(C,v=>{
        if(chosen)return null;
        chosen=v.attempts.filter(d=>d.adapterId==='cast-dispel-magic'&&d.target===name&&d.route==='slot')
          .sort((x,y)=>x.rank-y.rank)[0]??null;
        return chosen;
      });
      phase.support=!!chosen;
    }""",
        )
        .replace(last, (HERE / "legion_gate.js.inc").read_text() + last)
    )


def variants(x):
    # Gate costs, knowledge and results are preserved by the checked parent.
    reconsider = any(p["stop"] == "reassess" for p in x["v"]["phases"])
    off = any(not p.get("support") for p in x["v"]["phases"])
    if reconsider:
        yield "retry"
    if x["v"]["phases"][0]["stop"] == "reassess":
        yield "relay"
    if off or reconsider:
        yield "higher"


def conditions(folder):
    import lzma

    with lzma.open(folder / prior.TAPE) as f:
        records = {stamp: x for tag, stamp, x in map(json.loads, f)}
    b = roving.sources()
    visits = {
        k[:3]: q
        for k, e, _, _, q in field.parent.draw.cases(b)
        if e and k[-1] == "standard"
    }
    for r in data(folder / "paired.csv.gz"):
        if (
            r["formation"] != "standard"
            or r["strategy"] != "care-end"
            or r["entered"] != "1"
        ):
            continue
        k = r["garrison"], int(r["level"]), int(r["seed"])
        v = records[r["origin"]]
        item = {"garrison": k[0], "v": v, "line": r}
        q = stock.refill(field.adapt(visits[k], "ending"))
        yield k, q, item


def cases(folder):
    for k, q, item in conditions(folder):
        for choice in variants(item):
            yield q | {"recovery": choice}


def build(root):
    code = medic.build(root)
    require(code.name == prior.PROGRAMS["cure"][0], "wrong return")
    f = opened(code)
    # The same paid written-fact transfer as court_alternate.files_at.
    # Its sealed ancestors deliberately remain reproducible.
    change(
        f,
        "doomvault.mjs",
        [
            (
                "const facts=o.facts.filter(f=>['reportedClaim','black-gate-nature',",
                "const facts=o.facts.filter(f=>['reportedClaim','need-disruption','black-gate-nature',",
            )
        ],
    )
    return seal(root / "vault", f)


def run(root, n, folder):
    code = build(root)
    print(code.name, digest(driver()), flush=True)
    handoff_door.execute(root, n, code, driver(), "reconsider", cases(folder))


if __name__ == "__main__":
    run(
        Path(sys.argv[1]),
        int(sys.argv[2]),
        Path(sys.argv[3]) if len(sys.argv) > 3 else prior.PUBLIC,
    )
