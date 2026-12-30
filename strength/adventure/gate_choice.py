"""Matched diagnostic for an awakened rescuer who can see another casualty."""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure import gate_witness as watch
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.continuity_edition import install, opened, seal
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

PUBLIC = ROOT / "docs/work-notes/gate-choice-20261227"
TACTICS = Path(__file__).with_suffix(".mjs")
OPTIONS = ("previous", "assist", "covered", "cautious")
field = watch.prior.field


def adapt(root, base, option):
    require(option in OPTIONS, "unknown preference")
    files = opened(base)
    files["adventure/gate_choice.mjs"] = TACTICS.read_bytes()
    slot = field.prior.old.TURNS
    files[slot] = (
        b"import {approach as intercept,onArrival} from './gate_choice.mjs';\n"
        + files[slot]
    )
    install(
        files,
        slot,
        [
            (
                "    const choice=continuing&&recovered.has(ids[i])?",
                """    const awakened=continuing&&recovered.has(ids[i]);
    const proposed=awakened?""",
            ),
            (
                "    record({action:'pc-decision',id:ids[i],view:v,choice});",
                "    const choice=awakened?intercept(proposed,v,'"
                + option
                + "'):proposed;\n    record({action:'pc-decision',id:ids[i],view:v,choice});",
            ),
            (
                "      movePC(i,choice.goal,budget);",
                """      movePC(i,choice.goal,budget);
      if(able(a)&&!frame.main&&!gaps.size&&choice.choiceReason==='approach'){
        const help=onArrival(view(i),choice);
        if(help)rescue.support(i,help);
      }""",
            ),
        ],
    )
    return seal(root, files)


def script():
    original = watch.prior.observer()
    start = original.index("  const record = {")
    return (
        original[:start]
        + """  const picks=[];
  const later=log.slice(opening);
  for(let i=opening;i<log.length;i++){
    const e=log[i];
    if(e.action!=='reached-west-hall'||front.state.reached[e.id]!==undefined)continue;
    const move=log.slice(i).find(v=>v.action==='movement'&&(v.id===e.id||v.passengers.includes(e.id)));
    const choice=log.slice(0,i).findLast(v=>v.action==='pc-decision'&&v.id===move.id);
    assert.ok(move.at===e.at && move.to>=92.5 && move.to<=100 && move.cost<=move.budget+1e-8);
    const patients=choice.view.allies.filter(v=>v.visible&&v.down);
    picks.push({at:e.at,id:e.id,who:move.id,from:move.from,to:move.to,goal:choice.choice.goal,
      action:choice.choice.main,foes:choice.view.foes.length,hp:choice.view.own.hp,prior:choice.view.order.goal,
      visible:patients.length,reason:choice.choice.choiceReason??'',matching:patients.some(x=>x.approach===choice.choice.goal),
      revived:later.some(x=>x.action==='stable-recovery'&&x.id===move.id&&x.at<=e.at)});
  }
  const count=name=>later.filter(e=>e.action===name).length;
  const decisions=later.filter(x=>x.action==='pc-decision'&&x.choice.choiceReason);
  const lifts=later.filter(x=>x.action==='lift');

  const cured=new Set(later.filter(e=>e.action==='hp-restored').map(e=>e.actorId));
  // Separate the task clock from the physical position of a casualty.
  const task=Object.values(arrivals).filter(p=>p.alive&&p.safe);
  const safe=present.filter(x=>x[1]<=20&&s.position(x[0]).at==='outside'&&!x[3]&&(x[2]>0||x[4]));
  const arrived=safe.filter(x=>initial.some(y=>y[0]===x[0]&&y[1]>20));
  const via=arrived.map(x=>{
    const last=later.findLast(e=>e.action==='movement'&&(e.id===x[0]||e.passengers.includes(x[0]))&&e.from>20&&e.to<=20);
    assert.ok(last&&last.feet>0&&last.cost<=last.budget+1e-8);
    if(last.id!==x[0])assert.ok(lifts.some(e=>e.actorId===last.id&&e.id===x[0]&&e.at<=last.at));
    return [x[0],last.id,last.at];
  });
  const rescued=via.filter(([id,carrier])=>carrier!==id||cured.has(id));
  assert.ok(task.every(a=>safe.some(x=>x[0]===a.patient)));
  assert.ok(4>=safe.length+dead.length);
  const active=initial.filter(x=>x[1]<=20&&!x[3]&&(x[2]>0||x[4]));
  console.log(JSON.stringify({seed,prefix,picks,at:r.at,reason,clock:front.at,dead:dead.length,firstDead:initial.filter(t=>t[3]).length,
    entry:+credit.entry,out:+credit.withdrawal,stable:initial.filter(v=>v[1]>20&&v[4]&&!v[3]).length,
    stop:decisions.filter(x=>x.choice.choiceReason==='withdraw').length,
    approach:decisions.filter(x=>x.choice.choiceReason==='approach').length,
    woke:count('stable-recovery'),tried:lifts.length,treated:cured.size,helped:rescued.length,
    departed:safe.length,starting:active.length,recovered:via.length,carried:via.filter(x=>x[0]!==x[1]).length,
    via,uncertain:4-safe.length-dead.length,task:task.length,material:r.state.material.length,trace:digest(log),rankEligible:false}));
}
"""
    )


def selection():
    keys = ("arm", "version", "pace", "seed")
    records = {
        tuple(z[k] for k in keys): z for z in data(field.PUBLIC / "sessions.csv.gz")
    }
    trials = []
    for x in data(watch.PUBLIC / "changes.csv.gz"):
        key = tuple(x[k] for k in keys)
        if int(x["entry"]) > int(records[key]["opened"]):
            trials.append(x)
    require(len(trials) == 16, "review new entrances")
    return trials


def run(root, parents, n, selected):
    require(
        not root.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16,
        "outside only",
    )
    root.mkdir(exist_ok=True, parents=True)
    src = root / "record.mjs"
    if not src.exists():
        src.write_text(script())
    require(src.read_text() == script(), "wrong decision observer")
    groups = []
    outputs = []
    for (arm, v), rows in selected.items():
        parent = field.patch(parents[arm], root, arm, v)
        base = watch.wait(watch.prior.branch(parent, root), root)
        for option in OPTIONS:
            unit = adapt(root, base, option)
            for q in rows:
                job = [
                    {
                        "seed": int(q["seed"]),
                        "choice": "ordinary" if q["pace"] == "ordinary" else "hurry",
                        "plan": "wake",
                        "policy": "observe",
                        "detail": True,
                    }
                ]
                key = digest([unit.name, script(), job])
                dest = root / (key + ".json")
                if not dest.exists():
                    groups.append(
                        Job(
                            key,
                            [*field.prior.NODE, str(src), str(unit), json.dumps(job)],
                            timeout=400,
                        )
                    )
                outputs.append((q, option, dest))
    bad = []
    for result in run_jobs(groups, n) if groups else ():
        if (
            result.exitcode
            or result.timed_out
            or result.error
            or result.stdout_truncated
        ):
            bad.append([result.key, result.stderr.decode(errors="replace")[:510]])
        else:
            (root / (result.key + ".json")).write_bytes(
                encode(json.loads(result.stdout))
            )
    require(not bad, str(bad[:1]))
    return [(q, option, json.loads(t.read_bytes())) for q, option, t in outputs]


def assess(results):
    seen = set()
    rows = []
    groups = defaultdict(Counter)
    totals = defaultdict(Counter)
    full = []
    stages = {}
    cases = {(t["arm"], t["version"], t["pace"], t["seed"]) for t in selection()}
    for q, style, y in results:
        key = q["arm"], q["version"], q["pace"], q["seed"], style
        require(
            key not in seen
            and style in OPTIONS
            and int(q["seed"]) == y["seed"]
            and y["prefix"] == q["prefix"]
            and not y["rankEligible"]
            and y["out"] <= y["entry"]
            and y["clock"] <= y["at"]
            and y["firstDead"] <= y["dead"]
            and y["material"] == 0,
            "different entry or observation",
        )
        seen.add(key)
        crossings = y["picks"]
        if style == "previous":
            require(
                y["entry"] == int(q["entry"])
                and y["out"] == int(q["actual"])
                and y["at"] == int(q["stop"])
                and y["dead"] - y["firstDead"] == int(q["loss"])
                and (key[:4] not in cases or len(crossings) == 1),
                "missed a late entry",
            )
        if style == "previous" and key[:4] in cases:
            c = crossings[0]
            require(
                c["revived"]
                and c["id"] == c["who"]
                and c["hp"] == 1
                and c["matching"]
                and c["action"] == "wait"
                and c["from"] < 92.5 <= c["to"]
                and c["visible"] > 0,
                "check who actually moved",
            )
        result = {
            "arm": key[0],
            "version": key[1],
            "pace": key[2],
            "seed": key[3],
            "option": style,
            "late": len(crossings),
            "present": sum(x["visible"] for x in crossings),
            "hostiles": sum(x["foes"] for x in crossings),
            "first": crossings[0]["id"] if crossings else "",
            "departed": y["departed"],
            "time": y["at"] - y["clock"],
            "deaths": y["dead"] - y["firstDead"],
            **{
                k: y[k]
                for k in (
                    "entry",
                    "out",
                    "approach",
                    "stop",
                    "tried",
                    "treated",
                    "helped",
                )
            },
            "evidence": digest(y),
            "rankEligible": False,
        }
        require(
            y["departed"] + y["dead"] + y["uncertain"] == 4
            and 0 <= y["task"] <= y["departed"]
            and y["carried"] <= y["recovered"] == len(y["via"])
            and not (y["out"] and y["departed"] != 4),
            "safe position",
        )
        result.update(
            {
                k: y[k]
                for k in (
                    "starting",
                    "recovered",
                    "carried",
                    "uncertain",
                    "task",
                    "dead",
                )
            }
        )
        stages[key] = y
        full.append(result)
        totals[style].update(
            {
                k: result[k]
                for k in (
                    "starting",
                    "departed",
                    "recovered",
                    "task",
                    "carried",
                    "uncertain",
                    "dead",
                    "deaths",
                    "entry",
                    "out",
                    "tried",
                    "treated",
                    "helped",
                    "approach",
                    "stop",
                )
            }
        )
        if key[:4] not in cases:
            continue
        rows.append(result)
        groups[style].update(
            {
                k: result[k]
                for k in (
                    "entry",
                    "out",
                    "approach",
                    "stop",
                    "tried",
                    "treated",
                    "helped",
                    "departed",
                    "deaths",
                )
            }
        )
    require(
        len(seen) == 237 * len(OPTIONS)
        and len(rows) == len(selection()) * len(OPTIONS)
        and set(groups) == set(OPTIONS),
        "partial diagnostic",
    )
    # Only then go back to the original 64 starts. A conditional rescue
    # subset is not a new denominator for comparing the two parties.
    journal = defaultdict(Counter)
    used = set()
    for original in data(field.PUBLIC / "sessions.csv.gz"):
        if original["version"] not in ("MM", "XMM"):
            continue
        k = tuple(original[i] for i in ("arm", "version", "pace", "seed"))
        for option in OPTIONS:
            final = stages.get((*k, option))
            bound = int(original["upper"])
            lo = int(original["lower"])
            dead = int(original["dead"])
            if final:
                used.add((*k, option))
                lo = final["entry"] + final["out"]
                dead = final["dead"]
                if dead:
                    bound = min(1, bound)
                require(
                    int(original["lower"]) <= lo <= bound
                    and dead >= int(original["dead"]),
                    "unearned gain",
                )
            journal[(*k[:3], option)].update(n=1, known=lo, possible=bound, dead=dead)
    require(
        used == set(stages)
        and len(journal) == 32
        and all(x["n"] == 64 for x in journal.values()),
        "lost original start",
    )
    return {
        "all": full,
        "parties": [
            {
                "arm": a,
                "version": v,
                "pace": pace,
                "option": s,
                **counts,
                "rankEligible": False,
            }
            for (a, v, pace, s), counts in sorted(journal.items())
        ],
        "people": [
            {"option": s, "n": 237, **totals[s], "rankEligible": False} for s in OPTIONS
        ],
        "cases": rows,
        "summary": [
            {"option": k, "n": 16, **groups[k], "rankEligible": False} for k in OPTIONS
        ],
    }


def build(out=None, work=None, n=1):
    watch.build()
    meta = {
        "rankEligible": False,
        "script": digest(script()),
        "tactics": sha(TACTICS.read_bytes()),
        "code": sha(Path(__file__).read_bytes()),
        "source": sha((watch.PUBLIC / "evidence.json").read_bytes()),
        "selection": digest(selection()),
    }
    if out is None:
        old = json.loads((PUBLIC / "evidence.json").read_bytes())
        refs = old.pop("files")
        require(old == meta, "old experiment")
        for (f, count, h), (target, size) in zip(
            refs,
            (
                ("all.csv.gz", 948),
                ("parties.csv", 32),
                ("people.csv", 4),
                ("cases.csv", 64),
                ("summary.csv", 4),
            ),
            strict=True,
        ):
            require(
                f == target
                and count == len(data(PUBLIC / f)) == size
                and sha((PUBLIC / f).read_bytes()) == h,
                "different field",
            )
        return
    require(
        work is not None
        and not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve()),
        "external outputs",
    )
    parents = {
        k: Path(t) for k, t in json.loads((work / "roots.json").read_bytes()).items()
    }
    sel = defaultdict(list)
    for t in data(watch.PUBLIC / "changes.csv.gz"):
        sel[t["arm"], t["version"]].append(t)
    table = assess(run(work / "decisions", parents, n, sel))
    out.mkdir()
    meta["files"] = [save(out, k, t, compress=k == "all") for k, t in table.items()]
    (out / "evidence.json").write_bytes(encode(meta))
    print(meta["files"])


if __name__ == "__main__":
    if len(sys.argv) == 1:
        build()
    else:
        build(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
