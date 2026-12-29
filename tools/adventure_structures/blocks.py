"""Measure independently verifiable result blocks. No trial can certify itself."""

from __future__ import annotations

import json
import mmap
import os
import shutil
import ssl
import struct
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from host_compare import BASE, PROOF, SIZE, SOURCE, check, digest, limit, ms, phys, run


def table(data):
    check(len(data) == SIZE and digest(data) == PROOF, "not the accepted reference")
    text = (BASE / "mine.txt").read_bytes()
    check(digest(text) == SOURCE, "input mismatch")
    lines = text.splitlines()

    def ids(lines):
        groups = {}
        return [groups.setdefault(line, len(groups)) for line in lines]

    roster = ids(lines[14:-2])
    board = ids(lines[2:14])
    header = [len(roster), len(board), max(roster) + 1, max(board) + 1, *roster, *board]
    result = {}
    width = 480
    for i, key in enumerate(roster):
        for j, condition in enumerate(board):
            at = (i * len(board) + j) * width
            part = data[at : at + width]
            check(result.setdefault((key, condition), part) == part, "ambiguous alias")
    check(len(result) == header[2] * header[3], "not a rectangle")
    return struct.pack("<" + "H" * len(header), *header) + b"".join(
        result[k] for k in sorted(result)
    )


def check_file(path, reference, *, method="compare"):
    n = len(reference)
    check(path.stat().st_size == 16 * n, "invalid block count")
    with path.open("rb") as fp:
        if method == "sha":
            proof = digest(reference)
            for _ in range(16):
                check(digest(fp.read(n)) == proof, "wrong digest")
        elif method == "compare":
            buf = bytearray(n)
            for _ in range(16):
                check(fp.readinto(buf) == n and buf == reference, "changed bytes")
        else:
            raise ValueError(method)
        check(not fp.read(1), "trailing bytes")


def breakdown(path, raw, tmp, node, cpp, cores):
    proof = digest(raw)
    ref = tmp / "ref.bin"
    ref.write_bytes(raw)
    size = len(raw)
    test = {}

    def measure(name, action):
        rows = []
        for _ in range(6):
            start = ms()
            action()
            rows.append(ms() - start)
        test[name] = rows[1:]

    def scan():
        with path.open("rb") as f:
            for _ in range(16):
                check(len(f.read(size)) == size, "partial scan")

    def reuse():
        space = bytearray(size)
        with path.open("rb") as f:
            for _ in range(16):
                check(f.readinto(space) == size, "partial scan")

    limit(cores[:1])
    measure("read", scan)
    measure("into", reuse)
    measure("check", lambda: check_file(path, raw, method="sha"))
    measure("streamMatch", lambda: check_file(path, raw))
    test["cppMatch"] = json.loads(run([str(cpp), str(path), str(ref), str(size)]))
    nodeout = json.loads(run([node, str(BASE / "compare.mjs"), str(path), proof]))
    test["nodeMatch"] = nodeout["match"]
    test["nodeSha"] = nodeout["sha"]
    ref.unlink()
    memory = path.read_bytes()
    with (
        path.open("rb") as fp,
        mmap.mmap(fp.fileno(), 0, access=mmap.ACCESS_READ) as mapped,
        memoryview(memory) as view,
        memoryview(mapped) as hot,
    ):

        def single(buf):
            for i in range(16):
                check(digest(buf[i * size : (i + 1) * size]) == proof, "mismatch")

        measure("ramSha", lambda: single(view))
        measure("mappedSha", lambda: single(hot))

        def equal():
            for i in range(16):
                check(memory[i * size : (i + 1) * size] == raw, "unequal")

        measure("ramSliceMatch", equal)

        def one(j):
            return digest(hot[j * size : (j + 1) * size])

        for w in sorted({1, 2, 4, 8, len(cores)}):
            if w > len(cores):
                continue
            limit(cores[:w])

            def fresh(w=w):
                with ThreadPoolExecutor(w) as pool:
                    check(list(pool.map(one, range(16))) == [proof] * 16, "mismatch")

            measure("mappedPoolNew" + str(w), fresh)
            with ThreadPoolExecutor(w) as pool:

                def parallel():
                    check(list(pool.map(one, range(16))) == [proof] * 16, "mismatch")

                measure("mappedPool" + str(w), parallel)
    return test


def run_all(tmp, cores):
    check(digest((BASE / "mine.txt").read_bytes()) == SOURCE, "unknown input")
    limit(cores[:1])
    cxx, node = shutil.which("g++"), shutil.which("node")
    args = [cxx, "-std=c++17", "-O3", "-pthread", "-Wall", "-Wextra", "-Werror"]
    if os.name == "nt":
        args.append("-static")
    progs = {}
    for name in ("mine", "factor", "compare"):
        path = tmp / (name + (".exe" if os.name == "nt" else ""))
        run(args + [str(BASE / (name + ".cpp")), "-o", str(path)])
        progs[name] = str(path)
    dest = tmp / "batch.bin"

    def command(mode, w, n=16):
        cmd = [
            progs["mine" if mode == "baseline" else "factor"],
            str(w),
            str(n),
            str(BASE / "mine.txt"),
            str(dest),
        ]
        if mode != "baseline":
            cmd.append(mode)
        return cmd

    run(command("baseline", 1, 1))
    raw = dest.read_bytes()
    dest.unlink()
    compact = table(raw)
    checks = {}
    for mode, ref in [("full", raw), ("packed", compact)]:
        run(command(mode, 1))
        check_file(dest, ref)
        checks[mode] = breakdown(dest, ref, tmp, node, progs["compare"], cores)
        dest.unlink()
    tested = []
    for w in sorted({1, min(8, len(cores)), len(cores)}):
        limit(cores[:w])
        for n in [1, 16]:
            for j in range(5):
                modes = ["baseline", "full", "packed"]
                for mode in modes[j % 3 :] + modes[: j % 3]:
                    ref = compact if mode == "packed" else raw
                    cmd = command(mode, w, n)
                    tick = ms()
                    info = run(cmd)
                    stop = ms()
                    with dest.open("rb+") as fd:
                        os.fsync(fd.fileno())
                    synced = ms()
                    if n == 1:
                        check(dest.read_bytes() == ref, "single mismatch")
                    else:
                        check_file(dest, ref)
                    end = ms()
                    dest.unlink()
                    tested.append(
                        dict(
                            json.loads(info),
                            mode=mode,
                            workers=w,
                            batch=n,
                            trial=j,
                            wall=stop - tick,
                            sync=synced - stop,
                            verify=end - synced,
                            through=end - tick,
                        )
                    )
        print("verified", w, len(tested), flush=True)
    return {
        "cores": len(cores),
        "platform": sys.platform,
        "node": run([node, "-p", 'process.version+" / "+process.versions.v8']),
        "ssl": ssl.OPENSSL_VERSION,
        "compiler": run([cxx, "-dumpfullversion"]),
        "original": PROOF,
        "packed": digest(compact),
        "sizes": [SIZE, len(compact)],
        "measurements": checks,
        "results": tested,
    }


if __name__ == "__main__":
    cores = phys.physical_cpus()[:16]
    root = Path(sys.argv[1]).resolve()
    check(not root.exists(), "existing output")
    work = root.parent / "analysis"
    work.mkdir(exist_ok=False)
    try:
        os.environ.update(
            TMP=str(work),
            TMPDIR=str(work),
            TEMP=str(work),
            UV_THREADPOOL_SIZE="1",
            NODE_OPTIONS="--v8-pool-size=1",
        )
        try:
            result = run_all(work, cores)
        except Exception as exc:
            if hasattr(exc, "stderr"):
                print(exc.stderr[:900], file=sys.stderr)
            raise
        root.write_text(
            json.dumps(result, sort_keys=True, separators=(",", ":")), encoding="ascii"
        )
    finally:
        limit(cores)
        for n in ("mine", "factor", "compare", "mine.exe", "factor.exe", "compare.exe"):
            v = work / n
            if v.is_file() and not v.is_symlink():
                v.unlink()
        work.rmdir()
