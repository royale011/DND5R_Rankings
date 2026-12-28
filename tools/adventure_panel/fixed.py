"""A side-by-side intervention in the shared calendar with all confirmation draws."""

import gzip
import hashlib
import json
import math
import shutil
import sys
import time
from pathlib import Path

import locked as setup

from strength.adventure import companion_days as cc
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.function.core import packed
from strength.physical_workers import Job, run_jobs
from strength.storage import checksum

VALIDATED = set()
KINDS = ("before", "onlyRules", "after")


def bind(folder, base):
    dest = base / folder.name
    expected = folder / cc.DRIVER
    if dest.exists() and dest in VALIDATED:
        return dest
    files = {
        k.relative_to(folder): k.read_bytes() for k in folder.rglob("*") if k.is_file()
    }
    source = expected.read_text()
    require(
        source.count("const sums=[],paths=[]") == 1
        and source.count("const row=run(policy,seat,i,spec.seed);") == 1
        and source.count("mean:sums.map(") == 1,
        "unreviewed result loop",
    )
    source = (
        source.replace("const sums=[],paths=[]", "const values=[],sums=[],paths=[]")
        .replace(
            "const row=run(policy,seat,i,spec.seed);",
            "const row=run(policy,seat,i,spec.seed);values.push([row[0],row[1],row[2],row[6],row[7]]);",
        )
        .replace("mean:sums.map(", "values,mean:sums.map(")
    )
    validate(folder)
    reuse = dest.exists()
    dest.mkdir(parents=True, exist_ok=True)
    for name, raw in files.items():
        target = dest / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if name == Path(cc.DRIVER):
            raw = source.encode()
        if reuse:
            require(target.read_bytes() == raw, "changed instrument")
        else:
            target.write_bytes(raw)
    VALIDATED.add(dest)
    return dest


def kit(root, record, kind):
    require(kind in KINDS, "unknown intervention")
    q = record["spec"]
    runtime = (
        (root / "programs" / record["before"])
        if kind == "before"
        else (root / "revision" / record["after"])
    )
    jobs = [
        {**j, "helperMode": "declared" if kind == "after" else "legacy"}
        for j in q["jobs"]
    ]
    for j in jobs:
        j["seats"] = ["reference" if record["who"] == 99 else "candidate"]
    return runtime, {**q, "jobs": jobs}


def validate(home):
    if (home / "adventure-engine.json").exists():
        manifest = (home / "adventure-engine.json").read_bytes()
        require(hashlib.sha256(manifest).hexdigest() == home.name, "changed overlay")
        files = json.loads(manifest)["files"]
    elif not (home / "paired-input.json").exists():
        files = json.loads((home / "function-engine.json").read_bytes())
        require(
            hashlib.sha256(packed(sorted(files.items())).encode()).hexdigest()
            == home.name,
            "changed engine",
        )
    else:
        files = json.loads((home / "paired-input.json").read_bytes())
        require(digest(files) == home.name, "changed proof")
    require(
        all(checksum(home / n) == f for n, f in files.items()), "unverified program"
    )


def extract(job, response):
    require(
        (
            response["samples"],
            response["seed"],
            response["training_seed"],
            response["screen"],
        )
        == (2048, job["seed"], job["train"], 160),
        "sample mismatch",
    )
    require(set(response["seats"]) == set(job["seats"]), "missing actor")
    meta = {}
    for key, value in response["seats"].items():
        metrics = value["mean"][:13]
        require(
            len(metrics) == 13
            and all(math.isfinite(x) for x in metrics)
            and all(-1e-9 <= x <= 1 + 1e-9 for x in metrics[:6])
            and value["policy"] in job["policies"],
            "malformed result",
        )
        meta[key] = {
            "metrics": metrics,
            "policy": value["policy"],
            "route": value.get("routePolicy"),
            "costs": value.get("costs", {}),
        }
    return meta


def sequential(values):
    # Mirror the engine's left-to-right accumulation. Python 3.12 sum()
    # compensates floating-point error and can return a different last bit.
    total = 0.0
    for v in values:
        total += v
    return total


def run(root, package, folder, kind, selected):
    source = json.loads(gzip.decompress(package.read_bytes()))
    home, request = kit(root, source, kind)
    spec = {
        **request,
        "jobs": [
            j
            for j in request["jobs"]
            if not selected or setup.DAYS[j["task"]] in selected
        ],
    }
    require(
        spec["jobs"] and spec["samples"] == 2048 and spec["screen"] == 160,
        "partial reading",
    )
    program = root / "instruments" / home.name
    results = cc.invoke(program, spec)
    rows = []
    for job, answer in zip(spec["jobs"], results, strict=True):
        meta = extract(job, answer)
        for seat in job["seats"]:
            q = answer["seats"][seat]
            scores = q["values"]
            require(
                len(scores) == 2048
                and all(
                    sequential(x[col] for x in scores) / 2048 == q["mean"][metric]
                    for col, metric in enumerate([0, 1, 2, 6, 7])
                ),
                "changed scoring input",
            )
            meta[seat]["values"] = scores
        rows.append([job["task"], job["team"], job["seed"], meta])
    data = {
        "kind": kind,
        "identity": source["name"],
        "who": source["who"],
        "level": source["lv"],
        "source": checksum(package),
        "program": home.name,
        "policy": source["plan"],
        "results": rows,
        "rankEligible": False,
    }
    out = folder / f"{package.stem}-{kind}.gz"
    part = out.with_suffix(".part")
    part.write_bytes(gzip.compress(encode(data), compresslevel=2, mtime=0))
    part.replace(out)


def drive(root, folder, levels, methods, selected):
    root = root.resolve()
    require(
        root.is_relative_to(Path("/tmp"))
        and shutil.disk_usage(Path.home()).free > 317 << 30
        and shutil.disk_usage(root).free > 14 << 30,
        "scratch outside cloud",
    )
    require(folder.resolve().is_relative_to(Path("/tmp")), "temporary output only")
    folder.mkdir(exist_ok=True)
    tasks = []
    for lv in levels:
        batch = sorted((root / "packets").glob(f"*-{lv:02}.gz"))
        require(batch, "no such level")
        for p in batch:
            record = json.loads(gzip.decompress(p.read_bytes()))
            for kind in methods:
                home, spec = kit(root, record, kind)
                bind(home, root / "instruments")
                t = f"{p.stem}-{kind}"
                dest = folder / (t + ".gz")
                if dest.exists():
                    old = json.loads(gzip.decompress(dest.read_bytes()))
                    require(
                        old.get("kind") == kind
                        and old["program"] == home.name
                        and old["source"] == checksum(p)
                        and [v[:3] for v in old["results"]]
                        == [
                            [k["task"], k["team"], k["seed"]]
                            for k in spec["jobs"]
                            if not selected or setup.DAYS[k["task"]] in selected
                        ],
                        "incompatible restart",
                    )
                    continue
                tasks.append(
                    Job(
                        t,
                        [
                            sys.executable,
                            "-B",
                            str(Path(__file__).resolve()),
                            "worker",
                            str(root),
                            str(p),
                            str(folder),
                            kind,
                            *selected,
                        ],
                        timeout=900,
                        env={"UV_THREADPOOL_SIZE": "1"},
                    )
                )
    t = time.perf_counter()
    for start in range(0, len(tasks), 32):
        part = tasks[start : start + 32]
        runs = run_jobs(part, 16)
        failed = [r for r in runs if r.error or r.exitcode or r.timed_out]
        if failed:
            raise RuntimeError(
                [(r.key, r.stderr.decode(errors="replace")[-520:]) for r in failed[:2]]
            )
        print(
            "done",
            start + len(part),
            len(tasks),
            round(time.perf_counter() - t, 2),
            flush=True,
        )
    print("complete", flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "worker":
        run(*map(Path, sys.argv[2:5]), sys.argv[5], sys.argv[6:])
    else:
        drive(
            Path(sys.argv[1]),
            Path(sys.argv[2]),
            list(map(int, sys.argv[3].split(","))),
            sys.argv[4].split(","),
            sys.argv[5:],
        )
