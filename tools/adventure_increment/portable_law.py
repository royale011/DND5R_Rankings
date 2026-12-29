"""Run the isolated numerical subproblem on an available second node."""

from pathlib import Path
import sys, time, os, subprocess, json, hashlib, shutil, gzip

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from host_compare import limit, check
from devices import guarded, phys
from node_memory import load, Budget, MiB


def stamp(b):
    return hashlib.sha256(b).hexdigest()


def run():
    start = time.perf_counter_ns
    tick = start()
    check(
        Path.cwd().resolve() == BASE and not (BASE / "law.exe").exists(),
        "use fresh folder",
    )
    guard = Budget(load(), recover=384 * MiB)
    check(guard.claim("law", 512 * MiB, 1), "budget")
    cores = phys.physical_cpus()
    check(bool(cores), "no physical execution core")
    limit(cores[:1])

    def permit():
        w = guard.poll(1, 2)
        check(
            w.free >= w.reserved
            and w.allowance > 0
            and shutil.disk_usage(BASE).free > 8 * 1024**3,
            "limits",
        )

    permit()
    rows = (BASE / "jobs").read_bytes()
    check(
        len(rows.splitlines()) == 14610
        and stamp(rows) == (BASE / "jobs.sha256").read_text().strip(),
        "wrong input",
    )
    compiler = shutil.which("g++")
    check(compiler, "no compiler")
    flags = ["-O3", "-std=c++17", "-fno-fast-math", "-ffp-contract=off"]
    version = subprocess.check_output([compiler, "--version"], text=True).splitlines()[
        0
    ]
    seq = ["cap", "full", "full", "cap"]
    records = []
    heat = []
    trial = start()
    previous = None
    with guarded(cores[:1]) as (_, monitor):
        permit()
        heat.append(monitor())
        before = start()
        subprocess.run(
            [
                compiler,
                *flags,
                "absorb.cpp",
                "-o",
                "law.exe",
                *(["-lpsapi"] if os.name == "nt" else []),
            ],
            check=True,
            timeout=40,
        )
        compiled = start() - before
        for i, name in enumerate(seq):
            permit()
            heat.append(monitor())
            path = BASE / f"{i}.answers"
            with (BASE / "jobs").open("rb") as f, path.open("xb") as out:
                at = start()
                with subprocess.Popen(
                    [str(BASE / "law.exe"), name], stdin=f, stdout=out
                ) as proc:
                    try:
                        while proc.poll() is None:
                            try:
                                proc.wait(timeout=1.25)
                            except subprocess.TimeoutExpired:
                                permit()
                                heat.append(monitor())
                                check(start() - at < 120_000_000_000, "stalled")
                        check(not proc.returncode, "solver")
                    finally:
                        if proc.poll() is None:
                            proc.terminate()
                out.flush()
                os.fsync(out.fileno())
            elapsed = start() - at
            data = [
                list(map(float, line.split()))
                for line in path.read_bytes().splitlines()
            ]
            check(
                len(data) == 14610
                and all(
                    len(r) == 13 and 0 <= r[2] <= 1 and r[-1] < 1e-10 for r in data
                ),
                "response",
            )
            binary = json.dumps(
                [r[:4] for r in data], separators=(",", ":"), allow_nan=False
            ).encode()
            if previous is None:
                previous = binary
                (BASE / "values.gz").write_bytes(gzip.compress(binary, mtime=0))
            check(previous == binary, "mismatched analytical moments")
            records.append(
                dict(
                    mode=name,
                    wall=elapsed,
                    accepted=start() - at,
                    solve=int(sum(r[10] for r in data)),
                    peak=int(max(r[9] for r in data)),
                    cells=int(sum(r[5] for r in data)),
                )
            )
    print(
        json.dumps(
            dict(
                source=stamp((BASE / "absorb.cpp").read_bytes()),
                input=stamp(rows),
                values=stamp(previous),
                cores=1,
                compiler=version,
                flags=flags,
                compile=compiled,
                setup=trial - tick,
                total=start() - tick,
                items=records,
                devicePeak=max(heat),
                rankEligible=False,
            )
        ),
        flush=True,
    )


if __name__ == "__main__":
    run()
