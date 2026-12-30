"""Compare the same column order and binary64 values, with source and resume guard costs separate."""

import json
import random
import statistics
import sys
import time
from contextlib import ExitStack
from pathlib import Path

from project import csv_bytes
from released import RELEASE, VERSION
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.storage import checksum
from vectors import DOUBLE, Reader, all_rows, build, connection, verified

QUERY = "SELECT layout,values_f64le FROM level_basis WHERE subject=? AND level=? AND environment=? AND team=?"


def millis():
    return time.perf_counter() * 1000


def run(folder, work, out):
    doc = folder.parents[1] / "releases" / RELEASE / "release.json"
    require(checksum(doc) == VERSION, "wrong source")
    sql = folder / "score-basis.sqlite3"
    require(
        checksum(sql) == json.loads(doc.read_bytes())["files"][sql.name]["sha256"],
        "changed database",
    )
    require(
        not work.exists() and work.resolve().is_relative_to(Path("/tmp")),
        "new temp root",
    )
    work.mkdir()
    variants = {}
    times = []
    actual = []
    for name, share in [("dense", False), ("shared", True)]:
        t = millis()
        path, meta = build(sql, work, share=share)
        elapsed = millis() - t
        sample = millis()
        verified(path, meta, sql)
        actual.append(
            dict(kind=name, **meta, buildMS=elapsed, verifyMS=millis() - sample)
        )
        variants[name] = (path, meta)
        print(name, meta["stored"], meta["bytes"], round(elapsed, 2), flush=True)
    with connection(sql) as source:
        keys = [r[:4] for r in all_rows(source)]
    require(len(keys) == 48800 and len(keys) == len(set(keys)), "wrong roster")
    shuffle = random.Random(543217)
    randoms = shuffle.choices(keys, k=16384)
    leads = [k for k in keys if k[0] == keys[0][0]]
    require(len(leads) == 80, "partial career")
    tests = [("one", leads, 100), ("random", randoms, 1), ("roster", keys, 1)]
    labels = ["sqlite", "sqlite-mapped", *variants]

    def open_reader(stack, name):
        if name.startswith("sqlite"):
            con = stack.enter_context(connection(sql, fast=name == "sqlite-mapped"))

            def get(s, l, e, t):
                pair = con.execute(QUERY, (s, l, e, t)).fetchone()
                if pair is None:
                    raise KeyError
                return pair

            def values(*k):
                layout, raw = get(*k)
                return layout, DOUBLE.unpack(raw)

            def stream():
                for row in all_rows(con):
                    yield row[4], row[5]

            return get, values, stream
        file, meta = variants[name]
        a = stack.enter_context(Reader(file, meta["source"], meta["sha256"]))
        return a.blob, a.values, lambda: (a.blob(*k) for k in keys)

    with ExitStack() as stack:
        open_ms = {}
        readers = {}
        for name in labels:
            t = millis()
            readers[name] = open_reader(stack, name)
            open_ms[name] = millis() - t
        # Warm each backend and close over read-only, certified coordinates.
        for name, (get, unpack, _) in readers.items():
            require(
                [get(*k) for k in randoms]
                == [readers["sqlite"][0](*k) for k in randoms],
                "unmatched requests",
            )
        for task, items, repeat in tests:
            for operation in ("bytes", "float64"):
                baseline = None
                for rep in range(6):
                    for name in labels if rep % 2 == 0 else labels[::-1]:
                        raw, unpack, stream = readers[name]
                        tick = millis()
                        total = 0.0
                        for _ in range(repeat):
                            if task == "roster":
                                if operation == "bytes":
                                    total += sum(l + v[1] for l, v in stream())
                                else:
                                    total += sum(
                                        l + DOUBLE.unpack(v)[17] for l, v in stream()
                                    )
                            elif operation == "bytes":
                                for key in items:
                                    l, v = raw(*key)
                                    total += l + v[1]
                            else:
                                for key in items:
                                    l, v = unpack(*key)
                                    total += l + v[17]
                        delta = (millis() - tick) / repeat
                        if baseline is None:
                            baseline = total
                        require(total == baseline, "different delivery")
                        times.append(
                            {
                                "task": task,
                                "rows": len(items),
                                "output": operation,
                                "reader": name,
                                "passNumber": rep,
                                "ms": delta,
                            }
                        )
    (out / "read.csv").write_bytes(csv_bytes(times))
    med = []
    for group, keys, n in tests:
        for task in ["bytes", "float64"]:
            for name in labels:
                vals = [
                    r["ms"]
                    for r in times
                    if (r["task"], r["output"], r["reader"]) == (group, task, name)
                ]
                med.append(
                    {
                        "task": group,
                        "rows": len(keys),
                        "output": task,
                        "reader": name,
                        "ms": statistics.median(vals),
                        "rankEligible": False,
                    }
                )
    doc = {
        "notes": "read-only values; one signed release; warm OS cache; no daily decisions or positions",
        "inputBytes": sql.stat().st_size,
        "layouts": 4,
        "metricCount": 129,
        "openMS": open_ms,
        "versions": actual,
        "rankEligible": False,
    }
    (out / "storage.json").write_bytes(encode(doc))
    (out / "read-median.csv").write_bytes(csv_bytes(med))
    print("verified")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
