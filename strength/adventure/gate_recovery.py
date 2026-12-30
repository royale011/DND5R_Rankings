"""Continue after the guards can no longer see an active target."""

import json
import sys
from collections import Counter
from itertools import product
from pathlib import Path

from strength.adventure import gate_versions as field
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.continuity_edition import install, opened, seal
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

HERE = Path(__file__).parent


def include_health(files):
    # The stable flag is referee evidence for a real actor, not a grant
    # to the team or the guard. The snapshot digest includes this state.
    path = "adventure/martial_resources.mjs"
    install(
        files,
        path,
        [
            (
                "hp:actor.hp,maxHp:p.hp,dead:actor.dead,incapacitated:",
                """hp:actor.hp,maxHp:p.hp,dead:actor.dead,stable:!!actor.stable,prone:!!actor.prone,
      successes:actor.successes??0,failures:actor.failures??0,incapacitated:""",
            )
        ],
    )
    return files


def branch(parent, root):
    files = opened(parent)
    rule = json.loads(files[field.prior.B])
    require(
        not rule["fireAtFallen"] and rule["manual"] in ("MM", "XMM"),
        "inactive targets under attack",
    )
    if rule["picks"][1].startswith("Ref:"):
        include_health(files)
    limit = rule["monsters"]["Orc"]["save"][0]
    require(limit == (2 if rule["manual"] == "XMM" else 3), "different guard strength")
    # Effective carrying limit uses actual Strength, never 10+2*modifier.
    t = field.mm.ordinary("Orc", rule["manual"], source="MM", variant=False)
    install(
        files,
        "adventure/recovery_after.mjs",
        [
            (
                "const HOUR = 3600;",
                "import {transport} from './burden_move.mjs';\nconst HOUR = 3600;",
            ),
            (
                "  const positions = new Map(",
                "  const pace = new Map(); const positions = new Map(",
            ),
            (
                "const cost = 6 * Math.max(1, Math.ceil(feet / 30));",
                """const speed=patient?pace.get(patient):30;
      assert.ok(speed>0);
      const cost = 6 * Math.max(1, Math.ceil(feet / speed));""",
            ),
            (
                "if (burden > 16 * 15) return finish('load-unbound');",
                """const strength="""
                + str(t["str"])
                + """;
      const load=transport({strength,speed:30,personal:4000,
        equipment:Math.round(gear.weight(p.id)*100),body:mass[p.i]*100,hands:2,strict:false});
      if(!event('put-away-weapons',6,'capacity',{guard:id}))return finish('wake-before-stow');
      if(!load.pace)return finish('load-unbound');
      pace.set(p.id,load.pace);
      records.grips=(records.grips??0)+Number(load.method==='hold');""",
            ),
            (
                "{ guard: id, patient: p.id, burden }",
                "{ guard: id, patient: p.id, burden, load }",
            ),
        ],
    )
    install(
        files,
        "adventure/formation.mjs",
        [
            (
                "  const table={where:s.scene",
                """  if(s.ledger.length) s.scene+='/reentry/'+s.ledger.length;
  const table={where:s.scene""",
            )
        ],
    )
    return seal(root, files)


def observer():
    body = (HERE / "recovery_episode.mjs").read_text()
    for start, end in [
        ("variant: 'card'", "variant: 'book'"),
        (
            "  const front = playMountain",
            """  const logOrder=(await load('formation.mjs')).attach(h.day,seed,'1E','post');
  const front = playMountain""",
        ),
        (
            "    opening,",
            """    sequence:logOrder.ledger.map(x=>x.where),
    init:digest([logOrder.ledger[0].draws,logOrder.ledger[0].rolls.map(t=>t.slice(0,5))]),
    opening,""",
        ),
        (
            "  else console.log(JSON.stringify(record));",
            """  else {
    assert.equal(new Set(record.sequence).size,record.sequence.length);
    const escorted=after?.proof.filter(p=>p.earned).length??0;
    const inside=initial.filter(v=>v[1]>20 && !v[2] && !v[3] && v[4]);
    assert.equal(inside.length,witness.length);\n    const safe=Object.entries(arrivals).filter(([,p])=>p.safe&&p.alive&&p.acted&&p.cause==='self');
    console.log(JSON.stringify({seed,plan,first:record.first,init:record.init,prefix,reason,
        sequence:record.sequence.length,start:record.start,at:record.at,firstDead:record.initial.filter(t=>t[3]).length,
        observers:witness.map(w=>w[2].join(" ")).join("|"),initialDead:initial.map(v=>+v[3]).join(''),initialAble:initial.filter(t=>t[2]>0&&!t[3]).length,
        grips:after?.grips??0,held:after?.held.length??0,cell:after?.prisoners.length??0,escorted,paid:after?.paid??0,
        watching:witness.filter(w=>w[2].length).length,waiters:inside.length,
        gains:safe.filter(([id])=>inside.some(v=>v[0]===id)).length,
        selves:safe.length,awake:resumed.reduce((sum,x)=>sum+x.awakened.length,0),
        dead:dead.length,unknown:record.material.length,entry:+credit.entry,out:+credit.withdrawal,
        game:digest(record),rankEligible:false}));
  }""",
        ),
    ]:
        require(body.count(start) == 1, "evidence changed: " + start)
        body = body.replace(start, end)
    return body


PUBLIC = ROOT / "docs/work-notes/gate-recovery-20261227"
PLANS = ("wake", "low")


def cases():
    return [
        q
        for q in data(field.PUBLIC / "sessions.csv.gz")
        if q["version"] in ("MM", "XMM") and int(q["dead"]) + int(q["alive"]) < 4
    ]


def probe(work, workers, selection, parents):
    require(
        0 < workers <= 16 and not work.resolve().is_relative_to(ROOT.resolve()),
        "local workers",
    )
    work.mkdir(exist_ok=True, parents=True)
    driver = work / "step.mjs"
    driver.write_text(observer())
    jobs = []
    pending = []
    folder = work / "results"
    folder.mkdir(exist_ok=True)
    for v, arm in product(("MM", "XMM"), field.SOURCES):
        base = field.patch(parents[arm], work, arm, v)
        path = branch(base, work)
        for sample in selection:
            if (sample["version"], sample["arm"]) != (v, arm):
                continue
            seed = int(sample["seed"])
            choices = [
                {
                    "seed": seed,
                    "policy": "observe",
                    "choice": "ordinary" if sample["pace"] == "ordinary" else "hurry",
                    "plan": k,
                    "detail": True,
                }
                for k in PLANS
            ]
            key = digest([path.name, observer(), choices])
            pending.append((sample, key))
            if (folder / (key + ".json")).exists():
                continue
            jobs.append(
                Job(
                    key,
                    [*field.prior.NODE, str(driver), str(path), json.dumps(choices)],
                    timeout=360,
                )
            )
    for j in range(0, len(jobs), max(4, workers)):
        errors = []
        for item in run_jobs(jobs[j : j + max(4, workers)], workers):
            if item.error or item.exitcode or item.timed_out or item.stdout_truncated:
                errors.append((item.key, item.stderr.decode(errors="replace")[:621]))
                continue
            rows = list(map(json.loads, item.stdout.splitlines()))
            require(len(rows) == len(PLANS), "partial observation")
            (folder / (item.key + ".json")).write_bytes(encode(rows))
        print("observed", len(list(folder.glob("*.json"))), flush=True)
        require(not errors, str(errors[:2]))
    return [
        (sample, json.loads((folder / (key + ".json")).read_bytes()))
        for sample, key in pending
    ]


def review(out):
    groups = {}
    expected = {(q["arm"], q["version"], q["pace"], q["seed"]) for q in cases()}
    rows = []
    seen = set()
    for q, values in out:
        k = q["arm"], q["version"], q["pace"]
        key = (*k, q["seed"])
        require(key not in seen and key in expected, "different checkpoint")
        seen.add(key)
        require(len({v["prefix"] for v in values}) == 1, "different approach")
        for plan, v in zip(PLANS, values, strict=True):
            require(
                v["plan"] == plan
                and v["seed"] == int(q["seed"])
                and not v["rankEligible"]
                and v["init"] == q["initiative"]
                and v["firstDead"] == int(q["dead"])
                and v["initialDead"] == q["deadBy"]
                and v["start"] <= int(q["at"])
                and v["initialAble"] == int(q["alive"])
                and v["out"] <= v["entry"]
                and v["at"] >= v["start"]
                and v["gains"] <= v["waiters"]
                and v["gains"] <= v["awake"]
                and v["escorted"] <= v["cell"]
                and v["sequence"] >= 1
                and v["unknown"] == 0,
                "unmatched recovery",
            )
            require(not v["escorted"] or v["paid"] > 0, "unpaid release")
            require(
                v["out"] >= int(q["withdrawn"]) and v["entry"] >= int(q["opened"]),
                "lost physical proof",
            )
            count = groups.setdefault((*k, plan), Counter())
            count.update(
                n=1,
                previous=int(q["withdrawn"]),
                active=int(v["first"] == "await-recovery"),
                extra=v["out"] - int(q["withdrawn"]),
                newDead=v["dead"] - v["firstDead"],
                delay=v["at"] - v["start"],
            )
            count.update(
                {
                    i: v[i]
                    for i in (
                        "waiters",
                        "watching",
                        "grips",
                        "held",
                        "cell",
                        "escorted",
                        "awake",
                        "gains",
                        "paid",
                    )
                }
            )
            rows.append(
                {
                    "arm": k[0],
                    "version": k[1],
                    "pace": k[2],
                    "before": q["withdrawn"],
                    **{n: v[n] for n in sorted(v)},
                }
            )
    require(seen == expected, "missing checkpoints")
    summary = []
    for (arm, version, pace, plan), c in sorted(groups.items()):
        summary.append(
            {
                "arm": arm,
                "version": version,
                "pace": pace,
                "plan": plan,
                **c,
                "rankEligible": False,
            }
        )
    return {"steps": rows, "summary": summary}


def build(out=None, work=None, n=1):
    field.build()
    meta = {
        "rankEligible": False,
        "code": sha(Path(__file__).read_bytes()),
        "prior": sha((field.PUBLIC / "evidence.json").read_bytes()),
        "observer": digest(observer()),
        "cases": digest(cases()),
    }
    if out is None:
        old = json.loads((PUBLIC / "evidence.json").read_bytes())
        files = old.pop("tables")
        require(old == meta, "old continuation")
        for (name, count, h), (expected, size) in zip(
            files,
            (("steps.csv.gz", len(cases()) * 2), ("summary.csv", 16)),
            strict=True,
        ):
            require(
                name == expected
                and count == size
                and h == sha((PUBLIC / name).read_bytes())
                and len(data(PUBLIC / name)) == size,
                "missing continuation",
            )
        return
    require(
        work is not None
        and not work.resolve().is_relative_to(ROOT.resolve())
        and not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve()),
        "external only",
    )
    work.mkdir(exist_ok=True, parents=True)
    path = work / "roots.json"
    if not path.exists():
        parents = field.issue(work / "cold-source")
        path.write_bytes(encode({k: str(t) for k, t in parents.items()}))
    roots = {k: Path(t) for k, t in json.loads(path.read_bytes()).items()}
    tab = review(probe(work, n, cases(), roots))
    out.mkdir()
    meta["tables"] = [
        save(out, key, rows, compress=key == "steps") for key, rows in tab.items()
    ]
    (out / "evidence.json").write_bytes(encode(meta))
    print(meta["tables"])


if __name__ == "__main__":
    if len(sys.argv) == 1:
        build()
    else:
        build(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
