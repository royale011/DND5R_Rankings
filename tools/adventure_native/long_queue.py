"""Amortization in a single local session with exact, byte-checked actions."""

from pathlib import Path
import os, sys, shutil, json, subprocess
from time import perf_counter_ns as tick

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from packet import CPU, prepare, sha, check
from independent import Seeds, verify_words
from devices import device_selection, guarded, limit, profile


def wire(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
        allow_nan=False,
    ).encode()


class Template:
    # Compare the actual serialized definition. A hash alone would not be a
    # justification to reuse an action, and a changed order must also miss.
    def __init__(self, rows, n, version, plan):
        self.actions = wire([version, n, rows])
        self.start = plan.emit(rows, n, 0)

    def apply(self, rows, n, version, seeds, fix):
        check(
            self.actions == wire([version, n, rows]) and len(rows) == len(seeds),
            "changed request",
        )
        return fix.replace(self.start, seeds)


def run(root, out, cpus, backend, monitor):
    os.environ.update(
        TMP=str(root), TEMP=str(root), TMPDIR=str(root), XDG_CACHE_HOME=str(root)
    )
    if os.name != "nt":
        os.nice(6)
    check(
        sha((BASE / "waves.json").read_bytes())
        == "8bb66e854573695b811dad5eddf9c784cf007fa942f5b01e2ca02f0e20da736a",
        "original JS required",
    )
    v = json.loads((BASE / "cases.json").read_bytes())["extra1"]
    waves = json.loads((BASE / "waves.json").read_bytes())
    jobs = v["jobs"]
    n = v["trials"]
    check(
        n == 8192
        and len(jobs) == 73
        and len(waves) == 4
        and len({item[0] for group in waves for item in group}) == 292,
        "different coverage",
    )
    start = tick()
    plan, Runtime, Session, kernel = prepare(root)
    cpu = CPU(root, len(cpus))
    gpu = fix = None
    try:
        fix = Seeds(cpu, root, plan)
        common = tick() - start
        monitor(True)
        t = tick()
        info = [v for _, v in Runtime().devices()]
        slot = device_selection(info, backend)
        check(slot is not None, "unmonitored device")
        init = tick()
        gpu = Session(info[slot][0])
        check(gpu.properties == info[slot], "stale driver")
        started = tick()
        # Charge the first GPU dispatch even when the runtime compiles lazily.
        simple = plan.emit(jobs[:1], n, waves[0][0][0])
        t0 = tick()
        warmup = gpu.execute(simple)
        first = tick() - t0
        check(warmup == cpu.execute(simple), "failed startup")
        t1 = tick()
        templates = [Template(g, n, kernel, plan) for g in (jobs, jobs[:1], jobs[1:])]
        built = tick() - t1
        expected = []
        for idx, table in enumerate(waves):
            seeds, values = zip(*table, strict=True)
            rows = templates[0].apply(jobs, n, kernel, seeds, fix)
            frames = [
                plan.emit([job], n, s) for job, s in zip(jobs, seeds, strict=True)
            ]
            for key, frame in enumerate(frames):
                verify_words(rows, key, frame)
            truth = b"".join(cpu.execute(frame) for frame in frames)
            check(
                gpu.execute(rows) == cpu.execute(rows) == truth
                and wire(plan.results(truth, jobs, n)) == wire(values),
                "wrong wave",
            )
            expected.append((seeds, truth, wire(values), sha(rows)))
        # Negative controls: different order, changed salt, versions and counts.
        for rows, m, h in [
            (jobs[::-1], n, kernel),
            ([dict(jobs[0], salt=0), *jobs[1:]], n, kernel),
            (jobs, n, "new"),
            (jobs, n // 2, kernel),
        ]:
            try:
                templates[0].apply(rows, m, h, expected[0][0], fix)
            except ValueError:
                continue
            raise RuntimeError("invalid template reuse")

        def solve(engine, i, mode):
            seeds, truth, values, frame_hash = expected[i % 4]
            begin = tick()
            if mode == "lead":
                x = templates[1].apply(jobs[:1], n, kernel, seeds[:1], fix)
                head = cpu.execute(x)
                check(
                    head == truth[:120]
                    and wire(plan.results(head, jobs[:1], n)[0])
                    == wire(waves[i % 4][0][1]),
                    "first",
                )
                earliest = tick()
                y = templates[2].apply(jobs[1:], n, kernel, seeds[1:], fix)
                data = head + engine.execute(y)
                check(
                    data == truth and wire(plan.results(data, jobs, n)) == values,
                    "broken order",
                )
                return tick() - begin, earliest - begin, 0, 0
            if mode == "pack":
                raw = fix.replace(plan.emit(jobs, n, 0), seeds)
            else:
                raw = templates[0].apply(jobs, n, kernel, seeds, fix)
            encoded = tick()
            data = engine.execute(raw)
            got = tick()
            check(
                data == truth and wire(plan.results(data, jobs, n)) == values,
                "different response",
            )
            stop = tick()
            return stop - begin, stop - begin, encoded - begin, got - encoded

        arms = [
            (engine, mode)
            for engine in ("cpu", "gpu")
            for mode in ("pack", "template", "lead")
        ]
        comparison = []
        for j in range(12):
            for name, mode in arms[j % len(arms) :] + arms[: j % len(arms)]:
                comparison.append(
                    [j, name, mode, *solve(gpu if name == "gpu" else cpu, j, mode)]
                )
        periods = []
        # Interleave 16 windows of 64 per device. Sampling monitors on either
        # side is reported separately. Do not convert replays into new ratings.
        for i in range(16):
            for engine in ("gpu", "cpu") if i % 2 else ("cpu", "gpu"):
                before = monitor()
                active = cpu if engine == "cpu" else gpu
                start = tick()
                timings = [solve(active, j, "template") for j in range(64)]
                total = tick() - start
                periods.append(
                    [
                        i,
                        engine,
                        before,
                        total,
                        *[sum(r[k] for r in timings) for k in (2, 3)],
                    ]
                )
        tail = monitor()
        report = dict(
            platform=sys.platform,
            cores=len(cpus),
            devices=info,
            chosen=slot,
            kernel=kernel,
            compiler=subprocess.check_output(
                [cpu.compiler, "-dumpfullversion"], text=True
            ).strip(),
            clock="ns",
            hashes={
                k: sha((BASE / k).read_bytes())
                for k in (
                    "waves.json",
                    "cases.json",
                    "devices.py",
                    "seed_rows.cpp",
                    "independent.py",
                    "long_queue.py",
                    "packet.py",
                    "dice_cpu.cpp",
                )
            },
            cpuPreparation=common,
            enumerate=init - t,
            initialize=started - init,
            firstGpu=first,
            templates=built,
            comparison=comparison,
            fields=[
                "round",
                "device",
                "mode",
                "total",
                "first",
                "packIfWhole",
                "computeIfWhole",
            ],
            periods=periods,
            periodColumns=[
                "order",
                "device",
                "temperature",
                "total",
                "pack",
                "execute",
            ],
            temperatureEnd=tail,
            answers=[(sha(q[1]), q[-1]) for q in expected],
            negative=4,
            count=73,
            trials=n,
            rankEligible=False,
        )
        out.write_text(
            json.dumps(report, separators=(",", ":"), sort_keys=True), encoding="ascii"
        )
    finally:
        if gpu:
            gpu.close()
        if fix:
            fix.close()
        cpu.close()


def main(out):
    check(not out.exists(), "new receipt")
    info = profile(out.parent, 512, None, 300 << 30)
    cores = info["physical"][: info["cap"]]
    check(info["budgetMiB"] >= 512 and len(cores) > 1, "resource budget")
    limit(cores)
    work = out.parent / "waves"
    work.mkdir()
    try:
        with guarded(cores) as (backend, monitor):
            run(work, out, cores, backend, monitor)
    finally:
        check(not work.is_symlink() and work.parent == out.parent, "invalid work root")
        shutil.rmtree(work)


if __name__ == "__main__":
    check(sys.argv[2:] == ["--run"], "requires an approved local measurement")
    main(Path(sys.argv[1]).resolve())
