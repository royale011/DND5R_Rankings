"""Recheck previous numerical observations before timing a source revision."""

import gzip
import json
import sys
import time
from contextlib import closing
from pathlib import Path

from released import FIELDS, RELEASE, VERSION, db
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs
from strength.storage import checksum

from strength.function import cold

OLD = (
    "Barbarian/Path of Unlight/XUA2026UnderdarkOptions",
    "Cleric/Freedom Domain/XUA2026UnderdarkOptions2",
    "Druid/Circle of Spores/XUA2026UnderdarkOptions2",
    "Wizard/Imaskarcanist/XUA2026UnderdarkOptions",
    "Wizard/Theurgy/Freedom Domain/XUA2026UnderdarkOptions2",
)


def unit(folder, seat, levels):
    start = time.perf_counter()
    key = OLD[seat]
    with cold.Cold(folder) as context:
        for lv in levels:
            tick = time.perf_counter()
            block = cold.measure(folder, key, lv, context=context)
            data = encode(block)
            (folder / (str(lv) + ".gz")).write_bytes(gzip.compress(data, 1, mtime=0))
            print(lv, time.perf_counter() - tick, flush=True)
    print("total", time.perf_counter() - start)


def verify(folder, account):
    info = account.parents[1] / "releases" / RELEASE / "release.json"
    require(checksum(info) == VERSION, "unrecognized release")
    files = json.loads(info.read_bytes())["files"]

    def signed(name):
        k = name + ".sqlite3"
        require(checksum(account / k) == files[k]["sha256"], "changed release")
        return closing(db(account / k))

    with signed("function") as src, signed("function-current") as mask:
        actors = {r["name"]: r["id"] for r in src.execute("select * from actor")}
        changes = {
            (r["who"], r["lv"], r["di"], r["team"], r["rep"]): tuple(
                json.loads(r["metrics"])[:6]
            )
            for r in mask.execute("select * from day_result")
            if r["who"] in OLD
        }
        adjusted = {
            (r["who"], r["lv"], r["job"], r["branch"], r["locked"]): (r["a"], r["b"])
            for r in mask.execute("select * from field_result")
            if r["who"] in OLD
        }
    output = []
    for lv in range(1, 21):
        with signed(f"function-l{lv:02}") as src:
            for ix, key in enumerate(OLD):
                block = json.loads(
                    gzip.decompress(
                        (
                            folder / f"{ix}-{(lv - 1) % 3}" / (str(lv) + ".gz")
                        ).read_bytes()
                    )
                )
                require(
                    block["identity"] == key
                    and block["level"] == lv
                    and block["complete"]
                    and block["environment"] == "standard",
                    "different input",
                )
                day = {}
                field = {}
                for r in src.execute(
                    "select * from day where cohort=1 and actor=? and lv=? and mode=0 and env=0",
                    (actors[key], lv),
                ):
                    i = (r["di"], r["team"], r["rep"])
                    day[i] = changes.get((key, lv, *i), tuple(r[k] for k in FIELDS))
                for r in src.execute(
                    "select * from field where cohort=1 and actor=? and lv=? and mode=0 and env=0",
                    (actors[key], lv),
                ):
                    i = (r["job"], r["branch"], r["locked"])
                    field[i] = adjusted.get((key, lv, *i), (r["a"], r["b"]))
                rows = block["observations"]
                require(
                    [tuple(o["coordinate"]) for o in rows] == list(cold.coordinates(lv))
                    and len(day) == 20
                    and len(field) == 46,
                    "missing items",
                )
                errs = {"field": [], "day": []}
                for o in rows:
                    name, i, b, lock, team, rep = o["coordinate"]
                    require(
                        o["samples"] == 512
                        and o["screen"] == 48
                        and o["seed"]
                        == cold.CONFIRMS["publisher" if name == "day" else "field"][
                            rep
                        ],
                        "publisher budget",
                    )
                    actual = o["seats"]["candidate"]["mean"]
                    if name == "day":
                        expected = day[i, ("mixed", "bard").index(team), rep]
                    else:
                        expected = [field[i, b, int(lock)][rep]]
                    require(len(actual) >= len(expected), "short metrics")
                    errs[name].append(
                        max(
                            abs(x - y)
                            for x, y in zip(
                                expected, actual[: len(expected)], strict=True
                            )
                        )
                    )
                output.append(
                    {
                        "seat": ix,
                        "level": lv,
                        "record": digest(block),
                        "metrics": {
                            k: [len(v), sum(a > 2e-9 for a in v), max(v)]
                            for k, v in errs.items()
                        },
                    }
                )
    return output


def replay(folder, account):
    require(folder.resolve().is_relative_to(Path("/tmp")), "external work folder")
    import shutil

    require(
        shutil.disk_usage(folder.parent).free > 14 << 30
        and shutil.disk_usage(Path.home()).free > 317 << 30,
        "space",
    )
    folder.mkdir()
    clock = time.perf_counter()
    jobs = [
        Job(
            f"{i}-{j}",
            [
                sys.executable,
                "-B",
                str(Path(__file__).resolve()),
                "unit",
                str(folder / f"{i}-{j}"),
                str(i),
                str(j),
            ],
            timeout=1800,
        )
        for i in range(len(OLD))
        for j in range(3)
    ]
    work = run_jobs(jobs, 15)
    timing = []
    for r in work:
        require(
            not r.error and not r.exitcode and not r.timed_out,
            (r.key, r.stderr.decode(errors="replace")[-650:]),
        )
        timing.append([r.key, r.elapsed, r.stdout.decode().splitlines()])
    stamp = time.perf_counter()
    rows = verify(folder, account)
    result = {
        "eligibility": False,
        "keys": OLD,
        "seconds": stamp - clock,
        "validate": time.perf_counter() - stamp,
        "jobs": timing,
        "rows": rows,
    }
    (folder / "status.json").write_bytes(encode(result))
    print(result["seconds"], result["validate"], len(rows), flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "unit":
        unit(Path(sys.argv[2]), int(sys.argv[3]), range(1 + int(sys.argv[4]), 21, 3))
    else:
        replay(*map(Path, sys.argv[1:3]))
