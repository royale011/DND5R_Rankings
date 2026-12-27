"""Measure a whole L20 departure, including parties not reaching the inner room."""

import json
import sys
import time
from pathlib import Path

from strength.adventure import bell_results as previous
from strength.adventure import bell_trials as bell
from strength.adventure import ritual_pickup as custody
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode, verify_bundle
from strength.storage import ROOT


def build(out, arm="full", mode="chapter"):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external build")
    out.mkdir(parents=True, exist_ok=True)
    old = bell.prior.public()
    clock = previous.public()
    parent = bell.old.trial.base.dismantle_edition.build(out)
    entry = bell.old.trial.edition(out, parent, "finish", mode)
    squad = bell.old.sides.edition(out, entry, arm, None)
    prepare = custody.edition(out, squad.name)
    exe = bell.child.edition(out, prepare)
    require(
        old["programs"][f"{arm}/finish/{mode}"] == squad.name
        and old["children"][squad.name] == prepare.name,
        "unfamiliar chapter",
    )
    require(
        clock["runs"][arm + "-sight"][0][bell.old.READINGS.index(mode)] == exe.name,
        "unverified controller",
    )
    return exe


def cases(plan="observe"):
    return [
        q
        for q in bell.inputs("sight", {s for group in bell.old.trial.SEEDS.values() for s in group})
        if q["npcPolicy"] == "rotten-fate"
        and q["strategy"] == "switch"
        and q["attention"] == plan
        and q["rescue"] == "late"
    ]


def measure(out, src, arm, mode, workers, width):
    import base64
    import gzip

    from strength.physical_workers import Job, run_jobs

    orig = {int(v["seed"]): v for v in data(bell.prior.PUBLIC / "approach.csv") if v["arm"] == arm}
    table = {
        int(v["seed"]): v
        for v in data(previous.PUBLIC / "scenes.csv.gz")
        if v["arm"] == arm
        and v["enemy"] == "rotten-fate"
        and v["info"] == "observe"
        and v["mode"] == "switch"
        and v["plan"] == "sight"
    }
    qs = cases()
    require(
        len(qs) == len(orig) == 144 and len(table) == sum(int(v["entered"]) for v in orig.values()),
        "wrong scope",
    )
    work = out / ("trace-" + arm + "-" + mode + "-" + str(width))
    work.mkdir()
    # Emit at most one tiny receipt to stdout. Keep the exact original rows in the job directory.
    launcher = out / "call.mjs"
    if not launcher.exists():
        launcher.write_text("""import {pathToFileURL} from 'node:url';
import {writeFileSync} from 'node:fs';
const [prog,file,request]=process.argv.slice(2);
const lines=[];
process.argv.splice(1,process.argv.length-1,prog,request);
console.log=(x)=>lines.push(JSON.parse(x));
await import(pathToFileURL(prog));
if(lines.length!==JSON.parse(request).length)throw Error("wrong trial count");
writeFileSync(file,JSON.stringify(lines),{flag:"wx"});
""")
    jobs = [
        Job(
            str(i),
            [
                "node",
                "--v8-pool-size=1",
                str(launcher),
                str(src / "adventure/chime_target.mjs"),
                str(work / f"{i}.json"),
                json.dumps(qs[i : i + width]),
            ],
            timeout=420,
        )
        for i in range(0, len(qs), width)
    ]
    t = time.perf_counter()
    completed = run_jobs(jobs, workers)
    wall = time.perf_counter() - t
    values = []
    for r in completed:
        require(
            r.exitcode == 0 and not r.error and not r.timed_out,
            r.stderr.decode(errors="replace")[-410:],
        )
        values.extend(
            json.loads(gzip.decompress(base64.b64decode(v, validate=True)))
            for v in json.loads((work / (r.key + ".json")).read_bytes())
        )
    require(len(qs) == len(values), "incomplete")
    for q, v in zip(qs, values, strict=True):
        k = q["seed"]
        require(
            q == v["q"] and int(v["entered"]) == int(orig[k]["entered"]) and not v["rankEligible"],
            "changed entry",
        )
        if v["entered"]:
            if mode == "chapter":
                require(
                    v["witness"] == table[k]["trace"]
                    and digest(v["defense"]) == table[k]["proof"]
                    and int(v["won"]) == int(table[k]["won"]),
                    "different outcome",
                )
            previous.check.audit(v, arm, mode)
        else:
            require(v["witness"] == orig[k]["trace"], "different approach")
    verify_bundle(src, src.name)
    row = {
        "role": arm,
        "mode": mode,
        "count": len(qs),
        "entered": len(table),
        "width": width,
        "workers": workers,
        "program": src.name,
        "inputs": digest(qs),
        "trace": digest(values),
        "seconds": round(wall, 5),
        "sum": round(sum(v.elapsed for v in completed), 6),
        "size": len(encode(values)),
        "rankEligible": False,
    }
    print(arm, mode, width, wall, len(table), row["trace"][:9], flush=True)
    return row


def main(out, arms, widths, n=16):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16,
        "external",
    )
    out.mkdir()
    summary = []
    for arm in arms:
        root = build(out / "episodes", arm)
        for width in widths:
            row = measure(out, root, arm, "chapter", n, width)
            require(
                all(r["trace"] == row["trace"] for r in summary if r["role"] == arm),
                "order or batch effect",
            )
            summary.append(row)
            (out / "measure.json").write_bytes(encode(summary))


if __name__ == "__main__":
    main(
        Path(sys.argv[1]),
        sys.argv[2].split(","),
        [int(n) for n in sys.argv[3].split(",")],
        int(sys.argv[4]),
    )
