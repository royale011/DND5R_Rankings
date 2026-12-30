"""Same-seed continuations; new day, door and DM assumptions are never silently substituted."""

import gzip
import json
import sys
from pathlib import Path

from strength.adventure import continuity_edition as ed
from strength.adventure import sanctum_study as study
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.stone_days import NODE, jobs
from strength.adventure.validation import digest, encode, verify_bundle

if __package__:
    from . import sanctum_rescue as assist
    from . import sanctum_roster as roster
else:
    import sanctum_rescue as assist
    import sanctum_roster as roster

HERE = Path(__file__).parent
PROGRAM = "adventure/sanctum_trail.mjs"
DRIVER = "adventure/continuity_driver.mjs"
MODES = study.watch.MODES
CASES = tuple(study.choices())
SIZE = len(study.SEEDS)


def card(seed, sub, mode):
    # An early handover: still no general reset or free armor.
    m = study.combat.Meeting(seed, study.combat.Condition(mode, "loose", sub))
    crew = [
        {
            "id": p.name,
            "hp": p.life.hp,
            "slots": p.slots,
            "surge": p.surge,
            "wind": p.wind,
            "reroll": p.reroll,
            "paid": p.used,
            "dead": False,
            "stable": False,
        }
        for p in m.people
    ]
    return {
        "crew": crew,
        "source": digest(crew),
        "seconds": 180,
        "ready": True,
        "down": 0,
        "journal": [],
        "first": None,
    }


def source(src, i):
    seed, records = json.loads((src / f"{i}.json").read_bytes())
    require(seed == study.SEEDS[i] and len(records) == len(CASES), "wrong wave")
    return seed, records


def branch(src, mode, limit):
    for i in range(limit):
        seed, records = source(src, i)
        for slot in study.SLOTS:
            yield [seed, "printed", "retire", slot, "theft"], card(seed, slot, mode)
        for (line, q), v in zip(CASES, records, strict=True):
            if q.mode != mode or v[0] not in ("theft", "departed-empty"):
                continue
            if line in ("handoff", "escape-quarter") or (
                line == "switch" and q.substitute == -1
            ):
                yield [seed, line, q.plan, q.substitute, v[0]], assist.rally(seed, q, v)


def child(root, parent):
    files = ed.opened(parent)
    for name in ("continuity_field.mjs", "outpost_gate.mjs", "grid_geometry.mjs"):
        require(
            files["adventure/" + name] == (ed.HERE / name).read_bytes(),
            "recheck " + name,
        )
    # Separate child, only an actual search at the foot can consume
    # the action that would otherwise be used for Dash.
    ed.install(
        files,
        "adventure/continuity_field.mjs",
        [
            (
                "      const stop=Math.min(e.out+3-j,j?positions[j-1]-1:route.length-1);",
                """      let stop=Math.min(e.out+3-j,j?positions[j-1]-1:route.length-1);
      const foot=route.findIndex(a=>a[2]===0);
      const looking=q.search && !t.examined && from<=foot && stop>=foot;
      const check=looking && (foot-from)*10<=t.speed;
      if(looking&&!check)stop=foot;""",
            ),
            (
                "const budget=t.speed*(q.dash?2:1);",
                "const budget=t.speed*(q.dash&&!check?2:1);",
            ),
            (
                "      const path=route.slice(from,at+1);",
                """      if(check && at>=foot){
        t.examined=true;
        t.examine(k,rule.distance(route[foot],[-25,15,0]),budget);
      }
      const path=route.slice(from,at+1);""",
            ),
        ],
    )
    files[PROGRAM] = (HERE / "sanctum_trail.mjs").read_bytes()
    files["adventure/sanctum_inputs.json"] = study.combat.FILE.read_bytes()
    return ed.seal(root, files)


def original(root, parent):
    # Use the original, separate session, inventory, payment and listening
    # engine to check the projection on the actual four adventurers.
    files = ed.opened(parent)
    ed.install(
        files,
        DRIVER,
        [
            (
                "  const initial=snapshot();",
                """  assert.equal(q.rest,false);
  assert.equal(spec.cohort,'same');
  for(const p of q.crew){
    const a=actor(p.id);
    assert.ok(p.hp>0&&p.hp<=a.hp&&!p.dead&&p.wind<=a.wind&&p.surge<=a.surge);
    a.hp=p.hp; a.wind=p.wind; a.surge=p.surge;
    const slots=p.slots.slice();
    if(p.id==='Wizard')slots[0]++; // charge through the first-party adapter below
    assert.ok(slots.every((v,j)=>v>=0 && v<=a.slots[j]));
    a.slots.splice(0,a.slots.length,...slots);
  }
  const initial=snapshot();""",
            ),
            ("spell:'Invisibility',rank:5", "spell:'Invisibility',rank:q.rank"),
            (
                "  return {...trace,objective:endResult.value,progress:endResult.progress};",
                """  const paid=trace.costs.map(c=>c[1]);
  assert.deepEqual(paid,['actual-armor','cast-veil']);
  for(const p of q.crew){
    const after=p.slots.slice();
    if(p.id==='Wizard')after[q.rank-1]--;
    assert.deepEqual(end[p.id].slots,after);
    assert.equal(end[p.id].wind,p.wind);
    assert.equal(actor(p.id).surge,p.surge);
  }
  return {id:q.witness,phase:q.phase,hidden:trace.hidden,secret:trace.secret,at:scoreAt-6,
    entry:entryAt-6,reached,hp:q.crew.map(p=>end[p.id].hp),veil:expires-6,
    damage:damage.map(([k,id,b,d,a])=>[k,id,b,d,a]),digest:trace.digest};""",
            ),
        ],
    )
    return ed.seal(root, files)


def request(mode, key, start):
    return {
        "seed": key[0],
        "track": key[-1] == "departed-empty",
        "mode": mode,
        "witness": digest([mode, key, start]),
        "crew": start["crew"],
        "seconds": start["seconds"],
    }


def subset(key):
    s, line, plan, slot, cause = key
    return (
        slot == -1
        and cause == "theft"
        and (
            line == "handoff"
            and plan == "guard"
            or (line in ("printed", "handoff") and s % 32 == 0)
        )
    )


def crosscheck(root, parent, requests, workers):
    program = original(root, parent)
    queries = []
    expected = []
    for q, t in requests:
        for strategy in ("phases", "walk"):
            for i, (reached, at, hp, damage, _) in enumerate(t[strategy]):
                queries.append(
                    {
                        **q,
                        "second": 1,
                        "rest": False,
                        "phase": i,
                        "care": strategy == "phases",
                        "dash": strategy == "phases",
                        "rank": t["slot"],
                    }
                )
                expected.append(
                    [
                        q["witness"],
                        i,
                        dict(
                            zip([c["id"] for c in q["crew"]], t["hidden"], strict=True)
                        ),
                        sorted(t["secret"]),
                        at - q["seconds"],
                        t["entry"] - q["seconds"],
                        reached,
                        hp,
                        t["expires"] - q["seconds"],
                        [x[:5] for x in damage],
                    ]
                )
    checks = jobs([*NODE, str(program / DRIVER)], queries, workers, 6)
    for a, b in zip(checks, expected, strict=True):
        actual = [
            a["id"],
            a["phase"],
            a["hidden"],
            sorted(a["secret"]),
            a["at"],
            a["entry"],
            a["reached"],
            a["hp"],
            a["veil"],
            a["damage"],
        ]
        require(actual == b, ("other route", actual, b))
    return {"program": program.name, "checks": len(checks), "receipts": digest(checks)}


def run(root, contacts, out, n, limit=SIZE):
    require(
        all(
            not f.resolve().is_relative_to(ROOT.resolve())
            for f in (root, contacts, out)
        )
        and 1 <= n <= 16
        and (contacts / "inputs.txt").read_bytes() == encode(study.stamp()),
        "external run on current conditions only",
    )
    out.mkdir()
    meta = {
        "limit": limit,
        "code": {
            f.name: sha(f.read_bytes())
            for f in (
                Path(__file__),
                Path(assist.__file__),
                Path(roster.__file__),
                HERE / "sanctum_trail.mjs",
            )
        },
        "runs": {},
    }
    for mode, parent in roster.prepare(root).items():
        program = child(root, parent)
        pairs = list(branch(contacts, mode, limit))
        req = [request(mode, k, b) for k, b in pairs if b["ready"]]
        results = jobs([*NODE, str(program / PROGRAM)], req, n, 16)
        require(
            [x["witness"] for x in results] == [x["witness"] for x in req]
            and len({x["witness"] for x in results}) == len(results),
            "lost bridge",
        )
        it = iter(results)
        table = []
        verify = []
        for k, b in pairs:
            res = next(it) if b["ready"] else None
            if res and subset(k):
                verify.append((request(mode, k, b), res))
            table.append([k, b, res])
        verify_bundle(program, program.name)
        audit = crosscheck(root, parent, verify, n)
        print(mode, len(table), len(results), audit["checks"], flush=True)
        (out / (mode + ".gz")).write_bytes(gzip.compress(encode(table), mtime=0))
        meta["runs"][mode] = {
            "parent": parent.name,
            "program": program.name,
            "audit": audit,
            "count": len(table),
            "records": digest(table),
        }
    (out / "trail.json").write_bytes(encode(meta))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), *map(int, sys.argv[4:]))
