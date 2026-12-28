"""Time sealed route batches and re-check each observation against its prior whole-program proof."""

import gzip
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode, verify_bundle
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT, checksum

HERE = Path(__file__).parent


def log_key(q):
    return q["seed"], q.get("mode", q.get("lane")), q.get("control", q.get("aid"))


def profiles(root, day, broader=False):
    packets = json.loads((root / day / "catalog.json").read_bytes())
    require(not broader or day == "2E", "unsupported test")
    n = 256 if broader else {"2A": 192, "2E": 52, "4A": 512}[day]
    require(
        sum(len(p["jobs"]) for p in packets) == n
        and all(p["day"] == day and p["rankEligible"] is False for p in packets),
        "unreviewed",
    )
    d = defaultdict(list)
    for packet in packets:
        runner = root / packet["program"]
        require(
            runner.resolve().is_relative_to(root.resolve())
            and all(
                (runner.parent / k).is_file() and checksum(runner.parent / k) == v
                for k, v in packet["files"].items()
            ),
            "driver",
        )
        for prog, q, h, flag in packet["jobs"]:
            site = root / prog
            require(site.resolve().is_relative_to(root.resolve()), "edition")
            d[runner, site].append((q, h, flag))
    for _, unit in d:
        verify_bundle(unit, unit.name)
    return d


def memo_driver(src, folder):
    # Cache the exact JSON for immutable Session events, never a final result.
    body = src.read_text()
    start = body.index("const hash=value=>")
    end = body.index("\n", start)
    require(
        body.count("hash(") == 5
        and "replaceAll(basename(resolve(dir)),'ef03e5005366c0612abee87d3f34014ee3a2c648a26b9e706ddae9148f9e898d')"
        in body[start:end],
        "audit format",
    )
    old = body[start:end].replace("const hash=value=>", "const original=value=>")
    addon = (HERE / "log.inc").read_text()
    result = folder / "delta.mjs"
    result.write_text(body[:start] + old + "\n" + addon + body[end:])
    return result


def one(
    root, day, out, size=1, reverse=False, pilot=False, upgrade=None, series=False, broader=False
):
    require(not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()), "outside")
    catalog = profiles(root, day, broader)
    out.mkdir(parents=True)
    rows = []
    for (driver, site), tasks in catalog.items():
        if reverse:
            tasks = list(reversed(tasks))
        if pilot:
            tasks = tasks[:2]
        code = upgrade(day, site) if upgrade else site
        if series:
            require(day == "2E", "only immutable 2E logs")
            driver = memo_driver(driver, out)
        for i in range(0, len(tasks), size):
            rows.append((driver, site, code, tasks[i : i + size]))
    jobs = []
    for i, (path, original, p, requests) in enumerate(rows):
        files = []
        args = [str(path), str(p)]
        if day != "2E":
            args.append(day)
        for n, (q, h, law) in enumerate(requests):
            file = out / f"row-{i}-{n}.json.gz"
            item = (
                {"input": q, "where": str(file), "policies": [law]}
                if day == "2A"
                else {**q, "where": str(file)}
                if day == "4A"
                else q
            )
            files.append(item)
        jobs.append(
            Job(
                str(i),
                ["node", "--v8-pool-size=1", *args, json.dumps(files)],
                timeout=267,
                env={"DRAW_RULE": "separate", "DRAW_CHECK": "clean", "UV_THREADPOOL_SIZE": "1"},
            )
        )
    if day == "2E":
        import strength.physical_workers as pw

        before = pw.OUTPUT_LIMIT
        pw.OUTPUT_LIMIT = max(before, 2048 * 1024)
    try:
        t = time.perf_counter()
        measures = run_jobs(jobs, 16)
        wall = time.perf_counter() - t
    finally:
        if day == "2E":
            pw.OUTPUT_LIMIT = before
    details = []
    for i, (record, (path, src, unit, requests)) in enumerate(zip(measures, rows, strict=True)):
        require(
            not (record.exitcode or record.error or record.timed_out or record.stdout_truncated)
            and record.key == str(i),
            (day, i, record.exitcode, record.stderr.decode(errors="replace")[:800]),
        )
        if day == "2E":
            require(len(record.stdout.splitlines()) == len(requests), "wrong number of outcomes")
        stamps = []
        for n, (q, h, policy) in enumerate(requests):
            if day == "2E":
                value = json.loads(record.stdout.splitlines()[n])
                (out / f"row-{i}-{n}.json.gz").write_bytes(gzip.compress(encode(value), mtime=0))
            else:
                value = json.loads(gzip.decompress((out / f"row-{i}-{n}.json.gz").read_bytes()))
            if day == "2A":
                require(
                    q == value["input"]
                    and value["rankEligible"] is False
                    and list(value["choices"]) == [policy],
                    "different input",
                )
                value = value["choices"][policy]
            elif day == "4A":
                require(value["edition"] == unit.name and q == value["input"], "different roster")
                from strength.adventure import joined_report

                joined_report.geometry(q["mode"], value["observation"])
                require("rejected" not in value["observation"]["geometry"], "geometry needs review")
                value["edition"] = src.name
            else:
                require(q == value["q"] and value["rankEligible"] is False, "other traveller")
            require(digest(value) == h, (day, log_key(q), "changed result", digest(value), h))
            stamps.append([digest(q), h])
        details.append([src.name, unit.name, round(record.elapsed, 6), stamps])
    data = {
        "day": day,
        "rows": sum(len(v[-1]) for v in details),
        "wall": round(wall, 6),
        "perJob": size,
        "reverse": reverse,
        "series": series,
        "jobs": details,
        "rankEligible": False,
    }
    (out / "receipt.json").write_bytes(encode(data))
    print(day, size, len(rows), len(jobs), data["wall"], data["rows"], flush=True)
    return data


if __name__ == "__main__":
    root, dst = map(Path, sys.argv[1:3])
    for k in sys.argv[3:]:
        one(root, k, dst / k, 2, pilot=True)
