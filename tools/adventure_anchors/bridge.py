"""Replay the same 4C departures, with deterministic per-scenario resumable audit batches."""

import json
import sys
import time
from pathlib import Path

from strength.adventure import continuity_column as camp
from strength.adventure import continuity_faces as faces
from strength.adventure import continuity_report as reports
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode, verify_bundle
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT, checksum

HERE = Path(__file__).parent
BASE = {
    "camp": "e50c23bdafe1937b6976cb87599f0e20db53bd339fc18aa9be4613fb80889450",
    "old": "4977874cfad0cfd2ede11f58c7398bf2d25ffa8f041555cf424f1205c5e35f86",
}


def prepare(root):
    require(not root.resolve().is_relative_to(ROOT.resolve()), "outside")
    root.mkdir(parents=True, exist_ok=True)
    reports.public()
    for label, token in BASE.items():
        if not (root / token).exists():
            require(camp.build(root, label == "camp").name == token, "different opening")
        verify_bundle(root / token, token)
    return {k: root / v for k, v in BASE.items()}


def index(prog):
    manifest = json.loads((prog / "column.json").read_bytes())
    p = prog.parent / manifest["parent"]
    n = p.parent / json.loads((p / "t5.json").read_bytes())["base"]
    for pth in (prog, p, n):
        verify_bundle(pth, pth.name)
    return prog.name, p.name, n.name, manifest.get("openingSource", p.name)


def requests():
    index = {}
    for group in (camp, faces):
        for case in group.questions():
            index[digest(case)] = case
    return list(index.values())


def driver(path, source, detail):
    script = (source / "continuity_column.mjs").read_text()
    program = """import {pathToFileURL} from 'node:url';
import {join} from 'node:path';
const root=process.argv[3];
const load=name=>import(pathToFileURL(join(root,name+'.mjs')));
const {openColumn}=await load('evacuation_column');
const {driveColumn}=await load('evacuation_column_policy');
""" + script.replace("import {openColumn} from './evacuation_column.mjs';", "").replace(
        "import {driveColumn} from './evacuation_column_policy.mjs';", ""
    )
    if detail:
        program = program.replace(
            "  return {q,order,t,price,",
            """  const hash=createHash("sha256");
  const addresses=JSON.parse(process.argv[4]);
  function record(value){
    let row=JSON.stringify(value);
    for(const [i,name]of addresses.entries())row=row.replaceAll(name,'<bundle-'+(i===3?1:i)+'>');
    hash.update(String(row.length)+':'+row);
  }
  record(a.session.verificationHeader());
  for(const row of history)record(row);
  record([a.session.totals(),r,a.contract(),copy(),a.session.assessment()]);
  console.log(JSON.stringify([history.length,hash.digest('hex')]));
  return {q,order,t,price,""",
        )
    path.write_text(program)
    return path


def batch(programs, folder, detail, inputs, source, workers=16):
    folder.mkdir(parents=True, exist_ok=True)
    require(not folder.resolve().is_relative_to(ROOT.resolve()), "outside repository")
    runner = driver(folder / "one.mjs", source, detail)
    ids = {k: index(p) for k, p in programs.items()}
    commands = []
    for i, (label, q) in enumerate(inputs):
        commands.append(
            Job(
                str(i),
                [
                    "node",
                    "--v8-pool-size=1",
                    str(runner),
                    encode([q]).decode(),
                    str(programs[label]),
                    encode(ids[label]).decode(),
                ],
                timeout=260,
            )
        )
    out = []
    stamp = digest([ids, inputs, checksum(runner)])
    for start in range(0, len(commands), workers * 2):
        group = commands[start : start + workers * 2]
        log = folder / f"batch{start}.json"
        if log.exists():
            require(detail, "repeat a timing batch in a new folder")
            before = json.loads(log.read_bytes())
            require(
                before["key"] == stamp and digest(before["data"]) == before["sha"],
                "incomplete group",
            )
            out.append(before["data"])
            continue
        tic = time.perf_counter()
        execution = run_jobs(group, workers)
        wall = time.perf_counter() - tic
        results = []
        for i, entry in enumerate(execution, start):
            require(
                entry.key == str(i)
                and entry.exitcode == 0
                and not (entry.timed_out or entry.stdout_truncated or entry.error),
                (i, entry.stderr.decode(errors="replace")[-680:]),
            )
            rows = list(map(json.loads, entry.stdout.splitlines()))
            label, q = inputs[i]
            require(
                len(rows) == 1 + int(detail)
                and rows[-1]["q"] == q
                and rows[-1]["rankEligible"] is False,
                "wrong branch",
            )
            results.append([label, round(entry.elapsed, 7), rows[-1], rows[0] if detail else None])
        body = {"at": start, "wall": round(wall, 7), "results": results}
        out.append(body)
        tmp = log.with_suffix(".part")
        tmp.write_bytes(encode({"key": stamp, "data": body, "sha": digest(body)}))
        tmp.replace(log)
        print(start, len(group), round(wall, 3), flush=True)
    return {"programs": ids, "runner": checksum(runner), "batches": out, "proof": stamp}


def book(run):
    return {
        (k, digest(r["q"])): (r, proof) for q in run["batches"] for k, _, r, proof in q["results"]
    }


def validate(run):
    values = book(run)
    q = list(reports.verify()["columns"].items())
    for k, target in q:
        name, label = k.split("/")
        source = camp if name == "column" else faces
        rows = [values[label, digest(r)][0] for r in source.questions()]
        require(
            digest({"program": BASE[label], "results": rows}) == target,
            ("changed signed column", k),
        )
    return values


def audit(progs, dst, plain, reference=None):
    jobs = [(k, q) for q in requests() for k in BASE]
    trial = batch(progs, dst, True, jobs, plain)
    current = validate(trial)
    if reference:
        expected = validate(json.loads((reference / "result.json").read_bytes()))
        for k, after in current.items():
            require(expected[k] == after, ("changed transcript", k, expected[k][1], after[1]))
    (dst / "result.json").write_bytes(encode(trial))
    print(len(current), sum(v[1][0] for v in current.values()), digest(list(current.values())))


if __name__ == "__main__":
    root, dest = map(Path, sys.argv[1:3])
    original = prepare(root)
    audit(original, dest, original["camp"])
