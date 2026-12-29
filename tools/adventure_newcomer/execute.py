"""Run isolated batches on separate approved physical lanes. One budget per node."""

import sys, time, shutil, signal, subprocess
from pathlib import Path
from time import perf_counter_ns as tick
from strength.physical_workers import Job, run_jobs, physical_cpus
from strength.adventure.chain_catalog import require
from strength.node_memory import Budget, MiB, load
from strength.adventure.validation import encode

HERE = Path(__file__).resolve().parent


def jobs(src, dest, n, variant):
    dest.mkdir()
    t = tick()
    result = run_jobs(
        [
            Job(
                str(i),
                [
                    sys.executable,
                    "-B",
                    str(HERE / "field.py"),
                    str(src),
                    str(dest),
                    str(i),
                    str(n),
                    variant,
                ],
                timeout=600,
            )
            for i in range(n)
        ],
        n,
    )
    require(len(result) == n, "lost lane")
    for r in result:
        require(
            not r.exitcode
            and not r.timed_out
            and not r.error
            and not r.stdout_truncated,
            (r.key, r.stderr.decode(errors="replace")[-960:]),
        )
    print("execution", round((tick() - t) / 1e9, 4), flush=True)


def execute(kit, src, dest, variants):
    sys.path.insert(0, str(kit))
    from devices import guarded

    cpus = physical_cpus()
    n = len(cpus)
    require(
        0 < n <= 16
        and not dest.exists()
        and dest.resolve().is_relative_to("/tmp")
        and shutil.disk_usage(Path.home()).free > 301 << 30
        and shutil.disk_usage("/tmp").free > 4 << 30,
        "limits",
    )
    dest.mkdir()
    node = Budget(load(), recover=256 * MiB)
    t = tick()
    data = []
    with guarded(cpus) as (_, watch):
        for style in variants:
            until = tick()
            while watch() > 65 and tick() - until < 90_000_000_000:
                time.sleep(1)
            require(
                watch() < 75 and shutil.disk_usage(Path.home()).free > 301 << 30,
                "reduce pressure",
            )
            for i in range(n):
                require(node.claim(i, 1024 * MiB, n), "low memory")
            start = tick()
            chk = []
            pauses = []
            pause = dest / "wait"
            proc = subprocess.Popen(
                [
                    sys.executable,
                    "-B",
                    str(Path(__file__)),
                    "lanes",
                    str(src),
                    str(dest / style),
                    str(n),
                    style,
                ],
                start_new_session=True,
            )
            try:
                while proc.poll() is None:
                    temp = watch()
                    if temp >= 82 and not pause.exists():
                        pause.touch(exist_ok=False)
                        pauses.append([tick() - start])
                    elif pause.exists() and temp < 68:
                        pause.unlink()
                        pauses[-1].append(tick() - start)
                    margin = node.poll(1, n + 1)
                    require(
                        margin.allowance > 0 and margin.free > margin.reserved,
                        "resource pressure",
                    )
                    chk.append([tick() - start, temp])
                    time.sleep(0.05)
            finally:
                if pause.exists():
                    pause.unlink()
                    pauses[-1].append(tick() - start)
                if proc.poll() is None:
                    proc.send_signal(signal.SIGINT)
                    proc.wait()
            end = tick()
            require(proc.returncode == 0, "failed batch")
            for i in range(n):
                node.release(i)
            data.append(
                dict(
                    variant=style,
                    before=until - t,
                    started=start - t,
                    ended=end - t,
                    heat=chk,
                    pauses=pauses,
                )
            )
            (dest / "samples.json").write_bytes(encode(dict(samples=data, init=t, n=n)))
            print(
                style,
                "wall",
                (end - start) * 1e-9,
                "temp",
                max(v[1] for v in chk),
                flush=True,
            )


if __name__ == "__main__":
    if sys.argv[1] == "lanes":
        jobs(*map(Path, sys.argv[2:4]), int(sys.argv[4]), sys.argv[5])
    else:
        execute(*map(Path, sys.argv[1:4]), sys.argv[4:])
