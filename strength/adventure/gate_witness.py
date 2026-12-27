"""A defender cannot select an inactive target solely from hidden HP recovery."""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure import gate_recovery as prior
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.continuity_edition import install, opened, seal
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

PUBLIC = ROOT / "docs/work-notes/gate-witness-20261227"


def wait(parent, w):
    files = opened(parent)
    # A natural awakening by itself reveals no action to anyone. Ordinary
    # visibility still applies after a creature sits up or starts to move.
    install(
        files,
        prior.field.prior.old.TURNS,
        [
            (
                "healAmount(a,1);recovered.add(id);",
                "healAmount(a,1);a.quietWake=true;recovered.add(id);",
            ),
            (
                "if(choice.kind==='wait')return true;",
                """if(choice.kind==='wait')return true;
    if(a.quietWake&&a.prone&&rescue.speed(i)>0){
        record({action:'visible-recovery',id:ids[i],sourceRef:ref('Prone')});a.quietWake=false;
    }""",
            ),
            (
                "&&npcSees(r,i)&&pcOverlaps(i,next",
                "&&!day.party[i].quietWake&&npcSees(r,i)&&pcOverlaps(i,next",
            ),
            (
                "blockers.find(i=>able(day.party[i])&&npcSees",
                "blockers.find(i=>able(day.party[i])&&!day.party[i].quietWake&&npcSees",
            ),
            (
                "filter(t=>npcSees(r,t.i)&&able(day.party[t.i])",
                "filter(t=>npcSees(r,t.i)&&!day.party[t.i].quietWake&&able(day.party[t.i])",
            ),
            (
                "const a=day.party[i],d=distance(r.point,pcPoint(i)),melee=",
                """const a=day.party[i];
    need(!a.quietWake,'premature targeting');
    const d=distance(r.point,pcPoint(i)),melee=""",
            ),
        ],
    )
    install(
        files,
        prior.field.prior.R,
        [
            (
                "binding.fireAtFallen||able(day.party[i])",
                "binding.fireAtFallen||able(day.party[i])&&!day.party[i].quietWake",
            )
        ],
    )
    return seal(w, files)


def simulate(w, n, parents, selection):
    require(1 <= n <= 16 and not w.resolve().is_relative_to(ROOT.resolve()), "external")
    w.mkdir(exist_ok=True, parents=True)
    runner = w / "later.mjs"
    runner.write_text(prior.observer())
    tasks = []
    ref = {}
    for arm in prior.field.SOURCES:
        for ed in ("MM", "XMM"):
            base = prior.field.patch(parents[arm], w, arm, ed)
            code = wait(prior.branch(base, w), w)
            for q in selection:
                if q["version"] != ed or q["arm"] != arm:
                    continue
                arg = [
                    {
                        "seed": int(q["seed"]),
                        "choice": "hurry" if q["pace"] == "fast" else "ordinary",
                        "plan": "wake",
                        "policy": "observe",
                        "detail": True,
                    }
                ]
                key = digest([code.name, digest(prior.observer()), arg])
                target = w / (key + ".json")
                require(key not in ref, "duplicate patient")
                ref[key] = (q, target)
                if not target.exists():
                    tasks.append(
                        Job(
                            key,
                            [
                                *prior.field.prior.NODE,
                                str(runner),
                                str(code),
                                json.dumps(arg),
                            ],
                            timeout=300,
                        )
                    )
    bad = []
    for j in range(0, len(tasks), n):
        for rec in run_jobs(tasks[j : j + n], n):
            if rec.error or rec.exitcode or rec.timed_out or rec.stdout_truncated:
                bad.append([rec.key, rec.stderr.decode(errors="replace")[:600]])
            else:
                ref[rec.key][1].write_bytes(encode(json.loads(rec.stdout)))
        require(not bad, str(bad[:1]))
        if j % (5 * n) == 0:
            print(j, len(tasks), flush=True)
    return [(q, json.loads(path.read_bytes())) for q, path in ref.values()]


def group(rows):
    fixed = {
        (q["arm"], q["version"], q["pace"], int(q["seed"])): q
        for q in data(prior.PUBLIC / "steps.csv.gz")
        if q["plan"] == "wake"
    }
    answers = []
    seen = set()
    report = defaultdict(Counter)
    for source, x in rows:
        arm, ver, pace = source["arm"], source["version"], source["pace"]
        key = arm, ver, pace, int(source["seed"])
        require(key in fixed and key not in seen, "unpaired recovery")
        seen.add(key)
        f = fixed[key]
        require(
            f["prefix"] == x["prefix"]
            and f["init"] == x["init"] == source["initiative"]
            and x["seed"] == key[3]
            and x["plan"] == "wake"
            and x["initialDead"] == source["deadBy"]
            and x["unknown"] == 0
            and x["waiters"] == int(f["waiters"])
            and x["gains"] <= x["waiters"]
            and x["at"] >= x["start"]
            and int(source["withdrawn"]) <= x["out"] <= x["entry"]
            and not x["rankEligible"],
            "different histories",
        )
        count = report[arm, ver, pace]
        gain = x["out"] - int(source["withdrawn"])
        count.update(
            n=1,
            before=int(source["withdrawn"]),
            earlier=int(f["out"]) - int(source["withdrawn"]),
            extra=gain,
            gained=int(x["out"] > int(f["out"])),
            lost=int(x["out"] < int(f["out"])),
            first=x["firstDead"],
            oldLoss=int(f["dead"]) - x["firstDead"],
            newLoss=x["dead"] - x["firstDead"],
            awake=x["awake"],
            gains=x["gains"],
            firstGains=int(f["gains"]),
            later=x["at"] - x["start"],
            changed=int(x["game"] != f["game"]),
        )
        answers.append(
            {
                "arm": arm,
                "version": ver,
                "pace": pace,
                "seed": x["seed"],
                "start": x["start"],
                "stop": x["at"],
                "oldGame": f["game"],
                "game": x["game"],
                "prefix": x["prefix"],
                "before": source["withdrawn"],
                "original": f["out"],
                "actual": x["out"],
                "entry": x["entry"],
                "loss": x["dead"] - x["firstDead"],
                "gains": x["gains"],
                "end": x["reason"],
                "rankEligible": False,
            }
        )
    require(set(fixed) == seen and len(seen) == 237, "missing opening")
    summary = [
        {"arm": a, "version": v, "pace": p, **block, "rankEligible": False}
        for (a, v, p), block in sorted(report.items())
    ]
    return {"changes": answers, "summary": summary}


def build(out=None, work=None, n=1):
    prior.build()
    meta = {
        "source": sha((prior.PUBLIC / "evidence.json").read_bytes()),
        "code": sha(Path(__file__).read_bytes()),
        "rankEligible": False,
    }
    if out is None:
        stored = json.loads((PUBLIC / "evidence.json").read_text())
        refs = stored.pop("tables")
        require(stored == meta, "changed criteria")
        for (file, size, h), (name, count) in zip(
            refs, (("changes.csv.gz", 237), ("summary.csv", 8)), strict=True
        ):
            require(
                file == name
                and size == count
                and sha((PUBLIC / file).read_bytes()) == h
                and len(data(PUBLIC / file)) == size,
                "drift",
            )
        return
    require(
        work is not None
        and not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve()),
        "external result",
    )
    root = work / "roots.json"
    require(root.is_file(), "rebuild gate_recovery here first")
    parents = {k: Path(v) for k, v in json.loads(root.read_bytes()).items()}
    tab = group(simulate(work / "waiting", n, parents, prior.cases()))
    out.mkdir()
    meta["tables"] = [save(out, k, v, compress=k == "changes") for k, v in tab.items()]
    (out / "evidence.json").write_bytes(encode(meta))
    print(meta["tables"])


if __name__ == "__main__":
    if len(sys.argv) == 1:
        build()
    else:
        build(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
