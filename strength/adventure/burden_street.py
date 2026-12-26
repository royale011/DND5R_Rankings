"""Replay both rulings and both grids on the same 2A street. No whole-day extrapolation."""

import argparse
import gzip
import json
from collections import Counter
from pathlib import Path

from strength.physical_workers import Job, run_jobs

from . import aftermath_edition as base
from . import aftermath_follow as follow
from . import aftermath_trials as native
from . import burden_sheets as sheets
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
PATH = "adventure/"
G = PATH + "giants.mjs"
T = PATH + "giants_turns.mjs"
A = PATH + "aftermath_aid.mjs"
B = PATH + "giants-binding.json"


def kits(data, control):
    # Replace a loan by the same personal item once, never add a second bow
    # or armor. A Rapier and an extra Cleric pouch are explicit local loans.
    profiles = {}
    for k, who in enumerate(sheets.ROLES):
        pick = data["picks"][k]
        name = pick.split(":")[0]
        rec = sheets.kit(name, 5)
        q = data["qualified"][pick]
        require(
            q["strength"] == rec["strength"] and q["shield"] == rec["shield"],
            "unverified front line",
        )
        if name == "Ref":
            require(control and k == 1, "wrong reference")
            q["armor"] = rec["armor"]
        require(q["armor"] == rec["armor"], "armor disagrees")
        core = Counter(x for x in (q["armor"], "Shield" if q["shield"] else None) if x)
        if k == 0:
            core.update(["Component Pouch", "Spellbook"])
        if k == 1 and not control:
            core.update(["Component Pouch"])
        if k == 3:
            core.update(["Shortbow", "Rapier", "Arrows (20)", "Quiver"])
        all_items = Counter({n: num for n, num, _ in rec["items"]})
        extra = core - all_items
        require(
            all(n in ("Rapier", "Component Pouch") for n in extra),
            "different mission loans",
        )
        carried = all_items - core
        added = []
        for n, count in sorted(carried.items()):
            obj = sheets.item(n)
            added.append(
                {
                    "name": n,
                    "quantity": count,
                    "hundredths": obj["hundredths"] * count,
                    "source": obj["ref"],
                }
            )
        expected = rec["load100"] + sum(
            sheets.item(n)["hundredths"] * c for n, c in extra.items()
        )
        require(expected <= rec["normal100"], "unresolved starting load")
        profiles[who] = {
            "unboundToLoan": added,
            "loans": dict(extra),
            "coins": rec["coins"],
            "total": expected,
            "base": rec["baseAC"],
            "strength": rec["strength"],
            "holder": who,
        }
    return profiles


def build(root, mode, control, strict):
    prior = base.build(root, "2A", mode, "aid", control)
    files = base.files(prior)
    data = json.loads(files[B])
    data["manifest"] = kits(data, control)
    data["strict"] = strict
    files[B] = encode(data)
    files[PATH + "burden_move.mjs"] = (HERE / "burden_move.mjs").read_bytes()
    # These additional articles travel with their recorded owner. Only the
    # existing transferable loans can leave the character in this episode.
    formula = "loans.filter(x=>owner(x.id)===id).reduce((a,x)=>a+x.lb,0)+(held('spellbook')===id?3:0)"
    require(files[G].decode().count(formula) == 2, "unrecognized weight readers")
    files[G] = files[G].replace(formula.encode(), b"load100(id)/100")
    install(
        files,
        G,
        [
            (
                " const gear={free,",
                """ function load100(id){
   const m=data.manifest[id];
   const core=loans.filter(x=>owner(x.id)===id).reduce((a,x)=>a+
     (x.id==='Arrows'?stock.arrows*5:Math.round(x.lb*100)),0);
   return m.unboundToLoan.reduce((sum,x)=>sum+x.hundredths,core+2*m.coins+(held('spellbook')===id?300:0));
 }
 const gear={load100,free,""",
            ),
            (
                "return Object.freeze({player:",
                """return Object.freeze({burden:()=>ids.map((id,i)=>({id,load:load100(id),hands:free(id),
   ac:h.party.actors[i].actor.p.ac,arrows:owner('Arrows')===id?stock.arrows:0})),player:""",
            ),
        ],
    )
    install(
        files,
        A,
        [
            (
                "import { plan }",
                "import {transport} from './burden_move.mjs';\nimport { plan }",
            ),
            (
                """    const capacity = data.qualified[data.picks[r.pc]].strength * 15;
    const weight = gear.weight(r.id) + gear.weight(t.id) + bodyMass[t.pc];
    return { capacity, weight, drag: weight > capacity };""",
                """    const m=transport({strength:data.qualified[data.picks[r.pc]].strength, speed:r.actor.p.speed,
       personal:gear.load100(r.id),equipment:gear.load100(t.id),body:bodyMass[t.pc]*100,hands:gear.free(r.id),strict:data.strict});
    return {...m,weight:m.weight100/100,capacity:m.normal100/100,drag:data.strict&&m.weight100>m.normal100,
      grip:m.method==='hold'};""",
            ),
            (
                "const { weight, capacity, drag } = load(r, t);",
                "const { method,drag }=load(r,t);",
            ),
            (
                "if (gear.free(r.id) < 2 || weight > capacity * 2)",
                "if (method==='blocked')",
            ),
            (
                """gear.free(r.id) >= 2 &&
            load(r, byId.get(x.id)).weight <= 2 * load(r, byId.get(x.id)).capacity""",
                "load(r,byId.get(x.id)).method!=='blocked'",
            ),
            (
                "clear && gear.free(r.id) >= 2 && names.has(t.id)",
                "clear && gear.free(r.id)>=1 && names.has(t.id)",
            ),
            (
                "if (value.weight <= value.capacity * 2)",
                "if (value.method!=='blocked')",
            ),
            (
                "  return { heldBy, patient, call, check, withdrawal };",
                "  return {double:r=>!!patient(r)&&load(r,patient(r)).grip,heldBy,patient,call,check,withdrawal};",
            ),
        ],
    )
    install(
        files, PATH + "aftermath_distance.mjs", [("(slow ? 2 : 1)", "(1+Number(slow))")]
    )
    install(
        files,
        PATH + "aftermath_street.mjs",
        [
            ("goal, desired, estimate) {", "goal, desired, estimate,extra) {"),
            (
                "price: (q) => q.some((b) => hostile(actor, b))",
                "price: (q) => extra+Number(q.some((b) => hostile(actor, b)))",
            ),
            ("seen, tile, reject) {", "seen, tile, reject,extra) {"),
            ("step(r.xy, p, carry, false)", "step(r.xy, p, carry, extra)"),
        ],
    )
    install(
        files,
        T,
        [
            (
                "  planWalk(r,known,blockAt,hostile,way,budget,prior,goal,desired,distanceAt);",
                "  const extra=Number(aid.double(r));planWalk(r,known,blockAt,hostile,way,budget,prior,goal,desired,distanceAt,extra);",
            ),
            ("step(u,v,c,slow(contacts))", "step(u,v,c,extra+Number(slow(contacts)))"),
            ("carry,seen,blockAt,rejected);", "carry,seen,blockAt,rejected,extra);"),
            (
                "terrain.push(+slow(actual.contacts))",
                "terrain.push(+slow(actual.contacts))",
            ),
            (
                "stepCosts,prior,carry,terrain,passenger:",
                "stepCosts,prior,carry,terrain,extra,passenger:",
            ),
        ],
    )
    return base.seal(prior.parent, files)


def probe():
    f = {"probe.mjs": follow.extend()}
    install(
        f,
        "probe.mjs",
        [
            (
                "  const begin = start(h);",
                "  const before=h.burden();const begin=start(h);",
            ),
            ("    begin, prior,", "    before,after:h.burden(),begin,prior,"),
            ("    x.passenger,", "    x.passenger,x.extra,"),
        ],
    )
    return f


def run(root, workers, count):
    require(
        not root.exists() and not root.is_relative_to(ROOT) and 0 < count <= 16,
        "new external workspace",
    )
    root.mkdir(parents=True)
    node = base.seal(root, probe()) / "probe.mjs"
    rows = []
    sample = [
        q
        for q in native.plans("2A", False)
        if q["plan"] == "aid"
        and min(abs(q["seed"] - x) for x in (21146101, 21679201)) < count
    ]
    for strict in (False, True):
        tables = {}
        for q in sample:
            key = (q["mode"], q["control"])
            if key not in tables:
                tables[key] = build(root / "bases", *key, strict)
        jobs = []
        for q in sample:
            path = tables[q["mode"], q["control"]]
            key = digest([q, strict])
            args = [dict(q, where=str(root / (key + ".gz")))]
            jobs.append(
                Job(
                    key,
                    [
                        "node",
                        "--v8-pool-size=1",
                        str(node),
                        str(path),
                        "2A",
                        json.dumps(args),
                    ],
                    timeout=240,
                    env={"UV_THREADPOOL_SIZE": "1"},
                )
            )
        for r in run_jobs(jobs, workers):
            require(
                r.exitcode == 0 and not r.timed_out and not r.error,
                "town: " + r.stderr.decode(errors="replace")[-1000:],
            )
        for q in sample:
            key = digest([q, strict])
            row = json.loads(gzip.decompress((root / (key + ".gz")).read_bytes()))
            require(
                row["input"] == q
                and row["edition"] == tables[q["mode"], q["control"]].name,
                "wrong job",
            )
            rows.append([strict, row])
        for a in tables.values():
            verify_bundle(a, a.name)
        print(strict, len(sample), flush=True)
    write(root / "street.json", encode(rows))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--n", type=int, default=16)
    a = p.parse_args()
    run(a.out.resolve(), a.workers, a.n)
