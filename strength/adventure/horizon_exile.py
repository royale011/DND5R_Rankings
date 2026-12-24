"""One same-place control spell, with independent spell denial and resource branches."""

import sys
from pathlib import Path

from . import horizon_ward as base
from . import rejoin
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

HERE = Path(__file__).parent
PARENT = "c936edd754a98909e75b2e3fecc4ae3e29eb401157a4493155eed239ba9222f7"


def build(root):
    p = root / "vault" / PARENT
    if not p.exists():
        p = base.build(root)
    require(p.name == PARENT, "protections changed")
    f = opened(p)
    spell = read("spells/spells-xphb.json", "/spell/26")
    require(
        spell["name"] == "Banishment" and spell["duration"][0]["concentration"],
        "wrong action",
    )
    f["exile.json"] = encode(spell)
    change(
        f,
        "doomvault.mjs",
        [
            (
                "h.id==='cleric'&&a.con==='Spirit Guardians'",
                "h.id==='cleric'&&['Spirit Guardians','Banishment'].includes(a.con)",
            ),
            (
                "        else if(a.hp>0)a.hit(h.amount,dice);",
                """        else if(a.hp>0&&a.con==='Banishment'&&h.amount>0)full.exileFocus(a,h.amount,h.by);
        else if(a.hp>0)a.hit(h.amount,dice);""",
            ),
        ],
    )
    s = "doomvault_approach.mjs"
    here = "  function install({adapters,ordinary,mutation,yes}){"
    change(
        f,
        s,
        [
            (
                here,
                (HERE / "horizon_exile.js.inc").read_text()
                + "\n"
                + here
                + "\n    installExile(adapters,mutation,yes);",
            ),
            ("withstand,checkFocus,", "withstand,checkFocus,exileFocus,"),
            (
                "    for(const id of fireEntry)",
                "    endExile();\n    for(const id of fireEntry)",
            ),
            ("      nextPatrol();", "      tickExile();\n      nextPatrol();"),
            (
                "          if(field&&prior!=='33'",
                "          endExile();\n          if(field&&prior!=='33'",
            ),
            (
                "if(!body('troll35').dead&&(intruders.some",
                "if(!sent&&!body('troll35').dead&&(intruders.some",
            ),
        ],
    )
    m = "doomvault_approach_policy.mjs"
    change(
        f,
        m,
        [
            (
                "      if(id==='cleric'&&v.visible.returning){",
                """      if(id==='cleric'&&v.visible.area==='35'){
        const control=a.find(is('cast-banishment'));
        if(control)return control;
      }
      if(id==='cleric'&&v.visible.returning){""",
            )
        ],
    )
    return seal(root / "vault", f)


def driver():
    return (
        base.driver()
        .replace("proposal:{skipRise:", "proposal:{exile:q.exile,skipRise:")
        .replace(
            " return {q,wards,",
            """ const banish=r.history.filter(e=>e.kind.startsWith('exile-'));
 const giantKey=r.keys.find(g=>g.id==='key-troll').position;
 return {q,banish,giantKey,wards,""",
        )
    )


def cases(records, modes=("local", "blocked")):
    for mode in modes:
        for q in base.cases(records, ["keep"]):
            if mode == "blocked" and q["seed"] % 4:
                continue
            yield q | {"arm": "banish-" + mode, "exile": mode}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    code = build(root)
    print(code.name, digest(driver()), flush=True)
    jobs = list(cases(rejoin.frozen()))
    rejoin.execute(root, int(sys.argv[2]), code, driver(), "exile", jobs)
