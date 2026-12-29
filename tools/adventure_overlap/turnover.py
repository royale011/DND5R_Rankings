"""Compare three placements of the same *ready* double-buffered numerical job.

One local owner, monitored lanes, no input, scene or RNG-dependent scheduling.
No scored output is generated. Discard an entire incomplete experiment.
"""

from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter_ns as tick
import os, sys, shutil, time, json
from strength import physical_workers as phys
from strength.node_memory import Budget, load, MiB
from strength.adventure.validation import encode
from strength.adventure.chain_catalog import require
from strength.storage import ROOT
from ready import materialize, repeat, verify, EXPECTED

NUMERIC = "bd5eee61b73711cc6e9977ae2ee6605fd9e9d75165a52dd0934c9be0b6f281cb"


def consume(pool, compute, mode, jobs, cpus, out, monitor, safety):
    """A reserved lane is released by its actual completion signal."""
    from collections import deque

    widths = deque(cpus[:-1] if mode == "return" else cpus)
    scheduled = deque(jobs)
    workers = {}
    heat = []
    rows = []
    stage = out / "gate"
    stage.mkdir()
    start = tick()
    release = None
    last = 0
    future = pool.submit(compute) if mode != "serial" else None
    try:
        while scheduled or workers:
            now = tick()
            if now - last >= 50_000_000:
                heat.append(monitor())
                state = safety.poll(1, len(cpus) + 2)
                require(
                    state.limiter != "unavailable" and state.free >= state.reserved,
                    "stop on pressure",
                )
                last = now
            if future and future.done() and release is None:
                require(future.result()["proof"] == NUMERIC, "changed device work")
                release = tick() - start
                if mode == "return":
                    widths.append(cpus[-1])
            while scheduled and widths:
                task = scheduled.popleft()
                require(
                    safety.claim(task.key, 512 * MiB, 1 + len(cpus)),
                    "insufficient budget",
                )
                w = phys._Task(task, widths.popleft(), stage, int(task.key), "local")
                workers[task.key] = w
                w.start()
            for k, w in list(workers.items()):
                w.drain()
                if w.proc and w.proc.poll() is None:
                    require(tick() - start < 45_000_000_000, "timeout")
                    continue
                r, safe = w.finish()
                w.close()
                del workers[k]
                require(
                    safe
                    and not r.error
                    and not r.exitcode
                    and not r.stdout_truncated
                    and not r.timed_out,
                    "rejected worker",
                )
                widths.append(w.cpu)
                safety.release(k)
                rows.append([k, tick() - start, r.elapsed])
            if workers or scheduled:
                time.sleep(0.0009)
    finally:
        phys._shutdown(list(workers.values()))
        if future is not None:
            future.result()
    checked = verify(out)
    day = tick() - start
    if future is None:
        future = pool.submit(compute)
    numeric = future.result(timeout=10)
    require(numeric["proof"] == NUMERIC and checked == EXPECTED, "mismatched branch")
    return dict(
        wall=tick() - start,
        day=day,
        release=release,
        completed=rows,
        peakC=max(heat),
        scene=checked,
        packet=numeric,
        mode=mode,
    )


def run(kit, root, stamp, disk, out, study=None):
    sys.path.insert(0, str(kit))
    from pipeline import (
        Native,
        measure,
        input_data,
        prepare,
        device_selection,
        limit,
        guarded,
        Seeds,
        team,
        pin,
    )
    from device_room import local, permitted

    cpus = phys.physical_cpus()
    require(
        len(cpus) == 16
        and not out.exists()
        and not disk.exists()
        and disk.resolve().is_relative_to(Path.home() / ".cache")
        and out.resolve().is_relative_to("/tmp")
        and not out.resolve().is_relative_to(ROOT)
        and shutil.disk_usage(disk.parent).free > 301 << 30
        and shutil.disk_usage("/tmp").free > 6 << 30,
        "scope",
    )
    disk.mkdir()
    out.mkdir()
    limit(cpus)
    os.environ.update(TMPDIR=str(out), XDG_CACHE_HOME=str(disk))
    safety = Budget(load(), recover=256 * MiB)
    require(safety.claim("device", 1024 * MiB, 1), "memory guard")
    with guarded(cpus) as (backend, monitor), ThreadPoolExecutor(1) as pool:
        start = tick()
        plan, Runtime, Session, key = prepare(disk)
        signed = json.loads((kit / "controls.json").read_bytes())
        require(signed["kernel"] == key, "kernel changed")
        cpu = team(disk, cpus)
        gpu = fix = native = None
        try:
            fix = Seeds(cpu, disk, plan)
            jobs, template, waves = input_data(key, plan, cpu, fix, signed)
            built = tick()
            api = Runtime()
            inventory = api.devices()
            all_names = [p for _, p in inventory]
            ix = device_selection(all_names, backend)
            require(
                ix is not None and all_names[ix] in signed["devices"], "unknown device"
            )
            import ctypes as C

            flag = C.c_uint()
            require(
                api.clGetDeviceInfo(
                    inventory[ix][0], 0x1035, C.sizeof(flag), C.byref(flag), None
                )
                == 0,
                "unknown memory topology",
            )
            gpu = Session(all_names[ix][0])
            require(gpu.properties == all_names[ix], "changed binding")
            for _, truth, _, packet in waves:
                require(gpu.execute(packet) == truth, "unverified device")
            opened = tick()
            native = Native(cpu, disk, gpu, workers=True)
            native.pins = (cpus[-3], cpus[-2])
            context = (native, gpu, plan, jobs, template, waves, fix, cpu, disk)

            if study is not None:
                require(
                    permitted(
                        local(backend),
                        unified=bool(flag.value),
                        remaining=safety.poll(128 * MiB, 2).allowance,
                        slots=2,
                    ),
                    "device memory",
                )
                try:
                    return study(
                        context, pool, safety, monitor, cpus, out, start, built, opened
                    )
                finally:
                    pool.shutdown(wait=True)

            def compute():
                pin(cpus[-1])
                return measure(context, 2, 1024, "native", trial, profiled=False)

            prepared = tick()
            results = []
            modes = ["share", "return", "serial"]
            for trial in range(3):
                for mode in modes[trial:] + modes[:trial]:
                    wait = tick()
                    while monitor() > 59 and tick() - wait < 65_000_000_000:
                        time.sleep(1)
                    initial = monitor()
                    view = safety.poll(512 * MiB, len(cpus) + 1)
                    require(
                        initial < 66
                        and shutil.disk_usage(disk).free > 301 << 30
                        and permitted(
                            local(backend),
                            unified=bool(flag.value),
                            remaining=view.allowance,
                            slots=2,
                        ),
                        "start condition",
                    )
                    then = tick()
                    plan2 = materialize(root, stamp)
                    target = out / (mode + str(trial))
                    original, _ = repeat(root, plan2, target)
                    require(len(original) == 16, "fixed job set")
                    setup = tick() - then
                    row = consume(
                        pool, compute, mode, original, cpus, target, monitor, safety
                    )
                    row.update(
                        trial=trial, initialC=initial, setup=setup, cooling=then - wait
                    )
                    results.append(row)
                    (out / "combined.json").write_bytes(
                        encode(
                            dict(
                                records=results,
                                prepared=prepared - opened,
                                startup=opened - built,
                                build=built - start,
                                kernel=key,
                                input=stamp,
                                rankEligible=False,
                            )
                        )
                    )
                    print(
                        trial,
                        mode,
                        row["wall"] / 1e9,
                        row["packet"]["total"] / 1e6,
                        row["peakC"],
                        flush=True,
                    )
        finally:
            if native:
                native.close()
            if gpu:
                gpu.close()
            if fix:
                fix.close()
            cpu.close()


if __name__ == "__main__":
    run(
        Path(sys.argv[1]),
        Path(sys.argv[2]),
        sys.argv[3],
        Path(sys.argv[4]),
        Path(sys.argv[5]),
    )
