"""Finite Windows execution of the same volunteer rotation. No calls to a live checkout."""

import hashlib, json, os, time, sys, subprocess, shutil, gzip
from pathlib import Path

from contextlib import ExitStack

base = Path(__file__).resolve().parent
sys.path.insert(0, str(base))
from devices import check, guarded, limit, phys
from node_memory import Budget, MiB, load

clock = time.perf_counter_ns


def sha(b):
    return hashlib.sha256(b).hexdigest()


def encode(x):
    return json.dumps(
        x, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode()


def process(core, mode, start, count, index, workers):
    limit((core,))
    sys.path[:0] = [str(base / "study"), str(base / "repo")]
    os.chdir(base / "repo")
    import target_order as task
    from field_report import read_manifest
    import inspect

    # The Linux affinity setter is the only host-dependent line in the worker.
    src = inspect.getsource(task.process)
    affinity = "os.sched_setaffinity(0, {cpus[assignment]})"
    check(src.count(affinity) == 1, "affinity moved")
    exec(
        compile(
            src.replace(affinity, "assert cpus[assignment] == core"),
            "<physical worker>",
            "exec",
        ),
        dict_scope := dict(vars(task), core=core),
    )
    task.CONFIG = task.driver.schedule(base / "signed13")
    task.BOOKS = {
        n: read_manifest(base / (n + "-data")) for n in ("fieldC", "fieldCold")
    }
    task.MODE = mode
    task.PLAN = sha((base / "entry.json").read_bytes() + mode.encode())
    dict_scope.update(CONFIG=task.CONFIG, BOOKS=task.BOOKS, MODE=mode, PLAN=task.PLAN)
    cases = list(range(start, start + count))[index::workers]
    check(
        dict_scope["process"](index, cases, base / mode, [core] * workers)
        == len(cases),
        "lost open",
    )


def group(mode, start, count, n):
    t = clock()
    check(
        os.name == "nt"
        and base.is_relative_to(Path(os.environ["LOCALAPPDATA"]).resolve() / "Temp")
        and 0 <= start < 572
        and 0 < count <= 40
        and start + count <= 572
        and 1 <= n <= 4,
        "unscoped task",
    )
    check(
        (mode == "witness" and start == 299 and count == 1) or mode == "all",
        "unknown mode",
    )
    source = (base / "entry.json").read_bytes()
    for name, h in json.loads(source).items():
        p = base / name
        check(
            p.resolve().is_relative_to(base) and sha(p.read_bytes()) == h, "stale input"
        )
    limitset = load()
    check(limitset.maximum_used is not None, "ceiling")
    budget = Budget(limitset, recover=512 * MiB)
    check(budget.claim("rotations", (n + 1) * 1024 * MiB, 1), "budget")
    devices = phys.physical_cpus()[:n]
    check(len(devices) == n, "cores")
    limit(devices)

    def health():
        w = budget.poll(1, 2)
        check(
            w.free >= w.reserved
            and w.allowance > 0
            and shutil.disk_usage(base).free > 8 * 1024**3,
            "insufficient reserve",
        )

    folder = base / mode
    folder.mkdir(exist_ok=True)
    keys = [folder / f"{i}.gz" for i in range(start, start + count)]
    check(not any(p.exists() for p in keys), "duplicate")
    stamp = sha(source + mode.encode())
    readings = []
    with guarded(devices) as (_, watch), ExitStack() as stack:
        health()
        children = []
        try:
            for k, core in enumerate(devices):
                err = stack.enter_context((base / f"{mode}-{start}-{k}.log").open("xb"))
                children.append(
                    subprocess.Popen(
                        [
                            sys.executable,
                            "-B",
                            str(Path(__file__).resolve()),
                            "worker",
                            str(core),
                            mode,
                            str(start),
                            str(count),
                            str(k),
                            str(n),
                        ],
                        stdout=err,
                        stderr=err,
                    )
                )
            while any(c.poll() is None for c in children):
                health()
                readings.append(watch())
                check(clock() - t < 270e9, "timeout")
                time.sleep(0.6)
            if any(c.returncode for c in children):
                for k, c in enumerate(children):
                    if c.returncode:
                        print(
                            (base / f"{mode}-{start}-{k}.log").read_text(
                                errors="replace"
                            )[-1100:],
                            file=sys.stderr,
                        )
                raise ValueError("incomplete trial")
        finally:
            for c in children:
                if c.poll() is None:
                    c.terminate()
            for c in children:
                c.wait(timeout=10)
    records = []
    raw = bytearray()
    for i, p in enumerate(keys, start):
        b = p.read_bytes()
        v = json.loads(gzip.decompress(b))
        check(
            v["i"] == i
            and v["seal"] == stamp
            and v["proof"] == sha(encode([stamp, i, v["rows"]])),
            "lost receipt",
        )
        records.append([i, len(b), sha(b)])
        raw.extend(b)
    final = base / f"answer-{mode}-{start}.gz"
    with final.open("xb") as output:
        output.write(raw)
        output.flush()
        os.fsync(output.fileno())
    check(final.read_bytes() == raw, "persistence")
    print(
        json.dumps(
            dict(
                mode=mode,
                first=start,
                count=count,
                wall=clock() - t,
                cores=n,
                stamp=stamp,
                work=records,
                checksum=sha(raw),
                gpuPeak=max(readings),
                maximum=limitset.maximum_used,
                python=sys.version.split()[0],
                trialOnly=True,
            )
        )
    )


if __name__ == "__main__":
    if sys.argv[1] == "worker":
        process(int(sys.argv[2]), sys.argv[3], *map(int, sys.argv[4:8]))
    else:
        group(sys.argv[1], *map(int, sys.argv[2:5]))
