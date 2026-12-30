"""Audit the executable runner against independent per-hand receipts and both rulers."""

import hashlib
import json
import lzma
import math
import sys
from pathlib import Path

import assess
import batch
import bench
import challenge
import continuation
import contrasts
import geometry
import hotspots
import observations
import publish
import reconcile
import schedule

from strength.adventure import grid_policy
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.storage import ROOT, checksum

HERE = Path(__file__).resolve().parent
DEST = ROOT / "docs/work-notes/costs-20261228"
RANGES = ("ref", "quick", "check")


def record(row, i, h, day, requests, *, spell=False):
    arm = observations.measure(row, i, h, day, schedule.POLICY[day], requests)
    arm[1] = list(h)
    facts = []
    if day == "2A":
        mode = row["value"]["q"]["mode"]
        require(mode == publish.part(day, i)[1], "ruler swapped")
        try:
            facts = geometry.verify_move(mode, i, row)
            if spell:
                events = contrasts.check_cast(row["value"]["record"], h, False)
                contrasts.validate_fire(mode, (i, h), events)
                facts.extend(events[1])
        except grid_policy.RangeConflict as error:
            facts = [str(error)]
    return arm, facts


def board(rows):
    trials = {mode: {} for mode in grid_policy.MODES}
    for i, h, facts in rows:
        key = (i % 48, tuple(h))
        dest = trials[publish.part("2A", i)[1]]
        require(key not in dest, "duplicate grid")
        dest[key] = facts

    def check(mode, key, facts):
        grid_policy.consistent(
            len(facts) in (4, 8) and all(type(n) is int and n >= 0 for n in facts[:3]),
            "unconfirmed movement",
        )

    decision = grid_policy.choose(trials, check)
    require(
        not decision["quarantined"], "re-run the entire set under verified alternate"
    )
    return {
        "pairs": len(trials["square"]),
        **decision,
        "checks": {
            k: [sum(r[j] for r in items.values()) for j in range(3)]
            for k, items in trials.items()
        },
    }


def groups():
    for d in bench.DAY:
        for stem in RANGES:
            yield d, stem + "-" + d, bench.tasks(d), "clean" if stem == "ref" else "b3"
    yield "3A", "split", [((i,), h) for ids, h in bench.tasks("3A") for i in ids], "b3"
    yield "3A", "compact", continuation.minimal(), "b3"
    yield "2A", "orig-wide", challenge.area_cases(), "wide"
    yield "2A", "new-wide", challenge.area_cases(), "fast-wide"


def duration(stamp, method, units, day):
    values = stamp["timing"]
    count = sum(len(ix) for ix, h in units)
    require(
        stamp["rankEligible"] is False
        and stamp["scope"] == digest(units)
        and stamp["day"] == day
        and stamp["count"] == count,
        "incorrect trial scope",
    )
    require(
        len(values) == len(units)
        and all(
            len(row) == 4 and all(t >= 0 and math.isfinite(t) for t in row)
            for row in values
        ),
        "timers missing",
    )
    require(
        0 < max(stamp["jobs"]) <= stamp["seconds"]
        and min(stamp["jobs"]) > 0
        and stamp["setup"] >= 0,
        "elapsed",
    )
    phase = [round(sum(r[c] for r in values) / 1000, 4) for c in range(4)]
    return {
        "day": day,
        "run": method,
        "lanes": count,
        "sessions": len(values),
        "jobs": len(stamp["jobs"]),
        "setupSeconds": round(stamp["setup"], 4),
        "wallSeconds": round(stamp["seconds"], 4),
        "openWorker": phase[0],
        "playWorker": phase[1],
        "returnWorker": phase[2],
        "saveWorker": phase[3],
        "rankEligible": False,
    }


def gather(root, cache, *, brief=False):
    archive = bench.load(cache / "catalog.json")
    result = {}
    for day in ("2A", "3A", "area"):
        if brief and day == "area":
            continue
        compare = [name + "-" + day for name in RANGES]
        if day == "3A" and not brief:
            compare.append("split")
        if day == "area":
            compare = ["orig-wide", "new-wide"]
        rows = []
        jobs = bench.tasks(day) if day != "area" else challenge.area_cases()
        grid = []
        for ids, h in jobs:
            for i in ids:
                buf = challenge.raw_equal(
                    [batch.file(root / name, i, h) for name in compare]
                )
                data = json.loads(buf)
                row, checks = record(
                    data,
                    i,
                    h,
                    "3A" if day == "3A" else "2A",
                    archive,
                    spell=day == "area",
                )
                rows.append([*row, checks, hashlib.sha256(buf).hexdigest()])
                if day != "3A":
                    grid.append((i, h, checks))
        result[day] = rows
        print(day, len(rows), board(grid) if grid else "continuous", flush=True)
    return result


def collect(root, cache):
    records = gather(root, cache)
    samples = {}
    for label, group in [("proper", "ref"), ("sampled", "quick")]:
        samples[group] = hotspots.collect(root / label)
        for d, rows in list(records.items())[:2]:
            hits = 0
            for row in rows:
                i, h = row[:2]
                target = root / label / f"{i}-{h[1]}.gz"
                if target.exists():
                    challenge.raw_equal(
                        [target, batch.file(root / (group + "-" + d), i, h)]
                    )
                    hits += 1
            require(hits == (32 if d == "2A" else 48), "profile subset")
    return {
        "results": records,
        "profiles": samples,
        "resume": bench.load(root / "accepted.json"),
        "timing": {n: bench.load(root / n / "time.json") for d, n, u, s in groups()},
        "programs": {
            s: bench.load(root / s / "setup.json")
            for s in ("clean", "b3", "wide", "fast-wide")
        },
        "rankEligible": False,
    }


def validate(recording, changes):
    require(recording["rankEligible"] is False, "timing must stay out of rankings")
    corrected, weights, road = assess.validate(changes)
    old, _ = assess.original("2A")
    trials = []
    for d, n, u, s in groups():
        z = recording["timing"][n]
        source = recording["programs"][s]
        require(
            source["rankEligible"] is False and z["packs"] == digest(source),
            "runtime mismatch",
        )
        trials.append(duration(z, n, u, d))
    proof = recording["resume"]
    require(
        proof["rankEligible"] is False
        and proof["packs"] == recording["timing"]["compact"]["packs"]
        and proof["time"] >= recording["timing"]["compact"]["seconds"]
        and proof["input"] >= proof["members"] > 0
        and proof["review"] > 0,
        "missing setup or restoration",
    )
    verdict = {}
    for day in ("2A", "3A", "area"):
        units = challenge.area_cases() if day == "area" else bench.tasks(day)
        rows = recording["results"][day]
        require(
            [(r[0], tuple(r[1])) for r in rows]
            == [(i, c) for ix, c in units for i in ix],
            "lost observation",
        )
        controls = []
        for r in rows:
            i, h = r[0], tuple(r[1])
            require(len(r) == 11 and len(bytes.fromhex(r[-1])) == 32, "missing witness")
            if day != "area":
                require(
                    r[:9] == (old if day == "2A" else road)[i, h],
                    (
                        "outcome changed",
                        day,
                        i,
                        h,
                        [
                            pos
                            for pos, (a, b) in enumerate(
                                zip(
                                    r[:9],
                                    (old if day == "2A" else road)[i, h],
                                    strict=True,
                                )
                            )
                            if a != b
                        ],
                    ),
                )
            if day != "3A":
                controls.append((i, h, r[9]))
            else:
                require(not r[9], "mixed distance")
        if controls:
            verdict[day] = board(controls)
    data = recording["results"]["area"]
    stress = []
    for m in grid_policy.MODES:
        items = [
            (z, old[z[0], tuple(z[1])])
            for z in data
            if publish.part("2A", z[0])[1] == m
        ]
        stress.append(
            {
                "ruler": m,
                "n": len(items),
                "casts": sum(r[9][6] for r, p in items),
                "residents": sum(r[5][0] - p[5][0] for r, p in items),
                "outcomeChanges": sum(
                    r[5][:4] + r[5][7:9] != p[5][:4] + p[5][7:9] for r, p in items
                ),
                "rankEligible": False,
            }
        )
    report = {"grid": verdict, "resume": proof, "rankEligible": False}
    return {
        "checks.json": encode(report),
        **{
            k + ".csv": publish.rows(rows)
            for k, rows in [
                ("scope", corrected),
                ("weights", weights),
                ("timing", trials),
                ("actions", stress),
                ("cost", hotspots.table(recording["profiles"])),
            ]
        },
    }


def scripts():
    return {
        f.name: checksum(f)
        for f in sorted(HERE.iterdir())
        if f.suffix in (".inc", ".py")
    }


def write(root, cache, target):
    require(
        not target.exists() or not list(target.iterdir()),
        "empty result directory required",
    )
    data = collect(root, cache)
    changes = (root / "corrected.xz").read_bytes()
    files = validate(data, json.loads(lzma.decompress(changes)))
    files.update(
        {"corrected.xz": changes, "fixed.xz": lzma.compress(encode(data), preset=3)}
    )
    target.mkdir(parents=True, exist_ok=True)
    for name, value in files.items():
        (target / name).write_bytes(value)
    seal = {
        "files": {name: checksum(target / name) for name in files},
        "code": scripts(),
        "previous": {
            d: checksum(assess.PREVIOUS / (d + ".json.xz")) for d in bench.DAY
        },
        "rankEligible": False,
    }
    (target / "manifest.json").write_bytes(encode(seal))
    print(digest(seal))


def verify(target):
    seal = bench.load(target / "manifest.json")
    require(
        seal["code"] == scripts()
        and seal["rankEligible"] is False
        and seal["previous"]
        == {d: checksum(assess.PREVIOUS / (d + ".json.xz")) for d in bench.DAY},
        "stale execution code or inputs",
    )
    rows = validate(
        reconcile.unpack(target / "fixed.xz"), reconcile.unpack(target / "corrected.xz")
    )
    require(
        set(seal["files"]) == set(rows) | {"fixed.xz", "corrected.xz"}
        and all(
            checksum(target / name) == stamp for name, stamp in seal["files"].items()
        ),
        "stale files",
    )
    for name, raw in rows.items():
        require(
            (target / name).read_bytes() == raw, ("table no longer reconstructs", name)
        )
    return digest(seal)


if __name__ == "__main__":
    if sys.argv[1] == "check":
        print(verify(Path(sys.argv[2]) if len(sys.argv) > 2 else DEST))
    elif sys.argv[1] == "collect":
        write(*map(Path, sys.argv[2:]))
    elif sys.argv[1] == "brief":
        gather(*map(Path, sys.argv[2:]), brief=True)
    else:
        raise ValueError("unknown operation")
