"""Outer clocks and cross-checks only. Neither solver is driven event by event."""

import hashlib, json, os, sys, subprocess, shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from host_compare import limit, phys, ms, run, check


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def signature(path):
    return sha(path.read_bytes())


def exercise(cores, where, programs, plan):
    expected = json.loads((ROOT / "digests.json").read_bytes())
    rows = []
    for index, (kind, n, label) in enumerate(plan):
        limit(cores[:n])
        group = ROOT / (kind + ".txt")
        ids = [r.split(" ", 1)[0] for r in group.read_text().splitlines()]
        folder = where / "out"
        folder.mkdir()
        args = [*programs[label], str(n), str(group)]
        if label != "js":
            args.append(str(ROOT / "actors.txt"))
        packed = label.endswith("Batch")
        cmd = [*args, str(folder)] + (["bundle"] if packed else [])
        t = ms()
        run(cmd, cwd=where)
        stop = ms()
        names = {"run.bin"} if packed else {i + ".trace" for i in ids}
        check(
            (packed or len(names) == len(ids))
            and set(p.name for p in folder.iterdir()) == names,
            "scenario count",
        )

        def flush(i):
            p = folder / (i + ".trace")
            with p.open("rb+") as f:
                os.fsync(f.fileno())

        def proof(i):
            p = folder / (i + ".trace")
            check(
                not p.is_symlink() and signature(p) == expected[i][0],
                "journal mismatch " + i,
            )
            return p.stat().st_size

        if packed:
            p = folder / "run.bin"
            with p.open("rb+") as f:
                os.fsync(f.fileno())
            synced = ms()
            size = 0
            with p.open("rb") as f:
                for i in ids:
                    length = int.from_bytes(f.read(4), "little")
                    check(0 < length < 32 << 20, "block size")
                    body = f.read(length)
                    check(
                        len(body) == length and sha(body) == expected[i][0],
                        "bundle mismatch " + i,
                    )
                    size += len(body)
                check(not f.read(1), "trailing data")
        else:
            with ThreadPoolExecutor(n) as pool:
                list(pool.map(flush, ids))
                synced = ms()
                size = sum(pool.map(proof, ids))
        end = ms()
        for name in names:
            (folder / name).unlink()
        folder.rmdir()
        rows.append(
            dict(
                arm=label,
                cores=n,
                series=kind,
                iteration=index,
                count=len(ids),
                bytes=size,
                processMS=stop - t,
                syncMS=synced - stop,
                readMS=end - synced,
                totalMS=end - t,
            )
        )
        print(
            label, n, kind, len(ids), round(stop - t, 2), round(end - t, 2), flush=True
        )
    return rows


def main(output):
    check(not output.exists(), "stale results")
    check(shutil.disk_usage(output.parent).free > 301 << 30, "disk reserve")
    cpus = phys.physical_cpus()[:16]
    check(len(cpus) >= 8, "need at least 8 physical cores")
    limit(cpus[:1])
    work = output.parent / "timed"
    work.mkdir()
    try:
        os.environ.pop("ORACLE", None)
        os.environ.update(
            TMP=str(work),
            TMPDIR=str(work),
            TEMP=str(work),
            OMP_NUM_THREADS="1",
            OPENBLAS_NUM_THREADS="1",
            NODE_OPTIONS="--v8-pool-size=1",
            UV_THREADPOOL_SIZE="1",
        )
        binary = work / ("t5.exe" if os.name == "nt" else "t5")
        cxx, node = shutil.which("g++"), shutil.which("node")
        build = [
            cxx,
            "-O3",
            "-std=c++17",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-pthread",
            "-fno-fast-math",
            "-ffp-contract=off",
        ]
        if os.name == "nt":
            build.append("-static")
        tick = ms()
        run([*build, str(ROOT / "column.cpp"), "-o", str(binary)])
        buildMS = ms() - tick
        programs = dict(
            js=[node, "--v8-pool-size=1", str(ROOT / "reference.mjs")],
            cpp=[str(binary)],
        )
        programs["compact"] = [node, "--v8-pool-size=1", str(ROOT / "compact.mjs")]
        for name in ["cpp", "compact"]:
            programs[name + "Batch"] = programs[name]
        actors = work / "actors.txt"
        run([*programs["js"], "actors", str(actors)])
        check(
            actors.read_bytes() == (ROOT / "actors.txt").read_bytes(), "different party"
        )
        plan = []
        for n in sorted({1, 8, len(cpus)}):
            for j in range(4):
                order = ["js", "cpp"] if j in (0, 3) else ["cpp", "js"]
                plan.extend(("single" if n == 1 else "batch", n, m) for m in order)
        plan.extend([("all", 8, m) for m in ("cpp", "js")])
        if sys.argv[2:] == ["compact"]:
            plan = []
            for n in sorted({1, 8, len(cpus)}):
                for scope in ["single", "batch"] if n == 1 else ["batch", "all"]:
                    types = (
                        ["compact", "cpp", "compactBatch", "cppBatch"]
                        if n != 1
                        else ["compact", "cpp"]
                    )
                    for r in range(4):
                        plan.extend(
                            (scope, n, k)
                            for k in types[r % len(types) :] + types[: r % len(types)]
                        )
        if sys.argv[2:] == ["timed"]:
            plan = []
            for n in sorted({8, len(cpus)}):
                for order in (
                    ("js", "compact", "cpp"),
                    ("compact", "cpp", "js"),
                    ("cpp", "js", "compact"),
                ):
                    plan.extend(("timed", n, arm) for arm in order)
        check(sys.argv[2:] in ([], ["timed"], ["compact"]), "unknown schedule")
        results = exercise(cpus, work, programs, plan)
        record = dict(
            platform=sys.platform,
            cores=len(cpus),
            node=run([node, "-p", 'process.version+" / "+process.versions.v8']),
            gxx=run([cxx, "-dumpfullversion"]),
            inputs={
                f: signature(ROOT / f)
                for f in (
                    "actors.txt",
                    "timed.txt",
                    "all.txt",
                    "single.txt",
                    "batch.txt",
                    "digests.json",
                    "index.json",
                    "reference.mjs",
                    "column.cpp",
                    "compact.mjs",
                    "bench.py",
                )
            },
            compileMS=buildMS,
            rows=results,
            rankEligible=False,
        )
        output.write_text(
            json.dumps(record, separators=(",", ":"), sort_keys=True), encoding="ascii"
        )
    finally:
        limit(cpus)
        check(
            work.parent == output.parent and not work.is_symlink(), "altered directory"
        )
        shutil.rmtree(work)


if __name__ == "__main__":
    try:
        main(Path(sys.argv[1]).resolve())
    except subprocess.CalledProcessError as error:
        print(error.stderr[:2000], file=sys.stderr)
        raise SystemExit(error.returncode)
