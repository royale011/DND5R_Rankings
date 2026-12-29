"""Run in a fresh staged directory. The outer clock only launches and verifies.

The tested executable does its own parsing, policy, work allocation, exact
reduction, alias expansion and file writes. It never reads the reference.
"""

from __future__ import annotations

import ctypes
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import physical_workers as phys

SOURCE = "8550e17d0dada036a05b284bc954abe9baa7147972bc46a36ab237ecdaaf5911"
PROOF = "546446c2db95f49ec1c8d9eb491dedf45abe4b8f619d60fa2a0fb522bb253633"
SIZE = 566 * 12 * 30 * 16
BASE = Path(__file__).resolve().parent


def check(ok, why):
    if not ok:
        raise ValueError(why)


def digest(src):
    return hashlib.sha256(src).hexdigest()


def ms():
    return time.perf_counter() * 1000


def limit(cpus):
    if os.name == "nt":
        api = ctypes.WinDLL("kernel32", use_last_error=True)
        current = phys._win(api, "GetCurrentProcess", phys.W.HANDLE)
        assign = phys._win(
            api, "SetProcessAffinityMask", phys.W.BOOL, phys.W.HANDLE, ctypes.c_size_t
        )
        mask = sum(1 << c for c in cpus)
        check(
            assign(current(), mask) and phys._windows_affinity(api) == mask,
            "unexpected mask",
        )
    else:
        os.sched_setaffinity(0, cpus)
        check(set(cpus) == os.sched_getaffinity(0), "unexpected mask")


def run(argv, **kw):
    return subprocess.run(
        argv, check=True, capture_output=True, text=True, timeout=180, **kw
    ).stdout.strip()


def evaluate(exe, workers, n, dest):
    check(not dest.exists(), "stale output")
    cmd = [*exe, str(workers), str(n), str(BASE / "mine.txt"), str(dest)]
    start = ms()
    info = run(cmd)
    stopped = ms()
    with dest.open("rb+") as f:
        os.fsync(f.fileno())
    synced = ms()
    row = json.loads(info)
    with dest.open("rb") as f:
        for _ in range(n):
            check(digest(f.read(SIZE)) == PROOF, "different result bytes")
        check(not f.read(1), "extra result")
    done = ms()
    dest.unlink()
    return dict(row, wall=stopped - start, flush=synced - stopped, verify=done - synced)


def read_cost(path):
    # Isolate many small reads from reading the same bytes in a single request.
    # Keep byte verification outside the clock. No network path involved.
    rows = []
    for i in range(5):
        for size in [1024, SIZE] if i % 2 == 0 else [SIZE, 1024]:
            buf = bytearray(SIZE)
            with path.open("rb", buffering=0) as src:
                view = memoryview(buf)
                at = calls = 0
                start = ms()
                while at < len(buf):
                    n = src.readinto(view[at : at + size])
                    if not n:
                        raise EOFError
                    at += n
                    calls += 1
                elapsed = ms() - start
            check(digest(buf) == PROOF, "partial read")
            rows.append([size, calls, elapsed])
    return rows


def experiment(tmp, cores, node, cxx):
    check(digest((BASE / "mine.txt").read_bytes()) == SOURCE, "input changed")
    limit(cores[:1])
    exe = tmp / ("mine.exe" if os.name == "nt" else "mine")
    build = [cxx, "-O3", "-std=c++17", "-pthread", "-Wall", "-Wextra", "-Werror"]
    if os.name == "nt":
        build += ["-static"]
    run(build + [str(BASE / "mine.cpp"), "-o", str(exe)])
    models = {
        "node": [node, "--v8-pool-size=1", str(BASE / "mine.mjs")],
        "cpp": [str(exe)],
    }
    path = tmp / "out.bin"
    run([str(exe), "1", "1", str(BASE / "mine.txt"), str(path)])
    reads = read_cost(path)
    path.unlink()
    rows = []
    for w in sorted({1, min(8, len(cores)), len(cores)}):
        limit(cores[:w])
        for n in (1, 16):
            for trial in range(5):
                for name in list(models) if trial % 2 == 0 else list(reversed(models)):
                    row = evaluate(models[name], w, n, path)
                    rows.append(
                        dict(row, program=name, workers=w, batch=n, trial=trial)
                    )
        print("mine", w, len(rows), flush=True)
    return {
        "source": SOURCE,
        "proof": PROOF,
        "blockBytes": SIZE,
        "rawRead": reads,
        "results": rows,
        "compiler": run([cxx, "-dumpfullversion"]),
        "sources": {
            p.name: digest(p.read_bytes())
            for p in [BASE / "mine.cpp", BASE / "mine.mjs"]
        },
    }


def convoy(tmp, cores, node):
    # Additional cross-host check on a stateful controller with 1000 people.
    x = json.loads((BASE / "convoy.json").read_bytes())
    rows = []

    def trial(i):
        path = tmp / f"r{i}.json"
        env = dict(
            os.environ,
            TRIAL_CASE=json.dumps({"mode": "sparse", "q": x["cases"][i]["q"]}),
        )
        run(
            [
                node,
                "--v8-pool-size=1",
                str(BASE / x["args"][0] / "measure.mjs"),
                str(path),
                *x["args"],
            ],
            env=env,
        )
        got = json.loads(path.read_bytes())
        time_data = got.pop("meter")
        check(got == x["cases"][i], "history mismatch")
        check(
            all(time_data[k] == x["waits"][i][k] for k in ("visits", "skipped")),
            "changed clock",
        )
        path.unlink()
        return time_data["ms"]

    for w in sorted({1, min(8, len(cores)), len(cores)}):
        limit(cores[:w])
        for n in range(1 if w == 1 else 3):
            start = ms()
            with ThreadPoolExecutor(w) as pool:
                internal = list(pool.map(trial, range(20)))
            rows.append(
                {"workers": w, "trial": n, "wall": ms() - start, "inner": sum(internal)}
            )
        print("convoy", w, len(rows), flush=True)
    return {
        "results": rows,
        "events": sum(c["events"] for c in x["cases"]),
        "proof": digest((BASE / "convoy.json").read_bytes()),
    }


@contextmanager
def local_scratch(folder):
    # Use an exclusive child under the caller's staging directory, preserving
    # inherited permissions on Windows. Never delete a non-empty workspace.
    path = folder / "scratch"
    path.mkdir(exist_ok=False)
    try:
        yield path
    finally:
        for name in ("mine", "mine.exe"):
            f = path / name
            if f.is_file() and not f.is_symlink():
                f.unlink()
        path.rmdir()


def main():
    cores = phys.physical_cpus()[:16]
    limit(cores)
    os.environ.update(
        OMP_NUM_THREADS="1",
        OPENBLAS_NUM_THREADS="1",
        UV_THREADPOOL_SIZE="1",
        NODE_OPTIONS="--v8-pool-size=1",
    )
    dest = Path(sys.argv[1])
    check(not dest.exists(), "use a fresh destination")
    node = shutil.which("node")
    cxx = shutil.which("g++")
    doc = {
        "platform": sys.platform,
        "cores": len(cores),
        "node": run([node, "-p", 'process.version+" / "+process.versions.v8']),
    }
    with local_scratch(dest.parent) as d:
        tmp = Path(d).resolve()
        os.environ.update(TMPDIR=str(tmp), TMP=str(tmp), TEMP=str(tmp))
        try:
            for job in sys.argv[2:]:
                if job == "mine":
                    doc[job] = experiment(tmp, cores, node, cxx)
                elif job == "convoy":
                    doc[job] = convoy(tmp, cores, node)
                else:
                    raise ValueError(job)
        finally:
            limit(cores)
    dest.write_text(
        json.dumps(doc, sort_keys=True, separators=(",", ":")), encoding="ascii"
    )


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as ex:
        print(str(ex.stderr)[-1300:], file=sys.stderr)
        raise
