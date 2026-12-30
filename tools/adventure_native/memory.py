"""One identical volume and throughput/latency schedule on both hosts."""

import sys, subprocess, hashlib, json, shutil, os
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from host_compare import limit, phys, check, run

EXPECTED = "c4cb897446b7336f6fdc83e7c3cec9dd073e94076e78c5d8586dcac282ee01f4"


from placement import caches


def main(dest):
    src = BASE / "volume.bin"
    check(hashlib.sha256(src.read_bytes()).hexdigest() == EXPECTED, "not signed")
    check(not dest.exists(), "new receipt")
    cpus = phys.physical_cpus()[:16]
    limit(cpus[:1])
    groups = caches(cpus)
    check(
        sorted(i for size, ids in groups for i in ids) == list(cpus)
        and min(len(e[1]) for e in groups) >= 8,
        "unexpected physical CPUs",
    )
    work = dest.parent / "probe"
    work.mkdir()
    compiler = shutil.which("g++")
    flags = [
        "-std=c++17",
        "-O3",
        "-fno-fast-math",
        "-ffp-contract=off",
        "-pthread",
        "-Wall",
        "-Wextra",
        "-Werror",
    ]
    if os.name == "nt":
        flags += ["-static"]
    try:
        os.environ.update(TMP=str(work), TEMP=str(work), TMPDIR=str(work))
        exe = work / ("memory.exe" if os.name == "nt" else "memory")
        run([compiler, *flags, str(BASE / "memory.cpp"), "-o", str(exe)])
        plans = {"one": groups[0][1][2:3], "same": groups[0][1][:8]}
        if len(groups) == 2:
            plans["second"] = groups[1][1][:8]
            plans["split"] = groups[0][1][:4] + groups[1][1][:4]
            plans["all"] = list(cpus)
        plans["latency"] = plans["one"]
        results = {}
        if sys.argv[2:] == ["repeat"]:
            plans = {
                "singlePass": plans["one"],
                "latency": plans["latency"],
                "sustained": plans["one"],
                "sustained8": plans["same"],
            }
        for mode, affinity in plans.items():
            os.environ["T5_MEMORY_REPEAT"] = (
                ("0" if mode in ("singlePass", "latency") else "5")
                if sys.argv[2:] == ["repeat"]
                else "1"
            )
            limit(affinity)
            out = run(
                [
                    str(exe),
                    "linked" if mode == "latency" else str(src),
                    *map(str, affinity),
                ]
            )
            samples = []
            for line in out.splitlines():
                label, *v = line.split()
                samples.append([label, *map(int, v)])
            check(len(samples) == (98 if mode == "latency" else 64), "missing timing")
            results[mode] = samples
            print(mode, len(affinity), len(samples), flush=True)
        doc = dict(
            cores=len(cpus),
            platform=sys.platform,
            node=run(["node", "--version"]),
            compiler=run([compiler, "-dumpfullversion"]),
            flags=flags,
            groups=groups,
            placement=plans,
            stamp=EXPECTED,
            records=results,
            columns=[
                "pattern",
                "set",
                "threads",
                "repeat",
                "layout",
                "queries",
                "cpuNS",
                "wallNS",
                "exactSumBits",
            ],
            rankEligible=False,
        )
        dest.write_text(
            json.dumps(doc, separators=(",", ":"), sort_keys=True), encoding="ascii"
        )
    finally:
        limit(cpus)
        if exe.is_file():
            exe.unlink()
        work.rmdir()


if __name__ == "__main__":
    try:
        main(Path(sys.argv[1]).resolve())
    except subprocess.CalledProcessError as e:
        print(e.stderr[:1450], file=sys.stderr)
        raise SystemExit(e.returncode)
