"""Only the four on-site counterfactuals. Project the entire route after each possible result."""

import sys
from pathlib import Path

from . import legion_draw as groups
from . import legion_stock as gear
from . import roving, roving_alert
from . import soul_journey as journey
from . import soul_site as site
from . import soul_snapshot as start
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

HERE = Path(__file__).parent
PARENT = "c963e1690cfe41c96fad874318fa978f43a0030ddb3034c30df0a27b83bd95a5"


def build(root):
    orig = root / "vault" / PARENT
    if not orig.exists():
        orig = site.build(root)
    require(orig.name == PARENT, "different binding")
    f = opened(orig)
    change(
        f,
        "doomvault.mjs",
        [
            (
                "  const ledger=()=>",
                (HERE / "soul_operation.js.inc").read_text() + "\n  const ledger=()=>",
            ),
            (
                "const player=Object.freeze({listen,",
                "const player=Object.freeze({beginTable,finishTable,listen,",
            ),
        ],
    )
    change(
        f,
        "doomvault_approach.mjs",
        [
            (
                "const herald=column.find(id=>kind(id)==='Dread Warrior');",
                "const heralds=column.filter(id=>kind(id)==='Dread Warrior');",
            ),
            (
                "    if(herald&&contactAt",
                "    const herald=heralds.find(able);\n    if(herald&&contactAt",
            ),
        ],
    )
    p = "doomvault_approach_policy.mjs"
    raw = f[p].decode()
    first = raw.index("  if(!told){\n    const id='wizard'")
    following = raw.index("const disabled=", first)
    tail = raw[first:following]
    tail = tail.replace(
        "      if(!select(p,id,'open-quarter',{door}))",
        """      const prior=get().facts.find(e=>e.subject===door&&e.predicate==='inside-room');
      if(prior?.value==='desk')continue;
      if(!prior&&!select(p,id,'open-quarter',{door}))""",
    )
    f[p] += (
        "\nexport function completeLore(p,clockwise){\n  const options={clockwise},lastCourtHostile=false;\n  const told=p.view('wizard').facts.some(f=>(f.predicate==='reportedClaim'?f.value:f).predicate==='need-disruption');\n"
        + tail
    ).encode()
    return seal(root / "vault", f)


def driver():
    s = site.driver()
    cutoff = s.index(" const receipts=audit.filter(")
    return (
        s[:cutoff]
        .replace("const {reachLaboratory,", "const {completeLore,reachLaboratory,")
        .replace("proposal:{onSite:", "proposal:{test:q.test,onSite:")
        + (HERE / "soul_end.js.inc").read_text()
        + "\n}\n"
        + s[s.index("for(const q of JSON.parse(raw))") :]
    )


def patrol(q):
    occasion = roving_alert.Occasion(
        "party", "g31-g33", 0, "hall", "outpost", 0, 0, True
    )
    roll = roving_alert.draw(occasion, q["level"], q["seed"])
    if roll["kind"] == "thayan" and sum(roving.face(q, n) for n in (2, 3)) in (7, 8):
        k = "wight-detail"
        staff = [{"id": "roaming-Wight-1", "type": "Wight"}] + [
            {"id": f"roaming-Dread-Warrior-{j + 1}", "type": "Dread Warrior"}
            for j in range(roving.face(q, 4))
        ]
    else:
        k, dice = groups.draw(q, occasion)
        staff = groups.column(k, dice)
    return {
        "people": staff,
        "kind": k,
        "rule": "vacant",
        "formation": "standard",
        "tactic": "ending",
    }


def request(q, group, seq, limit=None):
    return gear.refill(
        journey.request(q, "survey")
        | {
            "site": True,
            "willing": True,
            "group": group,
            "limit": limit if limit is not None else (4 if group == "aid" else 1),
            "test": list(seq),
            "detail": patrol(q),
        }
    )


def cases(calls):
    for (level, s), (q, prior) in calls.items():
        size = 3 + int(level == 10)
        for n in range(size):
            yield request(q, "aid", [False] * n + [True])
        for cap in range(size + 1):
            yield request(q, "aid", [False] * cap, cap)
        for group in ("aimed", "rest"):
            for ok in (True, False):
                yield request(q, group, [ok])


def run(root, n, name="finish", pilot=False):
    code = build(root)
    print(code.name, digest(driver()), flush=True)
    rows = list(cases(start.calls()))
    if name == "support":
        rows = [q | {"recovery": "higher"} for q in rows]
    if pilot:
        rows = [q for q in rows if q["test"] == [True] and q["group"] == "aid"]
    site.handoff_door.execute(root, n, code, driver(), name, rows)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]), *sys.argv[3:])
