"""Synthetic arrival times for actual independent requests. Research only."""

from pathlib import Path
import sys, os, shutil, subprocess, ctypes as C, json, struct
from time import perf_counter_ns as tick

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from packet import check, prepare, CPU, encode, verify, ice_packet, sha
from devices import guarded, device_selection, limit, profile
from short_queue import tickets, partition, stream


class Join:
    def __init__(self, work, cpu):
        path = work / ("join.dll" if os.name == "nt" else "join.so")
        subprocess.run(
            [cpu.compiler, *cpu.flags, str(HERE / "splice.cpp"), "-o", str(path)],
            check=True,
            timeout=60,
        )
        self.lib = C.CDLL(str(path))
        u = C.c_uint32
        self.f = self.lib.assemble
        self.f.argtypes = (u, C.POINTER(C.c_char_p), C.POINTER(u), C.c_void_p, u)
        self.f.restype = C.c_int

    def merge(self, frames):
        if len(frames) == 1:
            return frames[0]
        n = len(frames)
        check(1 < n <= 32, "group cap")
        total = 20 + sum(len(x) - 20 for x in frames)
        check(0 < total <= 64 << 20, "byte cap")
        out = C.create_string_buffer(total)
        rc = self.f(
            n,
            (C.c_char_p * n)(*frames),
            (C.c_uint32 * n)(*map(len, frames)),
            out,
            total,
        )
        check(rc == 0, "failed cross-stream merge " + str(rc))
        return out.raw

    def close(self):
        if os.name == "nt":
            import _ctypes

            _ctypes.FreeLibrary(self.lib._handle)


def expected(cpu, plan, cases):
    # Independent, full-size reference groups and unrounded JS witnesses.
    gold = {}
    for name, docs in cases.items():
        f, j, n = encode(plan, cpu, cases, (name,))
        buf = cpu.execute(f)
        verify(plan, cases, (name,), buf, j, n)
        gold[name] = buf
    return gold


def batch(engine, plan, cpu, join, expected_rows, values, items, cap, gap, method):
    # All groups are pre-validated independent decisions. No participant can
    # change another's legal choices, resources, policy or RNG stream.
    clock = [0, 0, 0, 0]
    calls = 0
    peak = 0
    restored = [None] * len(items)

    def send(group):
        nonlocal calls, peak
        start = tick()
        groups = partition(group) if method != "direct" else [group]
        if method == "split":
            families = [[g] for g in groups]
        else:
            by = {}
            for g in groups:
                key = g[0].family if g[0].kind == "standard" else g[0].key
                by.setdefault(key, []).append(g)
            families = list(by.values())
        clock[0] += tick() - start
        for family in families:
            a = tick()
            frames = []
            for part in family:
                first = part[0]
                jobs = [job for item in part for job in item.jobs]
                if first.kind == "ice":
                    frames.append(ice_packet(plan, cpu, jobs, first.trials, first.seed))
                else:
                    frames.append(plan.emit(jobs, first.trials, first.seed))
            b = tick()
            frame = join.merge(frames)
            _, nj, _, _, nb = struct.unpack_from("<5I", frame)
            cost = len(frame) - 20 + 120 * (nj // 16 + nb // 4)
            check(cost <= 64 << 20, "excess buffer")
            peak = max(peak, cost)
            c = tick()
            raw = engine.execute(frame)
            e = tick()
            offset = 0
            for group in family:
                for row in group:
                    ix = row.order
                    stop = offset + 120 * len(row.jobs)
                    block = raw[offset:stop]
                    check(
                        restored[ix] is None and block == expected_rows[ix],
                        "invalid order/alias",
                    )
                    v = plan.results(block, row.jobs, row.trials)
                    check(
                        json.dumps(v, separators=(",", ":"), allow_nan=False)
                        == values[ix],
                        "changed unrounded value",
                    )
                    restored[ix] = block
                    offset = stop
            check(offset == len(raw), "surplus response")
            clock[0] += c - b
            clock[1] += b - a
            clock[2] += e - c
            clock[3] += tick() - e
            calls += 1

    result = stream(items, cap, gap, send)
    check(all(restored), "missing response")
    result.update(
        control=result["scheduling"] + clock[0],
        pack=clock[1],
        compute=clock[2],
        verify=clock[3],
        peak=peak,
        calls=calls,
    )
    return result


def run(root, out, cpus, backend, monitor):
    os.environ.update(
        TMP=str(root), TEMP=str(root), TMPDIR=str(root), XDG_CACHE_HOME=str(root)
    )
    if os.name != "nt":
        os.nice(6)
    t = tick()
    cases = json.loads((HERE / "cases.json").read_bytes())
    plan, Runtime, Session, stamp = prepare(root)
    cpu = CPU(root, len(cpus))
    gpu = join = None
    try:
        c = tick()
        join = Join(root, cpu)
        d = tick()
        monitor(True)
        e = tick()
        seen = [v for _, v in Runtime().devices()]
        slot = device_selection(seen, backend)
        check(slot is not None, "no uniquely monitored GPU")
        init = tick()
        gpu = Session(seen[slot][0])
        check(gpu.properties == seen[slot], "stale driver")
        ready = tick()
        oracle = expected(cpu, plan, cases)
        first = encode(plan, cpu, cases, ("small",))[0]
        a = tick()
        check(gpu.execute(first) == oracle["small"], "initial sample")
        first_call = tick() - a
        rows = []
        groups = []

        def test(tag, labels, width, delay_us, controls):
            monitor()
            items, positions = tickets(labels, cases, width, delay_us)
            gold = [
                oracle[k][start * 120 : (start + n) * 120] for k, start, n in positions
            ]
            values = [
                json.dumps(
                    cases[k]["values"][start : start + n],
                    separators=(",", ":"),
                    allow_nan=False,
                )
                for k, start, n in positions
            ]
            ids = [(key, i + j) for key, i, n in positions for j in range(n)]
            check(len(ids) == len(set(ids)), "duplicate job")
            groups.append(
                dict(
                    tag=tag,
                    requestCount=len(items),
                    jobs=len(ids),
                    width=width,
                    spacingUS=delay_us,
                    labels=labels,
                    digest=sha(b"".join(gold)),
                    order=sha(json.dumps(ids, separators=(",", ":")).encode()),
                )
            )
            options = [
                (device, *params) for device in ("cpu", "gpu") for params in controls
            ]
            for round_no in range(8):
                perm = options[round_no:] + options[:round_no]
                if round_no % 2:
                    perm.reverse()
                for device, policy, cap, window, method in perm:
                    rec = batch(
                        cpu if device == "cpu" else gpu,
                        plan,
                        cpu,
                        join,
                        gold,
                        values,
                        items,
                        cap,
                        window,
                        method,
                    )
                    rows.append(
                        [tag, round_no, device, policy, *[rec[k] for k in cols]]
                    )

        cols = [
            "total",
            "control",
            "pack",
            "compute",
            "verify",
            "first",
            "p50",
            "p95",
            "worst",
            "idle",
            "waves",
            "calls",
            "peak",
        ]

        def burst(width=1, combined=False):
            arms = [("single", width, 0, "direct"), ("ready", 384, 0, "split")]
            if combined:
                arms.append(("stitched", 384, 0, "join"))
            return arms

        test("sparse", ["ticket6"], 1, 0, burst())
        test("train", ["extra0"], 1, 0, burst())
        test("held", ["extra1"], 1, 0, burst())
        test("held3", ["extra1"], 3, 0, burst(3))
        test("fast", ["real-256"], 1, 0, burst())
        test("middle", ["real-2048"], 1, 0, burst())
        test("attack", ["new1"], 1, 0, burst())
        test(
            "mixed",
            ["extra1", "real-2048", "extra0", "real-8192", "boundaries", "real-256"],
            1,
            0,
            burst(combined=True),
        )
        test(
            "families",
            ["extra0", "new1", "ticket6", "ticket3"],
            1,
            0,
            burst(combined=True),
        )
        for gap in (50, 500):
            test(
                "spaced" + str(gap),
                ["extra1"],
                1,
                gap,
                [
                    ("single", 1, 0, "direct"),
                    ("ready", 32, 0, "split"),
                    ("wait200", 32, 200, "split"),
                    ("wait600", 32, 600, "split"),
                ],
            )
        test(
            "widths",
            ["extra1"],
            1,
            0,
            [("cap" + str(n), n, 0, "split") for n in (2, 4, 8, 16, 32, 48, 73)],
        )
        monitor()
        result = dict(
            cores=len(cpus),
            platform=sys.platform,
            devices=seen,
            chosen=slot,
            kernel=stamp,
            flags=cpu.flags,
            compiler=subprocess.check_output(
                [cpu.compiler, "-dumpfullversion"], text=True
            ).strip(),
            columns=["tag", "round", "device", "method", *cols],
            clock="ns",
            groups=groups,
            rows=rows,
            hashes={
                k: sha((HERE / k).read_bytes())
                for k in (
                    "short_bench.py",
                    "short_queue.py",
                    "devices.py",
                    "packet.py",
                    "dice_cpu.cpp",
                    "ice.inc",
                    "splice.cpp",
                    "cases.json",
                )
            },
            cpuPreparation=tick_delta(c, t),
            mergePreparation=tick_delta(d, c),
            enumerate=tick_delta(init, e),
            initialize=tick_delta(ready, init),
            firstGpu=first_call,
            rankEligible=False,
        )
        out.write_text(
            json.dumps(result, sort_keys=True, separators=(",", ":")), encoding="ascii"
        )
    finally:
        if gpu:
            gpu.close()
        if join:
            join.close()
        cpu.close()


def tick_delta(a, b):
    return a - b


def main(out):
    check(not out.exists(), "must use a new receipt")
    info = profile(out.parent, 512, None, 300 << 30)
    cpus = info["physical"][: info["cap"]]
    check(info["budgetMiB"] >= 512 and len(cpus) > 1, "resource budget")
    limit(cpus)
    work = out.parent / "short-check"
    work.mkdir()
    try:
        with guarded(cpus) as (backend, monitor):
            run(work, out, cpus, backend, monitor)
    finally:
        check(
            not work.is_symlink() and work.parent == out.parent,
            "ambiguous working folder",
        )
        shutil.rmtree(work)


if __name__ == "__main__":
    check(sys.argv[2:] == ["--run"], "requires an approved local measurement")
    main(Path(sys.argv[1]).resolve())
