"""Replay earned weighted openings. Time from ready cards through validated block receipts."""

import json
import lzma
import shutil
import sys
import time
from pathlib import Path

import fixed
import paired
from milestones import replace

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT, checksum

PHASE = "after"
STAMP = "sampling-research-1"
UNIT = 60000
N = 2048
B = 64
ROSTER = tuple(range(16))
RESERVE = (98, 99)
SUBJECTS = paired.SUBJECTS
FROZEN = ROOT / "docs/work-notes/panel-20261229/results.json.xz"


def data(path):
    return json.loads(lzma.decompress(path.read_bytes()))


def public(root):
    return {arm: root / arm for arm in ["base", "paid"]}


def reference(bundle):
    return {
        (r["proof"]["identity"], r["proof"]["level"], r["proof"]["arm"] or "base"): r
        for r in bundle["entries"]
    }


def code(program, temp):
    fixed.validate(program)
    out = temp / program.name
    if out.exists():
        shutil.copytree(program, out, dirs_exist_ok=True)
    else:
        shutil.copytree(program, out)
    original = (program / "function_vector_driver.mjs").read_text()
    txt = replace(
        original, "const scores=[];", "const started=performance.now(),scores=[];"
    )
    txt = replace(
        txt,
        "const sums=[],paths=[]",
        "const compare=performance.now(),blocks=[],sums=[],paths=[]",
    )
    txt = replace(
        txt,
        "const row=run(policy,seat,i,spec.seed);",
        """const row=run(policy,seat,i,spec.seed);
      const u=row[0]*60000,units=Math.round(u);
      if(units<0||units>60000||Math.abs(u-units)>1e-7)throw Error("unreviewed outcome denominator");
      if(i%64===0)blocks.push(0);
      blocks[blocks.length-1]+=units;""",
    )
    txt = replace(
        txt,
        "mean:sums.map(",
        "blocks,ms:[compare-started,performance.now()-compare],mean:sums.map(",
    )
    txt = replace(
        txt,
        "console.log(JSON.stringify(supplied.jobs?supplied.jobs.map(evaluate):evaluate({})));",
        """process.stdout.write(JSON.stringify(supplied.jobs.map(evaluate)));""",
    )
    txt = replace(
        txt, "fs.readFileSync(0,'utf8')", "fs.readFileSync(process.argv[2],'utf8')"
    )
    filename = out / "measure.mjs"
    filename.write_text(txt)
    return filename


def anchors(root, ids):
    out = []
    for i in ids:
        for arm, origin in root.items():
            sequence = sorted((origin / "packets").glob(f"{i:02}-??.gz"))
            require(
                len(sequence) in (0, 20) and (arm != "base" or len(sequence) == 20),
                "partial career",
            )
            out.extend((i, arm, x) for x in sequence)
    return out


def observed_cost(paths, ids, archive, target, tag, budgets=None, workers=16):
    require(1 <= workers <= 16, "physical cores")
    require(
        target.resolve().is_relative_to(Path("/tmp"))
        and not target.exists()
        and shutil.disk_usage(Path.home()).free > 317 << 30
        and shutil.disk_usage("/tmp").free > 10 << 30,
        "fresh scratch and headroom required",
    )
    target.mkdir(parents=True)
    order = anchors(paths, ids)
    book = reference(archive)
    tasks = []
    runtimes = {}
    tracker = {}
    assignments = []
    start = time.perf_counter()
    for i, arm, packet in order:
        q = paired.read(packet)
        role = "reference" if i == 99 else "candidate"
        key = q["name"]
        lv = q["lv"]
        runtime, req = fixed.kit(paths[arm], q, PHASE)
        signature = checksum(packet)
        require(
            book[key, lv, arm]["proof"]["source"] == signature,
            "different starting cards",
        )
        if runtime not in runtimes:
            runtimes[runtime] = code(runtime, target / "code")
        for row in req["jobs"]:
            size = N if budgets is None else budgets[key, lv]
            require(
                size in (64, 128, 256, 512, 1024, 2048) and size % B == 0,
                "partial block",
            )
            row["samples"] = size
        require(
            [(j["task"], j["team"], j["seed"]) for j in req["jobs"]]
            == paired.coordinate(lv),
            "day/seed mismatch",
        )
        file = target / (arm + "-" + packet.stem + ".json")
        file.write_bytes(encode(req))
        tracker[file.stem] = (i, key, arm, lv, req, role, signature)
        tasks.append(
            Job(
                file.stem,
                ["node", "--v8-pool-size=1", str(runtimes[runtime]), str(file)],
                timeout=600,
                env={"UV_THREADPOOL_SIZE": "1"},
            )
        )
    ready = time.perf_counter()
    report = []
    # Mix first and last jobs to avoid aliasing the long T4 stragglers.
    tasks.sort(key=lambda t: (-tracker[t.key][3], t.key))
    sent = 0
    for pos in range(0, len(tasks), 80):
        for r in run_jobs(tasks[pos : pos + 80], workers):
            if r.error or r.timed_out or r.exitcode or r.stdout_truncated:
                raise ValueError(
                    (r.key, r.error, r.stderr.decode(errors="replace")[-460:])
                )
            i, name, arm, lv, req, role, source = tracker[r.key]
            series = []
            for j, answer, approved in zip(
                req["jobs"],
                json.loads(r.stdout),
                book[name, lv, arm]["rows"],
                strict=True,
            ):
                obj = answer["seats"][role]
                screen, run = obj["ms"]
                m = obj["blocks"]
                require(
                    (
                        answer["seed"],
                        answer["training_seed"],
                        answer["screen"],
                        answer["samples"],
                    )
                    == (j["seed"], 290117, 160, j["samples"]),
                    "different simulation",
                )
                require(
                    (j["task"], j["team"], j["seed"])
                    == (approved["day"], approved["team"], approved["seed"]),
                    "coordinate",
                )
                require(
                    [obj["policy"], obj.get("routePolicy")]
                    == approved["actions"][2][:2],
                    "leaked strategy or different inputs",
                )
                require(
                    len(m) * B == j["samples"]
                    and abs(sum(m) / UNIT / j["samples"] - obj["mean"][0]) < 2.0e-10,
                    "changed scored deliveries",
                )
                if j["samples"] == N:
                    if tag == "held":
                        require(
                            obj["mean"][0] == approved["published"],
                            "new identity did not match signed cost",
                        )
                    else:
                        require(
                            sum(m) == approved["sum"][2]
                            and obj["mean"][:13] == approved["metrics"][2]
                            and obj.get("costs", {}) == approved["actions"][2][2],
                            "non-identical full-budget comparison",
                        )
                series.append(m)
                sent += j["samples"]
                assignments.append((screen, run))
            report.append([i, lv, arm, source, series])
        print(
            tag,
            min(pos + 80, len(tasks)),
            len(tasks),
            round(time.perf_counter() - start, 3),
            flush=True,
        )
    report.sort(key=lambda q: (q[0], q[1], q[2]))
    result = {"tag": tag, "rows": report, "rankEligible": False, "version": STAMP}
    (target / "blocks.xz").write_bytes(lzma.compress(encode(result), preset=1))
    require(data(target / "blocks.xz") == result, "round-trip")
    receipt = {
        "label": tag,
        "first": min(ids),
        "last": max(ids),
        "workers": workers,
        "programs": len(runtimes),
        "jobs": len(tasks),
        "confirm": sent,
        "elapsed": time.perf_counter() - start,
        "setup": ready - start,
        "kernelScreen": sum(x for x, y in assignments) / 1000,
        "kernelPlay": sum(y for x, y in assignments) / 1000,
        "proof": digest(report),
        "rankEligible": False,
    }
    (target / "timing.json").write_bytes(encode(receipt))
    print(tag, receipt["elapsed"], flush=True)
    return result, receipt


if __name__ == "__main__":
    src, tmp = map(Path, sys.argv[1:3])
    observed_cost(public(src), (*ROSTER, *RESERVE), data(FROZEN), tmp, "signed")
    print("complete")
