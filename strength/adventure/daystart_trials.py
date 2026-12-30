"""Unbroken WDMM itinerary from an attested rest to the two existing fronts."""

import gzip
import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import cordon_resources as old
from . import outpost_entry, outpost_trials, relief_workshop
from .chain_catalog import read, require
from .cove_eye_edition import install
from .recontact_early import questions
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
seal = old.seal
DEFAULT = {
    "camp": "19",
    "lead": "rogue",
    "item": True,
    "card": "force",
    "flights": 2,
    "pause": False,
    "tend": True,
    "early": False,
    "memory": False,
    "reply": "answer",
    "query": None,
}
CASES = {
    "march": {},
    "early": {"early": True},
    "rest": {"pause": True},
    "rope": {"flights": 1},
    "hold": {"tend": False},
    "fire": {"card": "fire"},
    "boon": {"card": "restore", "lead": "wizard"},
    "divine": {"reply": "unclear", "query": "clear"},
    "quiet": {"quiet": True},
    "calm": {"quiet": True, "pause": True},
    "camp": {"camp": "36a"},
    "notes": {"memory": True},
    "missing": {"item": False},
    "blocked": {"reply": "unclear"},
}


def build(work):
    require(not work.resolve().is_relative_to(ROOT.resolve()), "external run only")
    work.mkdir()
    orig, _ = outpost_trials.build(work)
    for k in ("Cleric", "Ref"):
        b = relief_workshop.outer.child(relief_workshop.outer.support.version(outpost_entry.actor(orig[k])))
    return b.parent


def edition(base):
    src = old.edition(base)
    files = seal.files(src)
    cfg = json.loads(files["workshop.json"])
    for i in (72, 105, 148):
        path = f"/spell/{i}"
        row = read("spells/spells-xphb.json", path)
        cfg["rules"][row["name"]] = {
            "ref": "5etools-src/data/spells/spells-xphb.json#" + path,
            "row": row,
            "sha256": digest(row),
        }
    files["workshop.json"] = encode(cfg)
    install(
        files,
        "workshop.mjs",
        [
            ("project:4D-available-at-staging", "project:4D-start-after-verified-rest"),
            (
                "  const beforeDoors=[bindGate,",
                (HERE / "daystart_hooks.js.inc").read_text() + "  const beforeDoors=[...approach,bindGate,",
            ),
            ("need(beforeWard()&&!prepLedger.ritual", "need(onApproach()&&!prepLedger.ritual"),
            ("need(beforeWard() && clock()>=r.at", "need(onApproach() && clock()>=r.at"),
            ("return {startRite,", "return {opening,patron,applyFieldRest,startRite,"),
        ],
    )
    return seal.seal(base.parent, files)


def driver(out):
    files = seal.files(old.driver(out).parent)
    for name in ("daystart.mjs", "daystart_route.mjs"):
        files[name] = (HERE / name).read_bytes()
    install(
        files,
        "driver.mjs",
        [
            ("const [folder, jobs]", "import {approach} from './daystart_route.mjs';\nconst [folder, jobs]"),
            ("  const preparation=[];", "  const preparation=[];\n  const armor=()=>{"),
            ("  const prefix={actions:", "  };\n  const prefix={actions:"),
            (
                "  mark('staging-8');",
                """  prefix.day=approach({h,q,now,round,perform,m,armor});
  if(prefix.day.status!=='continued')return unopened(prefix.day.reason);
  mark('staging-8');""",
            ),
            (
                "    assert.ok(archer.hp && m('warlock').actor.hp && a.open===now());",
                """    assert.ok(a.open===now());
    if(!archer.hp||!m('warlock').actor.hp)return 'aid-not-modelled';""",
            ),
            (
                "      round('wizard',()=>act('wizard','mend-ally',6));",
                """      if(!mage.slots[8])return 'no-copy';
      round('wizard',()=>act('wizard','mend-ally',6));""",
            ),
            (
                "mark('11b-clear');if(q.muster==='rite')h.startRite();",
                "mark('11b-clear');if(!q.road.early)h.startRite();",
            ),
            ("if(q.muster==='rite')h.finishRite();", "if(!q.road.early)h.finishRite();"),
            ("  prefix.muster=h.prep();", "  prefix.muster=h.prep();prefix.march=h.opening();"),
        ],
    )
    return seal.seal(out, files) / "driver.mjs"


def prepare(who, name):
    plan = DEFAULT | CASES[name]
    quiet = plan.pop("quiet", False)
    return [
        dict(
            q,
            road=plan,
            pursuit="search",
            volley="spells",
            evade=True,
            returnAt="plain",
            muster="rite",
            reserve=False,
            investigate=not quiet,
            condition="quiet" if quiet else q["condition"],
        )
        for q in questions(who, "one")
    ]


def run(base, out, workers, plans, limit=None):
    require(all(not p.resolve().is_relative_to(ROOT.resolve()) for p in [base, out]), "external files only")
    require(
        1 <= workers <= 16
        and not out.exists()
        and plans
        and len(set(plans)) == len(plans)
        and set(plans) <= set(CASES),
        "arguments",
    )
    out.mkdir()
    program = driver(out)
    people = {n: edition(v) for n, v in relief_workshop.actors(base).items()}
    pins = json.loads((HERE / "daystart_sources.json").read_bytes())
    require(
        program.parent.name == pins["driver"] and {n: v.name for n, v in people.items()} == pins["versions"],
        "unverified actors or runner",
    )
    print("runner", program.parent.name, {n: v.name for n, v in people.items()}, flush=True)
    for name in plans:
        for who, actor in people.items():
            qs = prepare(who, name)[:limit]
            rows = old.trial.execute(program, actor, qs, workers)
            verify_bundle(actor, actor.name)
            key = name + "-" + who
            (out / (key + ".json.gz")).write_bytes(gzip.compress(encode(rows), compresslevel=3, mtime=0))
            print(key, len(rows), digest(rows), sum("goal" in r for r in rows), flush=True)
    verify_bundle(program.parent, program.parent.name)


if __name__ == "__main__":
    if sys.argv[1] == "build":
        print(build(Path(sys.argv[2])))
    else:
        run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), sys.argv[4:])
