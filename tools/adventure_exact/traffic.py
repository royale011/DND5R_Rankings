"""Measure native bytes under the same published driver and sample contract."""

import gzip
import json
import subprocess
import sys
import time
from pathlib import Path
from shutil import disk_usage

from vault import BLOCK, GIB, check, codec, unpack

from strength.adventure import capacity_native as catalog
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT


def work(query, dest):
    argv, body, path = json.loads(query)
    payload = subprocess.check_output(
        ["node", "--v8-pool-size=1", *argv], input=encode(body) if body else None, timeout=650
    )
    vals = (
        [json.loads(gzip.decompress(Path(path).read_bytes()))]
        if path
        else [json.loads(s) for s in payload.splitlines()]
    )
    Path(dest).write_bytes(encode(vals))
    print(digest(vals))


def measure(guided, root):
    require(not root.exists() and not root.is_relative_to(ROOT.resolve()), "external")
    root.mkdir()
    prior = json.loads(gzip.decompress((catalog.report.PUBLIC / "timing.json.gz").read_bytes()))[
        "native"
    ]["linux16"]
    info = []
    for topic, tasks in catalog.packets(guided, root):
        if topic.startswith("3A"):
            continue
        check(disk_usage(root).free, GIB, 8 * GIB)
        d = root / ("rows-" + topic)
        d.mkdir()
        jobs = [
            Job(
                str(i),
                [
                    sys.executable,
                    "-B",
                    __file__,
                    "task",
                    json.dumps(t, default=str),
                    str(d / str(i)),
                ],
                env={"CONTACT_CONTROL": "continue"},
                timeout=850,
            )
            for i, t in enumerate(tasks)
        ]
        start = time.perf_counter()
        samples = run_jobs(jobs, 16)
        wall = time.perf_counter() - start
        volume = bytearray()
        count = 0
        for x, old in zip(samples, prior[topic]["items"], strict=True):
            require(
                x.exitcode == 0 and x.stdout.decode().strip() == old["result"],
                (topic, x.key, x.stderr.decode(errors="replace")[-360:]),
            )
            raw = (d / x.key).read_bytes()
            require(digest(json.loads(raw)) == old["result"], "not reproducible")
            volume.extend(raw + b"\n")
            count += old["count"]
        record = {
            "case": topic,
            "n": count,
            "wall": round(wall, 5),
            "bytes": len(volume),
            "rankEligible": False,
        }
        for level in (1, 3, 9):
            total = 0
            for i in range(0, len(volume), BLOCK):
                raw = bytes(volume[i : i + BLOCK])
                blob = codec(raw, level)
                require(unpack(blob, len(raw)) == raw, "compression drift")
                total += len(blob)
            record[str(level)] = total
        info.append(record)
        print(record, flush=True)
        (root / "traffic.json").write_bytes(encode(info))


if __name__ == "__main__":
    if sys.argv[1] == "task":
        work(*sys.argv[2:])
    else:
        measure(*map(Path, sys.argv[1:]))
