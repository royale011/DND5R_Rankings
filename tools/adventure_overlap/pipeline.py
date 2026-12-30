"""One, two or three fixed slots on the same in-order queue with identical commands."""

import ctypes as C
import json, sys, os, struct, subprocess, shutil, math
from array import array
from time import perf_counter_ns as tick
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from cold import input_data
from devices import device_selection, guarded, profile, limit
from cooperate import team, pin
from long_queue import wire
from packet import prepare, sha, check
from independent import Seeds
from contextlib import contextmanager

ptr = C.c_void_p
U = C.c_uint32
Q = C.c_uint64
Verify = C.CFUNCTYPE(C.c_int, U, ptr, U)
FUNCTIONS = (
    "clEnqueueWriteBuffer",
    "clEnqueueReadBuffer",
    "clEnqueueNDRangeKernel",
    "clSetKernelArg",
    "clFlush",
    "clWaitForEvents",
    "clFinish",
    "clGetEventProfilingInfo",
    "clReleaseEvent",
)


def address(v):
    return v.value if isinstance(v, ptr) else int(v)


class Native:
    def __init__(self, cpu, root, gpu, workers=False):
        binary = root / ("staging.dll" if os.name == "nt" else "staging.so")
        subprocess.run(
            [
                cpu.compiler,
                *cpu.flags,
                str(BASE / ("workers.cpp" if workers else "buffers.cpp")),
                "-o",
                str(binary),
                *(["-lpsapi"] if os.name == "nt" else []),
            ],
            check=True,
            timeout=45,
        )
        self.lib = C.CDLL(str(binary))
        self.call = self.lib.pipeline
        self.call.argtypes = [
            ptr,
            ptr,
            U,
            U,
            ptr,
            U,
            ptr,
            ptr,
            ptr,
            ptr,
            ptr,
            C.c_int,
            ptr,
        ]
        self.call.restype = C.c_int
        if workers:
            self.stages = self.lib.stages
            self.stages.argtypes = [*self.call.argtypes, C.c_int, C.c_int]
            self.stages.restype = C.c_int
        self.peak = self.lib.process_peak
        self.peak.restype = C.c_size_t
        self.peak.argtypes = []
        self.methods = (ptr * len(FUNCTIONS))(
            *(C.cast(getattr(gpu.cl.lib, k), ptr) for k in FUNCTIONS)
        )

    def close(self):
        if os.name == "nt":
            import _ctypes

            _ctypes.FreeLibrary(self.lib._handle)


@contextmanager
def slots(gpu, depth, shape, profiled):
    h = gpu.cl
    _, nj, ne, np, nb = struct.unpack_from("<5I", shape)
    sizes = (nj * 4, ne * 4, np * 4, nb * 4, nb // 4 * 15 * 8, nj // 16 * 15 * 8)
    check(
        1 <= depth <= 3
        and depth * sum(sizes) <= gpu.limit
        and nj == 16 * 73
        and nb == 4 * 73 * 256,
        "unsupported capacity",
    )
    (device,) = [v for v, p in h.devices() if p == gpu.properties]
    code = C.c_int()
    queue = h.clCreateCommandQueue(
        gpu.context, device, 2 if profiled else 0, C.byref(code)
    )
    check(queue and not code.value, "queue profiling unavailable")
    buffers = []
    try:
        for _ in range(depth):
            for k, width in enumerate(sizes):
                item = h.clCreateBuffer(
                    gpu.context, 4 if k < 4 else 1, width, None, C.byref(code)
                )
                check(item and not code.value, "unavailable buffer")
                buffers.append(item)
        handles = [queue, *gpu.kernels, *buffers]
        yield (ptr * len(handles))(*(address(v) for v in handles)), sum(sizes) * depth
    finally:
        h.clFinish(queue)
        for item in buffers:
            h.clReleaseMemObject(item)
        h.clReleaseCommandQueue(queue)


def measure(context, depth, count, style, trial, fault=-1, profiled=True):
    native, gpu, plan, jobs, template, waves, fix, cpu, work = context
    frame = template.start
    n = 73 * 120
    start = tick()
    seeds = array("I", (s for row in waves for s in row[0]))
    truth = b"".join(v[1] for v in waves)
    output = C.create_string_buffer(n * count)
    steps = (Q * (16 * count))()
    goal = [r[2] for r in waves]
    decoded = verified = 0

    def decode(ix, block):
        nonlocal decoded, verified
        before = tick()
        rows = plan.results(block, jobs, 8192)
        done = tick()
        check(wire(rows) == goal[ix % 4], "unrounded result mismatch")
        decoded += done - before
        verified += tick() - done

    @Verify
    def validate(i, address, width):
        try:
            if width != n:
                return 0
            decode(i, C.string_at(address, width))
            return 1
        except Exception:
            return 0

    fp = (ptr * len(FUNCTIONS))(*native.methods)
    if not profiled:
        fp[7] = None
    with slots(gpu, depth, frame, profiled) as (v, device_bytes):
        opened = tick()
        use_stages = style == "native"
        check(not use_stages or not profiled, "separate host and device timer runs")
        fn = native.stages if use_stages else native.call
        code = fn(
            fp,
            v,
            depth,
            count,
            frame,
            len(frame) // 4,
            seeds.buffer_info()[0],
            fix.tables.buffer_info()[0],
            truth,
            output,
            steps,
            fault,
            validate if style != "deferred" else None,
            *(native.pins if use_stages else []),
        )
        retired = tick()
        data = output.raw
        retried = []
        if code:
            check(code == 3 and fault >= 0, "unverified native arm")
            # Reject all staged outputs, even the already checked prefix.
            data = []
            for i in range(count):
                block = cpu.execute(waves[i % 4][3])
                check(block == waves[i % 4][1], "fallback mismatch")
                decode(i, block)
                retried.append(i)
                data.append(block)
            data = b"".join(data)
        else:
            check(fault == -1, "missed fault")
            if style == "deferred":
                for i in range(count):
                    decode(i, data[n * i : n * (i + 1)])
        accepted = tick()
    closed = tick()
    dst = work / "buffers.out"
    with dst.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    synced = tick()
    check(
        dst.read_bytes() == data and data == truth * (count // 4),
        "unequal primary records",
    )
    token = sha(data)
    dst.unlink()
    end = tick()
    if code:
        return dict(
            code=code, depth=depth, replayed=retried, proof=token, total=end - start
        )
    visits = [list(steps[16 * i : 16 * i + 16]) for i in range(count)]

    def total(index):
        return sum(row[index] for row in visits)

    check(
        all(
            (use_stages or r[8] <= r[9]) and r[12] >= r[14] and r[12] > r[0]
            for r in visits
        ),
        "invalid timestamp",
    )
    # Event times are in the device clock domain. Only form differences there.
    gaps = [max(0, b[8] - a[9]) for a, b in zip(visits, visits[1:])]
    return dict(
        depth=depth,
        mode=style,
        round=trial,
        count=count,
        proof=token,
        setup=opened - start,
        first=(opened - start + visits[0][12]) if style != "deferred" else None,
        firstRaw=opened - start + visits[0][12],
        pipeline=retired - opened,
        stage=total(1),
        issue=total(2),
        wait=total(3),
        makerWait=total(6) if use_stages else None,
        submitWait=total(7) if use_stages else None,
        checkWait=total(8) if use_stages else None,
        inputWait=total(4) if use_stages else None,
        verifyWait=total(5) if use_stages else None,
        profiled=profiled,
        upload=total(4) if profiled else None,
        solve=total(5) + total(6) if profiled else None,
        download=total(7) if profiled else None,
        deviceGap=sum(gaps) if profiled else None,
        eventQuery=total(10),
        verifyInside=total(11),
        decode=decoded,
        compare=verified,
        drain=visits[0][15],
        tailRawOrInline=sorted(r[13] for r in visits)[math.ceil(0.95 * count) - 1],
        allAccepted=accepted - start,
        release=closed - accepted,
        flush=synced - closed,
        read=end - synced,
        total=end - start,
        peakBytes=native.peak(),
        deviceBytes=device_bytes,
        hostFrameBytes=depth * len(frame),
        resultBytes=len(data),
    )


def run(work, out, cpus, backend, monitor):
    os.environ.update(
        TMP=str(work), TEMP=str(work), TMPDIR=str(work), XDG_CACHE_HOME=str(work)
    )
    if os.name != "nt":
        os.nice(6)
    t = tick()
    plan, Runtime, Session, key = prepare(work)
    signed = json.loads((BASE / "controls.json").read_bytes())
    check(signed["kernel"] == key, "kernel changed")
    cpu = team(work, cpus)
    fix = gpu = native = None
    try:
        fix = Seeds(cpu, work, plan)
        jobs, template, waves = input_data(key, plan, cpu, fix, signed)
        setup = tick() - t
        monitor(True)
        t = tick()
        info = [v for _, v in Runtime().devices()]
        index = device_selection(info, backend)
        check(
            index is not None and info[index] in signed["devices"],
            "unmonitored or changed device",
        )
        gpu = Session(info[index][0])
        check(gpu.properties == info[index], "device changed")
        device = tick() - t
        t = tick()
        native = Native(cpu, work, gpu, workers=True)
        native.pins = (cpus[-3], cpus[-2])
        compiled = tick() - t
        pin(cpus[-1])
        context = (native, gpu, plan, jobs, template, waves, fix, cpu, work)
        for w in (1, 2, 3):
            measure(context, w, 8, "native", -1, profiled=False)
        from lanes import hosts

        records = []
        for j in range(6):
            order = [1, 2, 3][j % 3 :] + [1, 2, 3][: j % 3]
            if j >= 3:
                order.reverse()
            for n in order:
                modes = ["inline", "threads", "native"]
                for mode in modes[j % 3 :] + modes[: j % 3]:
                    if os.name != "nt":
                        monitor()
                    item = (
                        hosts(context, cpus, n, 256, j)
                        if mode == "threads"
                        else measure(context, n, 256, mode, j, profiled=False)
                    )
                    check(item["peakBytes"] < 1024 << 20, "insufficient process budget")
                    records.append(item)
            monitor()
        fail = [measure(context, n, 8, "native", 9, 3, False) for n in (1, 2, 3)]
        check(
            len({v["proof"] for v in records}) == 1
            and len({v["proof"] for v in fail}) == 1,
            "unequal",
        )
        result = dict(
            cores=len(cpus),
            platform=sys.platform,
            clock="ns",
            kernel=key,
            devices=info,
            chosen=index,
            compiler=subprocess.check_output(
                [cpu.compiler, "-dumpfullversion"], text=True
            ).strip(),
            flags=cpu.flags,
            hashes={
                k: sha((BASE / k).read_bytes())
                for k in (
                    "workers.cpp",
                    "lanes.py",
                    "buffers.cpp",
                    "pipeline.py",
                    "seed_rows.cpp",
                    "controls.json",
                    "dice_cpu.cpp",
                    "waves.json",
                )
            },
            cpuBuild=setup,
            deviceOpen=device,
            compile=compiled,
            records=records,
            rejected=fail,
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
    check(not out.exists(), "new destination")
    from node_memory import Budget, load, MiB, snapshot

    node = Budget(load(), recover=128 * MiB)
    check(node.claim("pipeline", 1024 * MiB, 1), "insufficient system room")
    first = snapshot()
    check(first is not None, "unknown physical memory")
    hardware = profile(out.parent, 1024, None, 300 << 30)
    cpus = hardware["physical"][: hardware["cap"]]
    check(len(cpus) > 2 and hardware["budgetMiB"] >= 1024, "resources")
    limit(cpus)
    work = out.parent / "staged"
    work.mkdir()
    try:
        with guarded(cpus) as (backend, monitor):
            hits = []

            def guard(*args):
                status = node.poll(1024 * MiB, 2)
                check(
                    status.limiter != "unavailable"
                    and status.free >= status.reserved
                    and status.allowance > 0,
                    "memory drain",
                )
                hits.append(status.free)
                return monitor(*args)

            run(work, out, cpus, backend, guard)
            result = json.loads(out.read_bytes())
            result["nodeBudget"] = dict(
                total=first.total,
                reserved=node.limits.keep(first.total),
                maximum=node.limits.maximum_used,
                checks=len(hits),
                minimumFree=min(hits),
            )
            out.write_text(
                json.dumps(result, separators=(",", ":"), sort_keys=True),
                encoding="ascii",
            )
    finally:
        check(not work.is_symlink() and work.parent == out.parent, "wrong scratch")
        shutil.rmtree(work)


if __name__ == "__main__":
    check(sys.argv[2:] == ["--run"], "explicit approval")
    main(Path(sys.argv[1]).resolve())
