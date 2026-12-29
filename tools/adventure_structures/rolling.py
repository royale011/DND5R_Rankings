"""Compare folded execution against the direct reference on two operating systems."""

import json
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from blocks import table
from host_compare import BASE, PROOF, check, limit, ms, phys, run
from updates import experiment


def all_runs(out):
    work = out.parent / "accept"
    work.mkdir()
    cpus = phys.physical_cpus()[:16]
    limit(cpus[:1])
    try:
        os.environ.update(TMP=str(work), TEMP=str(work), TMPDIR=str(work))
        cxx = shutil.which("g++")
        args = [cxx, "-O3", "-std=c++17", "-pthread", "-Wall", "-Wextra", "-Werror"]
        if os.name == "nt":
            args.append("-static")
        ex = {}
        for label in ["mine", "factor", "delta"]:
            ex[label] = str(work / (label + (".exe" if os.name == "nt" else "")))
            run([*args, str(BASE / (label + ".cpp")), "-o", ex[label]])
        source = BASE / "mine.txt"
        tests = experiment(source, ex["delta"], ex["mine"], work, ex["factor"])
        temp = work / "result.bin"
        run([ex["mine"], "1", "1", str(source), str(temp)])
        raw = temp.read_bytes()
        compact = table(raw)
        temp.unlink()
        rows = []
        for n in (1, 16):
            for w in sorted({1, min(8, len(cpus)), len(cpus)}):
                limit(cpus[:w])
                for r in range(6):
                    for fold in [False, True] if r % 2 == 0 else [True, False]:
                        args = [
                            ex["factor"],
                            str(w),
                            str(n),
                            str(source),
                            str(temp),
                            "packed",
                        ]
                        if fold:
                            args.append("fold")
                        tick = ms()
                        body = run(args)
                        stop = ms()
                        with temp.open("rb+") as f:
                            os.fsync(f.fileno())
                        synced = ms()
                        with temp.open("rb") as f:
                            for _ in range(n):
                                check(f.read(len(compact)) == compact, "fold drift")
                            check(not f.read(1), "trailing data")
                        finish = ms()
                        temp.unlink()
                        j = json.loads(body)
                        rows.append(
                            [
                                n,
                                w,
                                r,
                                fold,
                                j["after"],
                                j["load"],
                                j["work"],
                                stop - tick,
                                synced - stop,
                                finish - synced,
                                finish - tick,
                            ]
                        )
        return {
            "platform": sys.platform,
            "cores": len(cpus),
            "node": run(["node", "--version"]),
            "compiler": run([cxx, "-dumpfullversion"]),
            "reference": PROOF,
            "verification": tests,
            "columns": [
                "batch",
                "workers",
                "repeat",
                "fold",
                "calls",
                "load",
                "compute",
                "wall",
                "sync",
                "audit",
                "through",
            ],
            "rows": rows,
        }
    finally:
        limit(cpus)
        check(work.parent == out.parent and not work.is_symlink(), "work directory")
        shutil.rmtree(work)


if __name__ == "__main__":
    dest = Path(sys.argv[1]).resolve()
    check(not dest.exists(), "existing file")
    dest.write_text(
        json.dumps(all_runs(dest), separators=(",", ":"), sort_keys=True),
        encoding="ascii",
    )
