"""Measure balanced work assignment on a protected local CPU and a monitored GPU."""

import sys, os, shutil, json, subprocess, ctypes as C
from pathlib import Path
from statistics import median
from time import perf_counter_ns as now
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
import packet
from packet import CPU, prepare, sha, check
from independent import Seeds
from long_queue import Template, wire
from balance import Queue
from devices import device_selection, guarded, limit, profile


def pin(index):
    if os.name == "nt":
        from host_compare import phys

        k = C.WinDLL("kernel32", use_last_error=True)
        get = phys._win(k, "GetCurrentThread", C.c_void_p)
        choose = phys._win(
            k, "SetThreadAffinityMask", C.c_size_t, C.c_void_p, C.c_size_t
        )
        check(0 <= index < 64 and choose(get(), 1 << index), "thread affinity")
    else:
        os.sched_setaffinity(0, {index})
        check(os.sched_getaffinity(0) == {index}, "thread affinity")


def team(root, cores):
    # Configure the existing kernel's worker entry in a fresh compilation
    # directory. Both solo and joint runs use the same worker pool implementation.
    source = (BASE / "dice_cpu.cpp").read_text("utf-8")
    marker = "pool.emplace_back([this] { work(); });"
    check(source.count(marker) == 1 and len(set(cores)) == len(cores), "worker plan")
    mask = ",".join(str(int(i)) for i in cores)
    assigned = (
        "pool.emplace_back([this, i] { const int allowed[]={"
        + mask
        + "}; pin(allowed[i]); work(); });"
    )
    (root / "dice_cpu.cpp").write_text(
        source.replace(marker, assigned), encoding="utf-8"
    )
    shutil.copyfile(BASE / "native_time.hpp", root / "native_time.hpp")
    loc = packet.HERE
    try:
        packet.HERE = root
        return CPU(root, len(cores))
    finally:
        packet.HERE = loc


def run(root, out, cpus, monitor, backend):
    os.environ.update(
        TMP=str(root), TEMP=str(root), TMPDIR=str(root), XDG_CACHE_HOME=str(root)
    )
    if os.name != "nt":
        os.nice(6)
    check(
        sha((BASE / "waves.json").read_bytes())
        == "8bb66e854573695b811dad5eddf9c784cf007fa942f5b01e2ca02f0e20da736a",
        "different witnesses",
    )
    cases = json.loads((BASE / "cases.json").read_bytes())
    waves = json.loads((BASE / "waves.json").read_bytes())
    t = now()
    plan, Runtime, Session, kernel = prepare(root)
    cpu = team(root, cpus)
    merge = os.environ.get("DND5R_COALESCE") == "1"
    from short_bench import Join

    gpu = fix = smaller = join = None
    try:
        fix = Seeds(cpu, root, plan)
        whole = cpu.team
        smaller = cpu.library.team_create(len(cpus) - 1)
        check(smaller, "no smaller pool")
        if merge:
            join = Join(root, cpu)
        cpu_setup = now() - t
        monitor(True)
        start = now()
        devices = [v for _, v in Runtime().devices()]
        slot = device_selection(devices, backend)
        check(slot is not None, "no monitored GPU")
        gpu = Session(devices[slot][0])
        check(devices[slot] == gpu.properties, "device change")
        startup = now() - start
        sources = {}
        for key, doc in [("heavy", cases["extra1"]), ("small", cases["ticket6"])]:
            choices = (
                waves if key == "heavy" else [[(doc["seed"], v) for v in doc["values"]]]
            )
            jobs = doc["jobs"]
            n = doc["trials"]
            group = []
            example = Template(jobs, n, kernel, plan)
            for trace in choices:
                seeds, values = zip(*trace, strict=True)
                raw = example.apply(jobs, n, kernel, seeds, fix)
                expected = cpu.execute(raw)
                check(
                    gpu.execute(raw) == expected
                    and wire(plan.results(expected, jobs, n)) == wire(values),
                    "unrounded result",
                )
                group.append((raw, expected, seeds, wire(values)))
            sources[key] = jobs, n, example, group
        labels = ("cpu", "gpu")
        modes = [
            ("cpu", "all"),
            ("gpu", "all"),
            ("half", "share"),
            ("pull", "share"),
            ("predict", "share"),
            ("pull", "reserve"),
            ("predict", "reserve"),
            ("specialize", "reserve"),
        ]
        choices = [
            ("bulk", ("heavy",) * 48, False),
            ("small", ("small",) * 128, False),
            (
                "mix",
                ("small", "heavy", "small", "small", "heavy", "small", "small", "small")
                * 12,
                False,
            ),
            (
                "prepare",
                ("small", "heavy", "small", "small", "heavy", "small", "small", "small")
                * 12,
                True,
            ),
        ]
        if merge:
            choices = [
                (f"{key}{w}", tasks, recheck)
                for key, tasks, recheck in choices
                for w in ((4,) if key == "bulk" else (1,) if key == "small" else (1, 4))
            ]
        rates = {}
        measures = []
        control = {}
        evidence = {}
        high = monitor()
        # One pinned caller per lane, created once. A reserved lane has
        # exclusive use of the last core for GPU submissions. No SMT cores.
        with (
            ThreadPoolExecutor(
                max_workers=1, initializer=pin, initargs=(cpus[0],)
            ) as a,
            ThreadPoolExecutor(
                max_workers=1, initializer=pin, initargs=(cpus[-1],)
            ) as b,
        ):

            def sample(tasks, build, policy, setting, prices, width=1):
                cpu.team = smaller if setting == "reserve" else whole
                start = now()
                widths = {"heavy": width, "small": 8 if merge else 1}
                bundles = []
                if merge:
                    # Every input is already available and independent. Keep
                    # the original order of responses, including repeated labels.
                    pending = {"small": [], "heavy": []}
                    for i, label in enumerate(tasks):
                        pending[label].append(i)
                        if len(pending[label]) == widths[label]:
                            bundles.append(tuple(pending[label]))
                            pending[label].clear()
                    check(not any(pending.values()), "incomplete group")
                else:
                    bundles = [(i,) for i in range(len(tasks))]
                q = Queue([tasks[v[0]] for v in bundles], policy, prices)
                ready = Barrier(2)
                responses = [None] * len(tasks)

                def job(device, engine):
                    ready.wait(timeout=10)
                    elapsed = {"small": [], "heavy": []}
                    busy = overhead = total = 0
                    first = 0
                    done = None
                    while True:
                        t = now()
                        ix = q.issue(device, t, done)
                        begin = now()
                        overhead += begin - t
                        if ix is None:
                            break
                        indices = bundles[ix]
                        kind = tasks[indices[0]]
                        jobs, trials, template, options = sources[kind]
                        frames = []
                        for task in indices:
                            frame, truth, seeds, js = options[task % len(options)]
                            if build:
                                frame = template.apply(jobs, trials, kernel, seeds, fix)
                            frames.append(frame)
                        active_frame = (
                            frames[0] if len(frames) == 1 else join.merge(frames)
                        )
                        answer = engine.execute(active_frame)
                        position = 0
                        for task in indices:
                            _, truth, _, js = options[task % len(options)]
                            raw = answer[position : position + len(truth)]
                            position += len(truth)
                            check(
                                raw == truth and responses[task] is None,
                                "wrong group or order",
                            )
                            if build:
                                check(
                                    wire(plan.results(raw, jobs, trials)) == js,
                                    "wrong score",
                                )
                            responses[task] = raw
                        check(position == len(answer), "extra result")
                        end = now()
                        if not first:
                            first = end - start
                        done = (kind, end - begin)
                        elapsed[kind].append(done[1])
                        total += len(indices)
                        busy += done[1]
                    return (now() - start, first, total, busy, overhead, elapsed)

                av = a.submit(job, "cpu", cpu)
                bv = b.submit(job, "gpu", gpu)
                lanes = [av.result(timeout=25), bv.result(timeout=25)]
                check(
                    sum(x[2] for x in lanes) == len(tasks) and all(responses),
                    "incomplete result",
                )
                signature = sha(b"".join(responses))
                stop = now()
                return stop - start, lanes, signature

            # Separate calibration, in the same affinity and concurrency modes.
            for width in (1, 4) if merge else (1,):
                for setting in ("reserve", "share"):
                    for build in (False, True):
                        rate = {label: {} for label in labels}
                        tick = now()
                        for kind in ("small", "heavy"):
                            count = (8 if kind == "small" else width) if merge else 1
                            _, lanes, _ = sample(
                                (kind,) * (12 * count),
                                build,
                                "half",
                                setting,
                                {},
                                width,
                            )
                            for label, lane in zip(labels, lanes, strict=True):
                                rate[label][kind] = median(lane[-1][kind])
                            monitor()
                        rates[setting, build, width] = rate
                        control[setting + str(int(build)) + str(width)] = [
                            now() - tick,
                            rate,
                        ]
            for key, work, build in choices:
                width = int(key[-1]) if merge else 1
                for j in range(8):
                    # Rotate every mode once through all order positions.
                    for policy, setting in modes[j:] + modes[:j]:
                        if os.name != "nt":
                            high = max(high, monitor())
                        price = rates.get((setting, build, width), {})
                        wall, lanes, proof = sample(
                            work, build, policy, setting, price, width
                        )
                        check(evidence.setdefault(key, proof) == proof, "changed order")
                        measures.append(
                            [
                                key,
                                j,
                                policy,
                                setting,
                                wall,
                                *[
                                    v
                                    for z in lanes
                                    for v in (*z[:5], len(z[5]["heavy"]) * width)
                                ],
                            ]
                        )
                high = max(high, monitor())
        stats = dict(
            cores=len(cpus),
            devices=devices,
            platform=sys.platform,
            chosen=slot,
            kernel=kernel,
            setupCPU=cpu_setup,
            setupGpu=startup,
            clock="ns",
            merged=merge,
            maxObservedC=high,
            calibration=control,
            tasks={
                name: {"groups": len(x), "heavy": x.count("heavy"), "build": do}
                for name, x, do in choices
            },
            hashes={
                k: sha((BASE / k).read_bytes())
                for k in (
                    "cooperate.py",
                    "balance.py",
                    "packet.py",
                    "dice_cpu.cpp",
                    "seed_rows.cpp",
                    "long_queue.py",
                    "cases.json",
                    "waves.json",
                )
            },
            columns=[
                "job",
                "round",
                "policy",
                "setting",
                "wall",
                *[
                    device + x
                    for device in labels
                    for x in ("Finish", "First", "N", "Busy", "Assign", "Heavy")
                ],
            ],
            rows=measures,
            proof=evidence,
            rankEligible=False,
            compiler=subprocess.check_output(
                [cpu.compiler, "-dumpfullversion"], text=True
            ).strip(),
        )
        out.write_text(
            json.dumps(stats, separators=(",", ":"), sort_keys=True), encoding="ascii"
        )
    finally:
        if join:
            join.close()
        if gpu:
            gpu.close()
        if fix:
            fix.close()
        if smaller:
            cpu.team = whole
            cpu.library.team_close(smaller)
        cpu.close()


def main(out):
    check(not out.exists(), "new receipt")
    info = profile(out.parent, 512, None, 300 << 30)
    cpus = info["physical"][: info["cap"]]
    check(info["budgetMiB"] >= 512 and len(cpus) > 2, "resource budget")
    limit(cpus)
    root = out.parent / "joint-queue"
    root.mkdir()
    try:
        with guarded(cpus) as (backend, monitor):
            run(root, out, cpus, monitor, backend)
    finally:
        check(not root.is_symlink() and root.parent == out.parent, "ambiguous work")
        shutil.rmtree(root)


if __name__ == "__main__":
    check(sys.argv[2:] == ["--run"], "requires a local approval")
    main(Path(sys.argv[1]).resolve())
