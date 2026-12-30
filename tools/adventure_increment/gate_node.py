"""Run one finite Windows batch of the signed 1E sealed program outside the checkout."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import gzip, os, subprocess, time, sys, shutil, json, hashlib

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from devices import guarded, phys, limit, check
from node_memory import Budget, load, MiB


def sha(data):
    return hashlib.sha256(data).hexdigest()


def run(first, count, wanted):
    check(
        os.name == "nt"
        and Path.cwd().resolve() == BASE
        and BASE.is_relative_to(Path(os.getenv("LOCALAPPDATA")).resolve() / "Temp"),
        "wrong work area",
    )
    clock = time.perf_counter_ns
    start = clock()
    scope = json.loads((BASE / "manifest.json").read_bytes())
    for rel, proof in scope["files"].items():
        p = (BASE / rel).resolve()
        check(
            p.is_relative_to(BASE) and sha(p.read_bytes()) == proof, "unexpected input"
        )
    node = shutil.which("node")
    check(
        subprocess.check_output([node, "--version"], text=True).strip()
        == scope["node"],
        "runtime",
    )
    cpus = phys.physical_cpus()
    check(
        1 <= wanted <= 4 and len(cpus) >= wanted and count in range(1, 33),
        "physical cores",
    )
    active = cpus[:wanted]
    limit(active)
    limits = load()
    check(limits.maximum_used is not None, "no local ceiling")
    memory = Budget(limits, recover=384 * MiB)
    check(memory.claim("1E", 1024 * MiB * (wanted + 1), 1), "memory")
    paths = [str(i) for i in range(first, first + count)]
    check(set(paths) <= scope["cases"].keys(), "unknown batch")
    edition = BASE / "program" / scope["edition"]
    program = BASE / "program/runner.mjs"
    peaks = []

    def permit():
        w = memory.poll(1, 2)
        check(
            w.allowance
            and w.free >= w.reserved
            and shutil.disk_usage(BASE).free > 8 * 1024**3,
            "insufficient margin",
        )

    def task(label):
        q = BASE / "cases" / label
        check(sha(q.read_bytes()) == scope["cases"][label], "uncertified input")
        new = BASE / (label + ".out")
        check(not new.exists(), "prior work")
        before = clock()
        subprocess.run(
            [node, "--v8-pool-size=1", program, edition, q, new],
            check=True,
            timeout=185,
        )
        result = json.loads(new.read_bytes())
        trials = json.loads(q.read_bytes())["tasks"]
        check(
            len(trials) == len(result)
            and [t[0] for t in trials] == [t[0] for t in result],
            "missing role",
        )
        raw = new.read_bytes()
        return [label, clock() - before, sha(raw), gzip.compress(raw, 1, mtime=0)]

    retained = []
    with guarded(active) as (_, watch):
        with ThreadPoolExecutor(len(active)) as pool:
            for offset in range(0, count, len(active)):
                permit()
                peaks.append(watch())
                pending = [
                    pool.submit(task, k) for k in paths[offset : offset + len(active)]
                ]
                try:
                    while any(not f.done() for f in pending):
                        time.sleep(1)
                        permit()
                        peaks.append(watch())
                    retained.extend(f.result() for f in pending)
                except BaseException:
                    for future in pending:
                        future.cancel()
                    raise
        permit()
    blob = b"".join(r[3] for r in retained)
    packed = BASE / f"return-{first}.gz"
    with packed.open("xb") as f:
        f.write(blob)
        f.flush()
        os.fsync(f.fileno())
    check(packed.read_bytes() == blob and len(retained) == count, "failed write")
    print(
        json.dumps(
            dict(
                first=first,
                count=count,
                work=[[a, b, c, len(d)] for a, b, c, d in retained],
                wall=clock() - start,
                checksum=sha(blob),
                cores=len(active),
                node=scope["node"],
                gpuPeak=max(peaks),
                maximum=limits.maximum_used,
                trialOnly=True,
            )
        ),
        flush=True,
    )


if __name__ == "__main__":
    run(*map(int, sys.argv[1:4]))
