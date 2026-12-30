"""Use the same full T5 output and a durable writer. No network or remote database."""

from pathlib import Path
import sys, os, json, subprocess, shutil
from contextlib import contextmanager
from threading import Timer

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from host_compare import limit, phys, ms, run, check, digest


def inspect(path, ids, proof):
    count = 0
    with path.open("rb") as f:
        for i in ids:
            n = int.from_bytes(f.read(4), "little")
            check(0 < n <= 32 << 20, "size")
            buf = f.read(n)
            check(n == len(buf) and digest(buf) == proof[i][0], "changed bytes " + i)
            count += n
        check(not f.read(1), "trailing data")
    return count


@contextmanager
def supervised(proc):
    # A blocked child can fail before it prints either progress marker.
    watch = Timer(120, proc.kill)
    watch.start()
    try:
        yield
    finally:
        watch.cancel()
        if proc.poll() is None:
            proc.kill()


def trial(
    exe,
    work,
    cores,
    mode,
    source,
    proof,
    iteration,
    *,
    fault=-1,
    reserve=300 << 30,
    retain=False,
):
    batch = 1 if mode == "files" else 16
    entries = source.read_text(encoding="ascii").splitlines()
    ids = [r.split()[0] for r in entries]
    check(len(set(ids)) == len(ids), "duplicate task")
    limit(cores)
    d = work / f"{mode}-{len(cores)}-{iteration}"
    d.mkdir()
    check(shutil.disk_usage(work).free > reserve + (256 << 20), "space reserve")
    args = [
        str(exe),
        str(source),
        str(BASE / "actors.txt"),
        str(d),
        mode,
        str(fault),
        *map(str, cores),
    ]
    start = ms()
    with (
        subprocess.Popen(
            args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=work, text=True
        ) as proc,
        supervised(proc),
    ):
        first = proc.stdout.readline().split()
        memory = ms()
        check(
            len(first) == 2 and first[0] == "ready" and 0 <= int(first[1]) < len(ids),
            "no first result",
        )
        notice = proc.stdout.readline().split()
        committed = ms()
        check(notice and notice[0] == "published", "no committed result")
        at, n = map(int, notice[1:])
        check(
            n == min(batch, len(ids) - at) and 0 <= at < len(ids) and at % batch == 0,
            "partial write",
        )
        inspect(d / (str(at) + ".dat"), ids[at : at + n], proof)
        usable = ms()
        info = proc.stdout.read()
        status = proc.wait(timeout=120)
        end = ms()
        if fault >= 0:
            check(
                status and "incomplete" in proc.stderr.read(),
                "fault was not propagated",
            )
        else:
            check(not status, proc.stderr.read()[:450])
    paths = sorted(d.glob("*.dat"), key=lambda p: int(p.stem))
    expected = list(range(0, len(ids) if fault < 0 else fault, batch))
    check([int(p.stem) for p in paths] == expected, "missing or surplus block")
    size = sum(
        inspect(path, ids[j : j + batch], proof)
        for j, path in zip(expected, paths, strict=True)
    )
    verified = ms()
    record = dict(
        json.loads(info) if info else {},
        mode=mode,
        cores=len(cores),
        iteration=iteration,
        count=len(ids) if fault < 0 else fault,
        bytes=size,
        firstMemoryMS=memory - start,
        firstCommitMS=committed - start,
        firstVerifiedMS=usable - start,
        savedMS=end - start,
        finalCheckMS=verified - end,
        totalMS=verified - start,
    )
    if fault < 0:
        check(
            record["pending"] <= 2 and record["queuedBytes"] <= 64 << 20,
            "unbounded queue",
        )
        check(record["files"] == len(expected), "missing receipt")
        if len(ids) == 232:
            check(
                0 < record["middle160MS"] <= record["savedMS"],
                "missing interior window",
            )
        if not retain:
            for p in paths:
                p.unlink()
            d.rmdir()
    return record


def main(dest):
    check(not dest.exists(), "existing receipt")
    cpus = phys.physical_cpus()[:16]
    limit(cpus[:1])
    check(len(cpus) >= 8, "same eight-core comparison required")
    work = dest.parent / "runlock"
    work.mkdir()
    try:
        os.environ.update(TMP=str(work), TMPDIR=str(work), TEMP=str(work))
        cxx = shutil.which("g++")
        flags = [
            "-std=c++17",
            "-O3",
            "-ffp-contract=off",
            "-fno-fast-math",
            "-pthread",
            "-Wall",
            "-Wextra",
            "-Werror",
        ]
        exe = work / ("writer.exe" if os.name == "nt" else "writer")
        run(
            [
                cxx,
                *flags,
                str(BASE / "spool.cpp"),
                "-o",
                str(exe),
                *(["-static", "-lpsapi"] if os.name == "nt" else []),
            ]
        )
        proof = json.loads((BASE / "digests.json").read_bytes())
        rows = []
        for count in sorted(set([8, len(cpus)])):
            modes = ["files", "group", "background"]
            for j in range(6):
                order = modes[j % 3 :] + modes[: j % 3]
                if j >= 3:
                    order.reverse()
                for m in order:
                    r = trial(exe, work, cpus[:count], m, BASE / "all.txt", proof, j)
                    rows.append(r)
                print(count, j, flush=True)
        # Interruption after two verified batches. Use only the uncommitted
        # records, without a role change or reordering the case sequence.
        prior = trial(
            exe, work, cpus[:8], "background", BASE / "all.txt", proof, 90, fault=32
        )
        subset = work / "retry.txt"
        subset.write_bytes(
            b"".join((BASE / "all.txt").read_bytes().splitlines(keepends=True)[32:])
        )
        retry = trial(exe, work, cpus[:8], "background", subset, proof, 91)
        check(
            prior["bytes"] + retry["bytes"] == rows[0]["bytes"]
            and prior["count"] + retry["count"] == 232,
            "incomplete retry",
        )
        doc = dict(
            cores=len(cpus),
            platform=sys.platform,
            node=run(["node", "--version"]),
            compiler=run([cxx, "-dumpfullversion"]),
            hashes={
                p.name: digest(p.read_bytes())
                for p in sorted(BASE.iterdir())
                if p.is_file() and p != dest
            },
            records=rows,
            retry=[prior, retry],
            rankEligible=False,
        )
        dest.write_text(
            json.dumps(doc, separators=(",", ":"), sort_keys=True), encoding="ascii"
        )
    finally:
        limit(cpus)
        check(work.parent == dest.parent and not work.is_symlink(), "staging changed")
        shutil.rmtree(work)


if __name__ == "__main__":
    try:
        main(Path(sys.argv[1]).resolve())
    except subprocess.CalledProcessError as e:
        print(e.stderr[:1300], file=sys.stderr)
        raise SystemExit(e.returncode)
