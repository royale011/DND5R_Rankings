"""Locate old proxies in four full-budget conditions. Do not impute a failed objective."""

import sys
from collections import Counter
from pathlib import Path

import fixed
import paired
from locked import DAYS

from strength.adventure import companion_days as cc
from strength.adventure.chain_catalog import require
from strength.adventure.companion_signals import HIGH, SCENES
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs
from strength.storage import checksum


def replace(text, old, new):
    require(text.count(old) == 1, "unverified observation seam " + old[:50])
    return text.replace(old, new)


def prepare(root, where):
    fixed.validate(root)
    files = {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in root.rglob("*")
        if p.is_file()
    }
    scene = files[SCENES].decode()

    def observe(code, keys):
        payload = (
            "d.w.witness=[" + ",".join("Number(!!(" + k + "))" for k in keys) + "];"
        )
        return replace(scene, code, payload + code)

    # Keep every original short circuit, including the early exit in the fort.
    scene = observe(
        "return out(fraction(entry,withdrawal),0,entry,withdrawal);",
        [
            "entry",
            "withdrawal",
            "withdrawal&&d.choices(all).length<4",
            "withdrawal&&d.party.some(x=>x.dead)",
        ],
    )
    scene = observe(
        "if(!allies&&!d.choices(all).length)return out(Number(entry)/2,0,entry,0);",
        ["entry", "false", "false", "false"],
    )
    scene = observe(
        "return out(fraction(first,second),route,first,second);",
        ["first", "first&&!key", "second&&!otherKey", "route&&!(first&&second)"],
    )
    old = "const orders=document(d,back,quiet?14:18)||b&&d.choices(front).length>0;"
    scene = replace(
        scene,
        old,
        "const found=document(d,back,quiet?14:18);const orders=found||b&&d.choices(front).length>0;d.w.witness=[+!!a,+!!b,+!!orders,+(orders&&!found)];",
    )
    files[SCENES] = scene.encode()
    line = "bodies=Math.min(1000,bodies+more);"
    files[HIGH] = replace(
        files[HIGH].decode(),
        line,
        line + "d.w.witness=[+!!routes,+!!deal,+(routes&&!guard),+(more>0)];",
    ).encode()
    text = files[cc.DRIVER].decode()
    text = replace(
        text, "const sums=[],paths=[]", "const marks=[],values=[],sums=[],paths=[]"
    )
    line = "const row=run(policy,seat,i,spec.seed);"
    text = replace(
        text,
        line,
        "world.witness=null;"
        + line
        + "marks.push(world.witness);values.push([row[0],row[1],row[2],row[6],row[7]]);",
    )
    files[cc.DRIVER] = replace(
        text, "mean:sums.map(", "marks,values,mean:sums.map("
    ).encode()
    folder = where / root.name
    already = folder.exists()
    for name, raw in files.items():
        target = folder / name
        if already:
            require(target.read_bytes() == raw, "changed probe")
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)


def observe(root, case, kind, lv, day):
    src = root / "packets" / (case + ".gz")
    record = paired.read(src)
    runtime, request = fixed.kit(root, record, kind)
    jobs = [v for v in request["jobs"] if DAYS[v["task"]] == day]
    require(
        record["lv"] == lv and len(jobs) == 4 and (lv, day) in paired.CASES,
        "wrong checkpoint",
    )
    treatment = {**request, "jobs": jobs}
    original = paired.read(root / "data" / f"{case}-{kind}.gz")
    role = jobs[0]["seats"][0]
    require(
        original["source"] == checksum(src)
        and original["kind"] == kind
        and original["program"] == runtime.name,
        "changed program",
    )
    values = {(d, t, s): v[role] for d, t, s, v in original["results"]}
    # Also run the uninstrumented driver as an independent check on the observations.
    plain = cc.invoke(runtime, treatment)
    probed = cc.invoke(root / "probes" / runtime.name, treatment)
    rows = []
    for job, baseline, out in zip(jobs, plain, probed, strict=True):
        v = out["seats"][role]
        marks = v.pop("marks")
        raw = v.pop("values")
        key = job["task"], job["team"], job["seed"]
        require(
            out == baseline
            and {**fixed.extract(job, out)[role], "values": raw} == values[key],
            "probe affected a choice, roll or outcome",
        )
        require(
            len(marks) == paired.N
            and all(len(mark) == 4 and set(mark) <= {0, 1} for mark in marks),
            "unobserved trial",
        )
        counts = Counter("".join(map(str, m)) for m in marks)
        rows.append([job["team"], job["seed"], dict(counts), digest(marks)])
    return {
        "key": record["name"],
        "source": checksum(src),
        "day": day,
        "level": lv,
        "kind": kind,
        "rows": rows,
    }


def one(root, case, lv, day):
    out = [observe(root, case, k, lv, day) for k in ("before", "after")]
    (root / "proof" / (case + ".json")).write_bytes(encode(out))


def all_jobs(root, workers):
    require(root.resolve().is_relative_to(Path("/tmp")), "outside scratch")
    done = set()
    (root / "proof").mkdir(exist_ok=True)
    jobs = []
    for lv, day in paired.CASES:
        for packet in sorted((root / "packets").glob(f"*-{lv:02}.gz")):
            for k in ("before", "after"):
                runtime, _ = fixed.kit(root, paired.read(packet), k)
                if runtime not in done:
                    prepare(runtime, root / "probes")
                    done.add(runtime)
            jobs.append(
                Job(
                    packet.stem,
                    [
                        sys.executable,
                        "-B",
                        str(Path(__file__).resolve()),
                        str(root),
                        packet.stem,
                        str(lv),
                        day,
                    ],
                    timeout=600,
                )
            )
    for i in range(0, len(jobs), 32):
        for r in run_jobs(jobs[i : i + 32], workers):
            if r.exitcode or r.error or r.timed_out:
                raise RuntimeError((r.key, r.stderr.decode(errors="replace")[-750:]))
        print(min(i + 32, len(jobs)), len(jobs), flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 3:
        all_jobs(Path(sys.argv[1]), int(sys.argv[2]))
    else:
        one(Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), sys.argv[4])
