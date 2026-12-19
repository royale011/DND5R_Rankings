"""Paired control: isolate only the added attacks against helpless targets."""

import csv
import json
import sys
from pathlib import Path
from statistics import fmean

from strength.adventure import seagrow_blackout as engine
from strength.adventure import seagrow_blackout_report as stats
from strength.adventure.aid_edition import seal
from strength.adventure.cove_eye_edition import install
from strength.adventure.departure.routine_runner import load, save
from strength.adventure.field_profiles import require
from strength.adventure.live_pilot import encode, sha
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

HERE = Path(__file__).parent


def derive(parent, root):
    body = engine.aftermath_edition.files(parent)
    install(
        body,
        engine.TURNS,
        [
            ("  function enemyTurn(", "  const fireDice=new Dice(seed^0xf0b431a5);\n  function enemyTurn("),
            (
                "const a=day.party[t.i],face=day.r.die(20),bonus=drake?",
                "const rng=downed?fireDice:day.r;const a=day.party[t.i],face=rng.die(20),bonus=drake?",
            ),
            ("second=edge?day.r.die(20):null;", "second=edge?rng.die(20):null;"),
            ("part(type,day.r.sum(n,4)+(drake?2:1))", "part(type,rng.sum(n,4)+(drake?2:1))"),
            ("part('fire',day.r.sum(n,6))", "part('fire',rng.sum(n,6))"),
        ],
    )
    return seal(root, body).name


def driver():
    original = (engine.HERE / "seagrow_blackout.mjs").read_text()
    start, sep, _ = original.partition("function run(index) {")
    require(bool(sep), "different runner")
    return (
        start
        + """
const requests=JSON.parse(readFileSync(resolve(root,'requests.json')));
const batch=[];
for(let j=part;j<requests.length;j+=n){
  const [index,arm]=requests[j];
  batch.push({index,arm,roll:replay(index,'fuel',arm==='fuelFresh')});
}
writeFileSync(file,JSON.stringify(batch),{flag:'wx'});
"""
    ).encode()


def wanted(raw):
    return [
        [r["index"], arm]
        for r in raw["results"]
        for arm in ("fuel", "fuelFresh")
        if arm in r and r[arm]["swings"]
    ]


def check(raw, rows):
    all_requests = wanted(raw)
    require([[r["index"], r["arm"]] for r in rows] == all_requests, "wrong or duplicate snake interventions")
    for r in rows:
        base = raw["results"][r["index"]]
        x, y = base[r["arm"]], r["roll"]
        stats.validate(y, base["baseline"])
        require(
            y["firstBite"] == x["firstBite"]
            and y["swings"]
            and y["mode"] == "fuel"
            and x["reroll"] == y["reroll"]
            and not y["cutoff"],
            "first added attack changed",
        )
    lookup = {(x["index"], x["arm"]): x["roll"] for x in rows}
    metrics = []
    groups = {}
    for opening, rec in zip(engine.inputs(), raw["results"], strict=True):
        prev = stats.expand(rec, opening)
        for mode in ("fuel", "fuelFresh"):
            k = mode if mode in rec else "fuel"
            a = prev[mode]
            b = lookup.get((rec["index"], k), a)
            require((b is not a) == bool(a["swings"]), "dropped first hit")
            case = (opening["panel"], mode, opening["key"])
            groups.setdefault(case, []).append((a, b))
    for (tag, mode, key), pairs in sorted(groups.items()):
        for label in ("gift", "life", "seat", "peers", "allHome"):
            group = lambda pairs, i, label=label: 100 * fmean(stats.outcome(z[i])[label] for z in pairs)
            if key == "reference":
                continue
            ref = groups[tag, mode, "reference"]
            old, new = (group(pairs, i) - group(ref, i) for i in (0, 1))
            metrics.append(
                dict(
                    panel=tag,
                    mode=mode,
                    role=key,
                    metric=label,
                    n=len(pairs),
                    shared=old,
                    independent=new,
                    difference=new - old,
                    changed=sum(stats.outcome(a)[label] != stats.outcome(b)[label] for a, b in pairs),
                    changedRef=sum(stats.outcome(a)[label] != stats.outcome(b)[label] for a, b in ref),
                )
            )
    return metrics


def run(base, data, root, workers):
    require(not root.is_relative_to(ROOT) and not base.is_relative_to(ROOT), "use isolated scratch")
    root.mkdir()
    raw = load(data)
    require(raw["paths"] == stats.PATHS, "wrong inputs")
    paths = {k: derive(base / name, root) for k, name in raw["paths"].items()}
    (root / "openings.json").write_bytes(encode(dict(records=engine.inputs(), paths=paths)))
    (root / "requests.json").write_bytes(encode(wanted(raw)))
    script = root / "branch.mjs"
    script.write_bytes(driver())
    for job in run_jobs(
        [
            Job(
                str(i),
                ("node", "--v8-pool-size=1", str(script), str(root), str(i), str(workers)),
                timeout=1700,
            )
            for i in range(workers)
        ],
        workers,
    ):
        require(
            not job.exitcode and not job.error and not job.timed_out,
            str((job.key, job.error, job.stderr.decode(errors="replace")[-650:])),
        )
    rows = sorted(
        [z for i in range(workers) for z in json.loads((root / f"worker-{i}.jsonl").read_bytes())],
        key=lambda x: (x["index"], x["arm"]),
    )
    metrics = check(raw, rows)
    path = root / "fire-dice.csv"
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=metrics[0], lineterminator="\n")
        w.writeheader()
        w.writerows(metrics)
    save(
        root / "fire-dice.json.gz",
        dict(
            rankEligible=False,
            inputs=sha(data.read_bytes()),
            results=rows,
            paths=paths,
            driver=sha(driver()),
            script=sha(Path(__file__).read_bytes()),
            summary=sha(path.read_bytes()),
        ),
    )
    print(len(rows))


if __name__ == "__main__":
    run(*[Path(x).resolve() for x in sys.argv[1:4]], int(sys.argv[4]))
