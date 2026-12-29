"""Bounded host-side staging vs a native command queue without device timing."""

from pathlib import Path
import sys, os, math, shutil, json, subprocess
from time import perf_counter_ns as tick
from threading import Thread, BoundedSemaphore, Event
from queue import Queue, Empty

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from pipeline import Native, measure
from devices import device_selection, guarded, limit, profile
from long_queue import wire
from cooperate import team, pin
from packet import check, sha, prepare
from independent import Seeds
from cold import input_data


def overlap(depth, n, make, send, accept, bind, *, bad=-1):
    # The capacity counts in-flight packets, not just items waiting in a queue.
    # Completion of the read does not release the slot; validation does.
    if depth not in (1, 2, 3) or n <= 0:
        raise ValueError("invalid pipeline")
    space = BoundedSemaphore(depth)
    abort = Event()
    incoming = Queue(maxsize=depth)
    received = Queue(maxsize=depth)
    errors = []
    rows = [[0] * 7 for i in range(n)]
    out = []
    origin = tick()

    def take(q):
        while not abort.is_set():
            try:
                return q.get(timeout=0.1)
            except Empty:
                continue
        return None

    def work(lane):
        try:
            bind(lane)
            for i in range(n):
                if abort.is_set():
                    return
                r = rows[i]
                if lane == 0:
                    r[0] = tick()
                    while not space.acquire(timeout=0.1):
                        if abort.is_set():
                            return
                    r[1] = tick()
                    buf = make(i)
                    r[2] = tick()
                    incoming.put_nowait((i, buf))
                elif lane == 1:
                    item = take(incoming)
                    if item is None:
                        return
                    check(item[0] == i, "submission order")
                    r[3] = tick()
                    result = send(item[1])
                    r[4] = tick()
                    received.put_nowait((i, result))
                else:
                    item = take(received)
                    if item is None:
                        return
                    check(item[0] == i, "read order")
                    r[5] = tick()
                    blob = item[1] if bad != i else b""
                    accept(i, blob)
                    out.append(blob)
                    r[6] = tick()
                    space.release()
        except BaseException as e:
            errors.append(e)
            abort.set()

    threads = [Thread(target=work, args=(k,)) for k in (2, 1, 0)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    stop = tick()
    if errors:
        raise errors[0]
    check(
        len(out) == n and all(a[6] <= b[6] for a, b in zip(rows, rows[1:])),
        "partial result",
    )
    check(
        all(rows[i - depth][6] <= rows[i][1] for i in range(depth, n)),
        "overwritten slot",
    )

    def active(field):
        return sum(r[field + 1] - r[field] for r in rows)

    def idle(field):
        return sum(b[field] - a[field + 1] for a, b in zip(rows, rows[1:]))

    return b"".join(out), dict(
        first=rows[0][6] - origin,
        stage=active(1),
        issue=active(3),
        verifyInside=active(5),
        batchNS=stop - origin,
        blocked=active(0),
        submitIdle=idle(3),
        checkIdle=idle(5),
        waitSubmit=sum(r[3] - r[2] for r in rows),
        waitVerify=sum(r[5] - r[4] for r in rows),
        drain=stop - rows[-1][4],
        tail=sorted(r[6] - r[1] for r in rows)[math.ceil(0.95 * n) - 1],
    )


class Rejected(RuntimeError):
    pass


def hosts(ctx, cpus, depth, n, round_no, bad=-1):
    native, gpu, plan, jobs, template, waves, fix, cpu, work = ctx
    stats = dict(decode=0, compare=0)

    def make(ix):
        return fix.replace(template.start, waves[ix % 4][0])

    def accept(ix, raw):
        if raw != waves[ix % 4][1]:
            raise Rejected("rejected bytes")
        a = tick()
        values = plan.results(raw, jobs, 8192)
        b = tick()
        check(wire(values) == waves[ix % 4][2], "changed score")
        stats["decode"] += b - a
        stats["compare"] += tick() - b

    t = tick()
    retry = []
    try:
        out, times = overlap(
            depth, n, make, gpu.execute, accept, lambda k: pin(cpus[-3 + k]), bad=bad
        )
        check(bad == -1, "missed fault")
    except Rejected:
        check(bad == 3, "real mismatch")
        pieces = []
        times = {}
        for i in range(n):
            value = cpu.execute(make(i))
            accept(i, value)
            pieces.append(value)
            retry.append(i)
        out = b"".join(pieces)
    end = tick()
    f = work / "host.out"
    with f.open("xb") as target:
        target.write(out)
        target.flush()
        os.fsync(target.fileno())
    saved = tick()
    check(f.read_bytes() == out, "readback")
    result = sha(out)
    f.unlink()
    used = sum(l for l, m in gpu.buffers)
    check(used <= gpu.limit and native.peak() <= 1024 << 20, "processor budget")
    return dict(
        depth=depth,
        mode="threads",
        count=n,
        round=round_no,
        proof=result,
        total=tick() - t,
        flush=saved - end,
        read=tick() - saved,
        peakBytes=native.peak(),
        deviceBytes=used,
        hostFrameBytes=len(template.start) * depth,
        replayed=retry,
        **times,
        **stats,
    )


def run(root, out, cpus, backend, monitor):
    os.environ.update(
        TMP=str(root), TEMP=str(root), TMPDIR=str(root), XDG_CACHE_HOME=str(root)
    )
    if os.name != "nt":
        os.nice(6)
    plan, Runtime, Session, kernel = prepare(root)
    signed = json.loads((BASE / "controls.json").read_bytes())
    check(signed["kernel"] == kernel, "kernel changed")
    cpu = team(root, cpus)
    native = fix = gpu = None
    try:
        fix = Seeds(cpu, root, plan)
        jobs, template, waves = input_data(kernel, plan, cpu, fix, signed)
        monitor(True)
        # Permit normal driver helper placement; restrict the actual submitter.
        devices = [p for _, p in Runtime().devices()]
        slot = device_selection(devices, backend)
        check(slot is not None and devices[slot] in signed["devices"], "unqualified")
        gpu = Session(devices[slot][0])
        check(gpu.properties == devices[slot], "driver changed")
        native = Native(cpu, root, gpu)
        ctx = (native, gpu, plan, jobs, template, waves, fix, cpu, root)
        pin(cpus[-1])
        initial = native.peak()
        runs = []
        for n in (1, 2, 3):
            hosts(ctx, cpus, n, 8, -1)
            measure(ctx, n, 8, "inline", -1, profiled=False)
        for j in range(6):
            variants = [1, 2, 3][j % 3 :] + [1, 2, 3][: j % 3]
            for depth in variants if j < 3 else variants[::-1]:
                modes = ["inline", "threads", "deferred"]
                if depth == 1:
                    modes.append("instrumented")
                shift = j % len(modes)
                for name in modes[shift:] + modes[:shift]:
                    if os.name != "nt":
                        monitor()
                    if name == "threads":
                        v = hosts(ctx, cpus, depth, 256, j)
                    else:
                        v = measure(
                            ctx,
                            depth,
                            256,
                            "inline" if name == "instrumented" else name,
                            j,
                            profiled=name == "instrumented",
                        )
                        v["mode"] = name
                    check(v["peakBytes"] <= 1024 << 20, "process envelope")
                    runs.append(v)
            monitor()
        rejected = [hosts(ctx, cpus, n, 8, -1, 3) for n in (1, 2, 3)]
        check(
            len({q["proof"] for q in runs}) == len({q["proof"] for q in rejected}) == 1,
            "different buffers",
        )
        result = dict(
            cores=len(cpus),
            platform=sys.platform,
            devices=devices,
            chosen=slot,
            clock="ns",
            kernel=kernel,
            compiler=subprocess.check_output(
                [cpu.compiler, "-dumpfullversion"], text=True
            ).strip(),
            flags=cpu.flags,
            records=runs,
            initialRSS=initial,
            hashes={
                k: sha((BASE / k).read_bytes())
                for k in (
                    "lanes.py",
                    "buffers.cpp",
                    "pipeline.py",
                    "seed_rows.cpp",
                    "controls.json",
                    "waves.json",
                )
            },
            rejected=rejected,
            rankEligible=False,
        )
        out.write_text(
            json.dumps(result, sort_keys=True, separators=(",", ":")), encoding="ascii"
        )
    finally:
        if native:
            native.close()
        if gpu:
            gpu.close()
        if fix:
            fix.close()
        cpu.close()


def main(out):
    check(not out.exists(), "new receipt")
    hw = profile(out.parent, 1024, None, 300 << 30)
    cpus = hw["physical"][: hw["cap"]]
    check(len(cpus) > 3 and hw["budgetMiB"] >= 1024, "resource budget")
    limit(cpus)
    work = out.parent / "separate"
    work.mkdir()
    try:
        with guarded(cpus) as (backend, monitor):
            run(work, out, cpus, backend, monitor)
    finally:
        check(work.parent == out.parent and not work.is_symlink(), "work changed")
        shutil.rmtree(work)


if __name__ == "__main__":
    check(sys.argv[2:] == ["--run"], "explicit approval")
    main(Path(sys.argv[1]).resolve())
