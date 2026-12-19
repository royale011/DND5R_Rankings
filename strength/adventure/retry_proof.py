"""Two open questions: certain failure at a bar, and the price of leaving on a successful cast."""

import argparse
import gzip
import json
from pathlib import Path

from strength.physical_workers import Job, run_jobs

from . import passage_score as grant
from . import retry_local as native
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, write
from .validation import digest, encode, verify_bundle


def entries(path):
    return list(map(json.loads, path.read_bytes().splitlines()))


def save(p, rows):
    write(p, b"".join(encode(x) + b"\n" for x in rows))


def bar(root, out, workers):
    base = root / "1E" / "previous" / "actual"
    old = native.pitched(base / native.stone.FRONT, "usual")
    files = {k: (old / k).read_bytes() for k in verify_bundle(old, old.name)}
    key = "adventure/mountain_turns.mjs"
    install(
        files,
        key,
        [
            (
                "Number.isInteger(fields.face))failedPush.set",
                "(Number.isInteger(fields.face)||fields.certain))failedPush.set",
            ),
            (
                "exhausted:fields.face===20",
                "exhausted:!!fields.certain||fields.face===20",
            ),
            (
                "      const face=choice.main==='unbar'?null:day.rd[i].die(20)",
                """      if(choice.main==='force-door' && 20+a.p.stat[0]<20)
        return {passed:false,face:null,certain:true,modifier:a.p.stat[0],ability:'Strength'};
      const face=choice.main==='unbar'?null:day.rd[i].die(20)""",
            ),
        ],
    )
    folder = seal(base, files)
    jobs = [
        {"seed": d["seed"], "style": "certain"}
        for d in entries(root / "1E/usual.jsonl")
        if any(a[2] == "force-door" for a in d["attempts"])
    ]
    runs = native.stone_days.jobs(
        [*native.stone_days.NODE, str(HERE / "retry_mountain.mjs"), str(folder)],
        jobs,
        workers,
        2,
    )
    require(
        all(
            len(x["attempts"]) and all(v[3] is None for v in x["attempts"])
            for x in runs
        ),
        "rolled impossible push",
    )
    save(out / "bar.jsonl", runs)
    return {"edition": folder.name, "jobs": digest(jobs), "result": digest(runs)}


def script():
    files = native.workshop()
    script = files["driver.mjs"].decode().split("for (const q of JSON.parse(jobs))")[0]
    require(
        script.count("function run(q, order)") == 1
        and script.count("        attempt();") == 2,
        "different procedure",
    )
    script = script.replace(
        "function run(q, order)", "function run(q, order, immediate)"
    ).replace(
        "      case 'work':\n        attempt();",
        "      case 'work':\n        if (attempt() && immediate) move();",
    )
    require("if (attempt() && immediate) move();" in script, "missing exit")
    script = script.replace(
        "return {observation,decisions};", "return {observation,points,decisions};"
    )
    files["driver.mjs"] = (
        script
        + """
for (const {q,mode,file} of JSON.parse(jobs)) {
  const main=run(q,mode,false);
  const witness=run(q,mode,true);
  const output={q,mode,main,witness};
  writeFileSync(file,gzipSync(JSON.stringify(output)),{flag:'wx'});
  console.log(digest(output));
}
"""
    ).encode()
    return files


def selected(sources):
    for arm, rows in sorted(sources.items()):
        for x in rows:
            for mode, b in x["result"].items():
                # A real first success is required for this particular
                # intervention. No retrospective last-failed-cast choice.
                if b["goal"]["disabled"] and not b["withdrawal"]["all"]:
                    yield arm, x["q"], mode, b


def verify_branch(q, mode, original, row):
    require(row["q"] == q and row["mode"] == mode, "wrong attempt")
    main, probe = row["main"], row["witness"]
    before = main["observation"]
    require(
        before["tape"] == original["tape"]
        and before["objective"] == original["goal"]
        and before["withdrawal"] == original["withdrawal"]
        and main["decisions"] == original["decisions"],
        "changed history",
    )
    earned = grant.inspect(q, main)
    evidence = grant.inspect(q, probe)
    require(earned["workshop"] and not earned["retreat"], "different fork")
    point = grant.same_state("advance", main, probe)
    grant.verify_order("advance", point, probe, True)
    return grant.compatible(earned, evidence)


def acts(root, out, workers):
    src = root / "4D"
    app = seal(out, script())
    version = {k: v for k, v, _, _ in json.loads((src / "seal.json").read_bytes())}
    cases = list(selected({k: entries(src / (k + ".jsonl")) for k in version}))
    tasks = []
    paths = []
    for i, (arm, q, mode, _) in enumerate(cases):
        path = out / f"movement-{i}.gz"
        paths.append(path)
        target = src / "bases/workshop_exit" / version[arm]
        require(target.is_dir(), "missing workshop")
        tasks.append(
            Job(
                str(i),
                [
                    *native.stone_days.NODE,
                    str(app / "driver.mjs"),
                    str(target),
                    json.dumps([{"q": q, "mode": mode, "file": str(path)}]),
                ],
                timeout=240,
                env={"UV_THREADPOOL_SIZE": "1"},
            )
        )
    for r in run_jobs(tasks, workers):
        require(
            r.exitcode == 0
            and not r.error
            and not r.timed_out
            and not r.stdout_truncated,
            str(r.stderr[:200]),
        )
    rows = []
    additional = 0
    for i, ((arm, q, mode, actual), path) in enumerate(zip(cases, paths, strict=True)):
        x = json.loads(gzip.decompress(path.read_bytes()))
        additional += verify_branch(q, mode, actual, x)
        rows.append(x)
    save(out / "immediate.jsonl", rows)
    print("verified", len(rows), "extra", additional, flush=True)
    return {"program": app.name, "jobs": digest(cases), "result": digest(rows)}


def run(root, out, workers):
    require(not out.is_relative_to(ROOT) and not out.exists(), "fresh external output")
    out.mkdir(parents=True)
    barrier = bar(root, out, workers)
    print("bar", barrier, flush=True)
    exercise = acts(root, out, workers)
    write(out / "seal.json", encode({"bar": barrier, "exit": exercise}))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.source.resolve(), a.out.resolve(), a.workers)
