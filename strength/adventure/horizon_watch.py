"""Recheck overtly exhausted stock and genuine end-of-turn hazards on both grids."""

import json
import sys
from pathlib import Path

from . import burden_sheets as gear
from . import horizon_tail as prior
from . import rejoin
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

PARENT = "36eb83ccd25d8de8f7a9635b2ef5507d7114a4795e8f50d51c5c923daaca153b"


def kit(level):
    a = read("items-base.json", "/baseitem/7")
    b = read("items.json", "/item/1786")
    r = gear.kit("Rogue", level)
    require(
        [a["name"], b["name"]] == ["Arrows (20)", "Quiver"]
        and all(t["source"] == "XPHB" for t in (a, b))
        and r["coins"] >= 2
        and r["strength"] == 8
        and r["load100"] + 200 <= r["normal100"],
        "no spare quiver",
    )
    require(
        a["value"] + b["value"] == 200 and a["weight"] + b["weight"] == 2, "wrong stock"
    )
    # Debit from personal coins; the unissued pool is not an extra shop.
    return {
        "level": level,
        "paidCp": 200,
        "gp": r["coins"] - 2,
        "load100": r["load100"] + 200 - 4,
        "limit100": r["normal100"],
        "initial": 20,
        "spare": 20,
    }


def build(root):
    p = root / "vault" / PARENT
    if not p.exists():
        p = prior.build(root)
    require(p.name == PARENT, "unknown later task")
    f = opened(p)
    f["spare.json"] = encode([kit(9), kit(10)])
    change(
        f,
        "doomvault_approach.mjs",
        [
            ("  let ammo=20,", "  let ammo=w.proposal.spare?40:20,"),
            (
                "session().position('arrows').holder===id&&ammo>0;",
                """session().position('arrows').holder===id&&ammo>0&&
    (!w.proposal.spare||ammo>20||session().position('spare-arrows').holder===id&&session().position('spare-quiver').holder===id);""",
            ),
            (
                "  const keys=[];",
                """  if(w.proposal.spare)initialItems.push({kind:'item',id:'spare-arrows',holder:'rogue'},{kind:'item',id:'spare-quiver',holder:'rogue'});
  const keys=[];""",
            ),
        ],
    )
    m = "doomvault_approach_policy.mjs"
    change(
        f,
        m,
        [
            (
                "  const won=fight(p,{rounds:18});",
                """  let won=fight(p,{rounds:18});
  // A room is not secure on the same pulse as a creature hits 0.
  // Pay a round to observe. The team never reads the regeneration roll.
  if(won){
    piece('hold');
    for(let k=0;k<4;k++){
      p.waitRound();
      const sees=party.some(id=>p.view(id).own.state.hp&&
        p.view(id).visible.enemies.some(z=>!z.down||z.unstable));
      if(!sees)break;
      won=fight(p,{rounds:6});
      if(!won)break;
    }
  }""",
            ),
            (
                "const heads=r.positions.filter(g=>party.includes(g.id));",
                """const heads=r.positions.filter(g=>party.includes(g.id));
    const endGiant=r.positions.find(g=>g.id==='troll35');
    if(reason==='secured'&&!endGiant.dead&&['near35','area35','post35','white35-rim'].includes(endGiant.at))
       reason='regeneration';""",
            ),
            (
                "    return {reason,points,entry:",
                """    const arrows=r.history.filter(z=>z.kind==='shoot').map(z=>[z.at,z.actor,z.ammo,z.target]);
    const growth=later.filter(z=>z.kind==='troll-regeneration');
    return {reason,arrows,growth,points,entry:""",
            ),
        ],
    )
    return seal(root / "vault", f)


def driver():
    return prior.driver().replace("proposal:{delay:", "proposal:{spare:q.spare,delay:")


def testable(a):
    t = a["transition"]
    e = a["extension"]
    g = e["giant"]
    spent = sum(x[2] == "fire-shortbow" for x in t["turns"] + e["spent"])
    return (
        spent >= 20
        or e["reason"] == "secured"
        and not g["dead"]
        and g["at"] in ("area35", "white35-rim", "near35", "post35")
    )


def cases(old):
    points = {
        (q["level"], q["seed"], q["arm"])
        for v in old.values()
        if testable(v) and (q := v["q"])
    }
    for v in old.values():
        q = v["q"]
        if (q["level"], q["seed"], q["arm"]) in points:
            for spare in (False, True):
                yield q | {"spare": spare}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    code = build(root)
    print(code.name, digest(driver()), flush=True)
    old = {}
    for q in prior.cases(rejoin.frozen()):
        v = json.loads((root / "deeper" / (digest(q) + ".json")).read_bytes())
        require(
            v["q"] == q
            and v["code"] == PARENT
            and v["driver"] == digest(prior.driver()),
            "prior",
        )
        old[digest(q)] = v
    rejoin.execute(
        root, int(sys.argv[2]), code, driver(), "watchpost", list(cases(old))
    )
