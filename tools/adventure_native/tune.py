"""Opt-in calibration of the T5 task. No ranking or accuracy decisions."""

from __future__ import annotations

import argparse, json, os, shutil, sys, subprocess
from pathlib import Path
from statistics import median

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from host_compare import run, limit, digest, check, ms
import placement
from spool_bench import trial


def plan(exe, work, source, proof, env, metric, cache, manual, refresh, repeat, retain):
    options = placement.candidates(
        env["physical"],
        env["groups"],
        env["budgetMiB"],
        env["cap"],
        ["group", "background", "files"],
    )
    slots = {p.name: p for p in options}
    check(bool(slots), "not enough working memory")
    default = next(p for p in reversed(options) if p.mode == "group")
    scope = dict(
        env,
        task="4C",
        source=digest(source.read_bytes()),
        objective=metric,
        candidates=list(slots),
        writer=digest((BASE / "spool.cpp").read_bytes()),
        schedule=digest((BASE / "tune.py").read_bytes()),
        policy=digest((BASE / "placement.py").read_bytes()),
        validator=digest((BASE / "spool_bench.py").read_bytes()),
        header=digest((BASE / "native_time.hpp").read_bytes()),
        engine=digest((BASE / "column.cpp").read_bytes()),
        party=digest((BASE / "actors.txt").read_bytes()),
        checked=placement.token(proof),
    )
    start = ms()
    saved = placement.read_cache(cache, scope, slots)
    times = {}
    choice = default.name
    reason = "unmeasured"
    expected = None
    if manual:
        check(manual in slots, "override not feasible")
        choice = manual
        reason = "manual"
    elif saved and not refresh:
        choice = saved["selected"]
        reason = "reused"
        expected = saved["expectMS"]
    elif refresh:
        times = {name: [] for name in slots}
        order = list(slots)
        for j in range(6):
            perm = order[j:] + order[:j]
            if j % 2:
                perm.reverse()
            for k in perm:
                p = slots[k]
                r = trial(
                    exe, work, p.cpus, p.mode, source, proof, j, reserve=env["reserve"]
                )
                check(
                    r["peakBytes"] <= env["budgetMiB"] << 20,
                    "measured memory over budget",
                )
                times[k].append(
                    dict(
                        verified=True,
                        totalMS=r["totalMS"],
                        firstVerifiedMS=r["firstVerifiedMS"],
                        peak=r["peakBytes"],
                    )
                )
        choice, reason = placement.choose(times, default.name, metric)
        expected = median(row[metric] for row in times[choice])
        placement.write_cache(cache, scope, choice, expected)
        fresh = placement.read_cache(cache, scope, slots)
        check(
            fresh is not None and fresh["selected"] == choice,
            "cache inconsistency",
        )
    spent = ms() - start
    selected = slots[choice]
    runs = []
    # Verification is never optional on a cache hit or an explicit override.
    for i in range(repeat):
        row = trial(
            exe,
            work,
            selected.cpus,
            selected.mode,
            source,
            proof,
            100 + i,
            reserve=env["reserve"],
            retain=retain,
        )
        check(row["peakBytes"] <= env["budgetMiB"] << 20, "runtime memory over budget")
        runs.append(row)
    slow = expected is not None and median(r[metric] for r in runs) > 1.35 * expected
    if slow and not manual and placement.read_cache(cache, scope, slots):
        cache.unlink(missing_ok=True)
    return dict(
        scope=placement.token(scope),
        choice=choice,
        default=default.name,
        reason=reason,
        calibrateMS=spent,
        history=times,
        runs=runs,
        expectMS=expected,
        invalidated=slow,
        rankEligible=False,
    )


def main(args):
    dest = args.result.resolve()
    check(not dest.exists(), "new destination required")
    service = dest.parent
    tick = ms()
    env = placement.profile(
        service, args.memory_mib, args.cores, args.reserve_gib << 30
    )
    cpus = env["physical"]
    proof = json.loads((BASE / "digests.json").read_bytes())
    source = BASE / (args.batch + ".txt")
    check(
        all(t.split()[0] in proof for t in source.read_text().splitlines()),
        "unverified case",
    )
    work = service / ("tune-" + dest.stem)
    work.mkdir()
    try:
        os.environ.update(TMP=str(work), TEMP=str(work), TMPDIR=str(work))
        cxx = shutil.which("g++")
        limit(cpus[:1])
        flags = [
            "-std=c++17",
            "-pthread",
            "-O3",
            "-ffp-contract=off",
            "-fno-fast-math",
            "-Wall",
            "-Wextra",
            "-Werror",
        ]
        if os.name == "nt":
            flags += ["-static", "-lpsapi"]
        exe = work / ("column-writer.exe" if os.name == "nt" else "column-writer")
        run([cxx, str(BASE / "spool.cpp"), *flags, "-o", str(exe)])
        env.update(
            compiler=run([cxx, "-dumpfullversion"]),
            options=flags,
            python=sys.version.split()[0],
        )
        setup = ms() - tick
        cache = service / ("t5-" + args.batch + "-" + args.metric + ".cache")
        raw = plan(
            exe,
            work,
            source,
            proof,
            env,
            args.metric,
            cache,
            args.manual,
            args.calibrate,
            args.runs,
            args.keep,
        )
        end = ms()
        raw.update(
            setupMS=setup,
            totalMS=end - tick,
            cores=len(cpus),
            platform=sys.platform,
            groups=env["groups"],
            budget=env["budgetMiB"],
            compiler=env["compiler"],
        )
        dest.write_text(
            json.dumps(raw, sort_keys=True, separators=(",", ":")), encoding="ascii"
        )
        print(raw["choice"], raw["reason"], raw["invalidated"], flush=True)
        exe.unlink()
        if not args.keep:
            work.rmdir()
    finally:
        limit(cpus)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("result", type=Path)
    p.add_argument("--cores", type=int)
    p.add_argument("--memory-mib", type=int, default=512)
    p.add_argument("--reserve-gib", type=int, default=300)
    p.add_argument(
        "--metric", choices=("totalMS", "firstVerifiedMS"), default="totalMS"
    )
    p.add_argument(
        "--batch", choices=("all", "timed", "batch", "single"), default="timed"
    )
    p.add_argument("--manual")
    p.add_argument("--calibrate", action="store_true")
    p.add_argument("--runs", type=int, default=1)
    p.add_argument("--keep", action="store_true")
    args = p.parse_args()
    check(1 <= args.runs <= 8, "runs")
    check(args.reserve_gib >= 300, "preserve disk headroom")
    try:
        main(args)
    except subprocess.CalledProcessError as e:
        print(e.stderr[:1200], file=sys.stderr)
        raise SystemExit(e.returncode)
