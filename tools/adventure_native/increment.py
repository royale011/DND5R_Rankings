"""Time an isolated change and an additional policy. Never modify an actual class."""

import os, sys, json, shutil, subprocess, hashlib
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from host_compare import run, limit, phys, ms, check


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(dest):
    check(not dest.exists(), "existing receipt")
    cores = phys.physical_cpus()[:16]
    limit(cores)
    work = dest.parent / "isolated"
    work.mkdir()
    try:
        check(shutil.disk_usage(work).free > 301 << 30, "reserve")
        compiler = shutil.which("g++")
        flags = [
            "-O3",
            "-ffp-contract=off",
            "-fno-fast-math",
            "-std=c++17",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-pthread",
        ]
        env = dict(os.environ, TEMP=str(work), TMP=str(work), TMPDIR=str(work))
        limit(cores[:1])
        exe = work / ("edited.exe" if os.name == "nt" else "edited")
        run(
            [
                compiler,
                *flags,
                str(BASE / "revision.cpp"),
                "-o",
                str(exe),
                *(["-static"] if os.name == "nt" else []),
            ],
            env=env,
        )
        limit(cores)
        record = {}
        for mode in ("edit", "strategy"):
            place = work / mode
            t = ms()
            result = json.loads(
                run(
                    [
                        str(exe),
                        str(len(cores)),
                        str(BASE / "actors.txt"),
                        str(place),
                        mode,
                    ]
                )
            )
            elapsed = ms() - t
            result.update(
                outerMS=elapsed,
                receipts={f.name: checksum(f) for f in sorted(place.glob("*"))},
            )
            record[mode] = result
        check(
            record["edit"]["receipts"]["updated.bin"]
            == record["edit"]["receipts"]["independent.bin"],
            "new results differ",
        )
        runs = []
        for n, args in enumerate((["--calibrate", "--runs", "3"], ["--runs", "3"])):
            p = work / f"pass{n}.json"
            run([sys.executable, "-IB", str(BASE / "tune.py"), str(p), *args], env=env)
            runs.append(json.loads(p.read_bytes()))
        record.update(
            cores=len(cores),
            platform=sys.platform,
            node=run(["node", "--version"]),
            tuning=runs,
            rankEligible=False,
        )
        dest.write_text(
            json.dumps(record, separators=(",", ":"), sort_keys=True), encoding="ascii"
        )
    finally:
        limit(cores)
        check(work.parent == dest.parent and not work.is_symlink(), "invalid temp")
        shutil.rmtree(work)


if __name__ == "__main__":
    try:
        main(Path(sys.argv[1]).resolve())
    except subprocess.CalledProcessError as e:
        print(e.stderr[:1550], file=sys.stderr)
        raise SystemExit(e.returncode)
