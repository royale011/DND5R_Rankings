"""The designated scout cannot go. Require an observed reason to send another."""

import json
import sys
from pathlib import Path

from strength.adventure import giant_versions as study
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.continuity_edition import install, opened, seal
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs


def new_driver():
    first = study.driver()
    pairs = [
        ("let sent=null;", "let sent=null;let offer=null;"),
        (
            "p.order('wizard',{goal:'explore'});sent=p.now();chosen=true;",
            """const view=p.view('warlock').observation.visible.local;
      const mage=view.allies.find(x=>x.id==='wizard');
      offer={at:p.now(),observed:!!mage?.visible,down:!!mage?.down,dead:!!mage?.dead,ability:!!view.own.able,
        clear:!view.foes.some(t=>!t.stuporObserved&&!t.sleepObserved),hand:view.spells.includes('Mage Hand'),
        position:view.own.point,spots:view.knowledge.places};
      offer.elected=offer.observed&&offer.dead&&offer.ability&&offer.clear&&offer.hand;
      p.order(offer.elected?'warlock':'wizard',{goal:'explore'});sent=p.now();chosen=true;""",
        ),
        (
            "Object.assign(summary,{tally,measured,sent,receipt:",
            """const checks=t.referee.registry.history.filter(e=>offer?.elected&&e.at>=sent&&
    ['Hide','Search wall','Search floor','Study barrel image','open-door','Mage Hand','control Mage Hand','guard-awakened','read acquired map','usable-locator-received'].includes(e.action))
    .map(x=>[x.at,x.action,x.id??x.from??null,x.total??null]);
 Object.assign(summary,{offer,checks,tally,measured,sent,receipt:""",
        ),
    ]
    for before, after in pairs:
        require(first.count(before) == 1, "changed dispatch")
        first = first.replace(before, after)
    return first


def adapt(parent, work):
    files = opened(parent)
    install(
        files,
        study.TURN,
        [
            (
                "if(orders[r.id].goal==='return'){if(['secret','treasure'].includes(r.area)&&!invisible(r))",
                "if(orders[r.id].goal==='return'){if(['secret','treasure'].includes(r.area)&&!invisible(r)&&r.id!=='warlock')",
            ),
            (
                "if(!k.search.has('entered-secret-route')&&!invisible(r)&&!r.actor.prepared.has('Invisibility'))",
                """if(r.id==='warlock'&&!k.search.has('entered-secret-route')&&!invisible(r)&&r.hidden===null){
    list.push({kind:'hide',label:'利用已核实的路边遮蔽隐蔽接近'});return list;
  }
  if(r.id!=='warlock'&&!k.search.has('entered-secret-route')&&!invisible(r)&&!r.actor.prepared.has('Invisibility'))""",
            ),
            (
                "if(!k.search.has('entered-secret-route')&&!invisible(r))list.push",
                "if(r.id!=='warlock'&&!k.search.has('entered-secret-route')&&!invisible(r))list.push",
            ),
            (
                "const k=knowledge.get(p.id);k.places.add(p.node);",
                """if(p.id==='warlock'&&['explore','return'].includes(orders[p.id].goal)&&able(p.actor)&&
       rows.some(n=>n.team==='steading'&&!n.departed&&!interrupted(n)&&visible(n,p)))
      missing('Observed the relief scout. A new interception must be resolved.');
    const k=knowledge.get(p.id);k.places.add(p.node);""",
            ),
            (
                "if(choice.kind==='hide'){",
                """if(choice.kind==='hide'){
   if(r.id==='warlock'&&rows.some(n=>n.team==='steading'&&!n.departed&&!interrupted(n)&&visible(n,r))){
    missing('No concealment from an active observer');return false;
   }""",
            ),
        ],
    )
    return seal(work, files)


PUBLIC = ROOT / "docs/work-notes/giant-relay-20261227"


def test_branch(work, source, n, keys):
    require(
        not work.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16,
        "outside only",
    )
    work.mkdir(exist_ok=True, parents=True)
    base, _ = study.setup(source)
    programs = {k: adapt(p, work) for k, p in base.items()}
    path = work / "run.mjs"
    if path.exists():
        require(path.read_text() == new_driver(), "different scout plan")
    else:
        path.write_text(new_driver())
    jobs = []
    results = {}
    for kind, q in keys:
        token = digest([q, programs[kind].name, new_driver()])
        target = work / (token + ".json")
        require(token not in results, "duplicate replay")
        results[token] = (kind, q, target)
        if not target.exists():
            jobs.append(
                Job(
                    token,
                    [
                        "node",
                        "--v8-pool-size=1",
                        str(path),
                        "3A",
                        str(programs[kind]),
                        json.dumps(q),
                    ],
                    timeout=1000,
                    env={"UV_THREADPOOL_SIZE": "1", "CONTACT_CONTROL": "continue"},
                )
            )
    errors = []
    for x in run_jobs(jobs, n):
        if x.exitcode or x.error or x.timed_out or x.stdout_truncated:
            errors.append((x.key, x.stderr.decode(errors="replace")[-500:]))
        else:
            row = json.loads(x.stdout)
            require(
                row["q"] == results[x.key][1] and not row["rankEligible"],
                "different attempt",
            )
            results[x.key][2].write_bytes(encode(row))
    require(not errors, str(errors[:2]))
    return [(k, json.loads(dest.read_bytes())) for k, q, dest in results.values()]


PUBLIC = ROOT / "docs/work-notes/giant-relay-20261227"


def rows(work, base, n):
    pressure = study.run(base, n)[0]
    review = {
        (k, digest(t["q"])): t
        for k, t in pressure
        if not t["summary"]["receipt"]
        and next(a for a in t["summary"]["actors"] if a[0] == "wizard")[2]
    }
    require(len(review) == 4, "different question")
    tested = test_branch(
        work, base, n, [(k, row["q"]) for (k, _), row in review.items()]
    )
    report = []
    for v, t in tested:
        q = t["q"]
        initial = review[v, digest(q)]
        actions = t["summary"]
        detail = study.assess(v, t)
        offer = actions["offer"]
        checks = actions["checks"]
        walls = [x for x in checks if x[1] == "Search wall"]
        barrel = [x for x in checks if x[1] == "Study barrel image"]
        require(
            t["prefix"] == initial["prefix"]
            and all(
                actions[k] == initial["summary"][k]
                for k in ("forces", "casualties", "orderEvents")
            )
            and all(
                offer[k]
                for k in ("observed", "dead", "ability", "clear", "elected", "hand")
            )
            and offer["at"] == 10230
            and not actions["gaps"]
            and detail["receipt"]
            and actions["receipt"]["from"] == "warlock"
            and all(w[0] >= offer["at"] for w in checks)
            and walls[-1][3] >= 20
            and barrel[-1][3] >= 15,
            "not the same mission",
        )
        require(
            all(w[3] < 20 for w in walls[:-1]) and all(b[3] < 15 for b in barrel[:-1]),
            "continued after success",
        )
        report.append(
            {
                "version": v,
                "window": q["window"],
                "seed": q["seed"],
                "sent": offer["at"],
                "at": detail["received"],
                "wallAttempts": len(walls),
                "firstWall": walls[0][3],
                "barrelAttempts": len(barrel),
                "firstBarrel": barrel[0][3],
                "hand": sum(x[1] in ("Mage Hand", "control Mage Hand") for x in checks),
                "received": detail["receipt"],
                "evidence": digest(t),
                "rankEligible": False,
            }
        )
    return report


def build(out=None, base=None, work=None, n=1):
    meta = {
        "script": digest(new_driver()),
        "dispatcher": sha(Path(__file__).read_bytes()),
        "earlier": sha((study.PUBLIC / "evidence.json").read_bytes()),
        "rankEligible": False,
    }
    if out is None:
        old = json.loads((PUBLIC / "evidence.json").read_bytes())
        f, c, h = old.pop("entries")
        require(
            meta == old
            and f == "repeats.csv"
            and c == len(data(PUBLIC / f)) == 4
            and h == sha((PUBLIC / f).read_bytes()),
            "different opportunities",
        )
        return
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "fresh result",
    )
    table = rows(work, base, n)
    out.mkdir()
    meta["entries"] = save(out, "repeats", table)
    (out / "evidence.json").write_bytes(encode(meta))
    print(meta["entries"])


if __name__ == "__main__":
    if len(sys.argv) == 1:
        build()
    else:
        build(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), int(sys.argv[4]))
