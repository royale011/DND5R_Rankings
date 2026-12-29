"""Run a separate held-out host on a staged public receipt kit.
Windows reports working set, not the anonymous subset from the Linux run.
"""

from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from statistics import median
from time import perf_counter_ns as tick
import ctypes as C
import os, sys, json, hashlib, shutil, gc

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import consumer
from devices import guarded, phys, limit, device_selection
from node_memory import Budget, load, MiB
from receipt_plan import Price, charge
from price_test import order
from pipeline import prepare, team, Seeds, input_data, Native, pin, measure
from packet import check
from device_room import local, permitted
from local_plan import candidate


def resident():
    k = C.WinDLL("kernel32", use_last_error=True)
    k.GetCurrentProcess.restype = C.c_void_p
    api = C.WinDLL("psapi", use_last_error=True)
    stats = (C.c_size_t * 10)()
    check(
        api.GetProcessMemoryInfo(
            C.c_void_p(k.GetCurrentProcess()), C.byref(stats), C.sizeof(stats)
        ),
        "working set",
    )
    return stats[2]


def main(dest):
    check(
        sys.platform == "win32"
        and not dest.exists()
        and shutil.disk_usage(ROOT).free > 301 << 30,
        "scope",
    )
    consumer.resident = resident
    cpus = phys.physical_cpus()
    limit(cpus)
    budget = Budget(load(), recover=256 * MiB)
    check(
        budget.claim("driver", 1024 * MiB, 1) and budget.claim("audit", 128 * MiB, 2),
        "memory",
    )
    calibration = json.loads((ROOT / "prices.json").read_bytes())
    ids = {j: (bytes.fromhex(k), bytes.fromhex(v)) for j, k, v in calibration["ledger"]}
    check(
        order(ids).hex()
        == "be6e0342ea6332226db5c57682af9662d00df875c8570f83b13c7d8c052d848f",
        "ledger",
    )
    costs = {
        i: Price(charge(ids[i][1] * 3, n), a + b, c, d)
        for i, n, packed, a, b, c, d, t in calibration["logs"]
    }
    work = ROOT / "isolated"
    work.mkdir()
    os.environ.update(TMP=str(work), TEMP=str(work), TMPDIR=str(work))
    with guarded(cpus) as (backend, monitor):
        start = tick()
        plan, Runtime, Session, key = prepare(work)
        signed = json.loads((ROOT / "controls.json").read_bytes())
        validated = json.loads((ROOT / "validation.json").read_bytes())
        check(key == signed["kernel"] == validated["kernel"], "device version")
        for name, expected in validated["hashes"].items():
            check(
                hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expected,
                "different host wrapper",
            )
        cpu = team(work, cpus)
        fix = native = gpu = None
        try:
            fix = Seeds(cpu, work, plan)
            jobs, template, waves = input_data(key, plan, cpu, fix, signed)
            built = tick()
            api = Runtime()
            inventory = api.devices()
            devices = [p for _, p in inventory]
            ix = device_selection(devices, backend)
            check(
                ix is not None
                and devices[ix] in signed["devices"]
                and devices[ix] == validated["devices"][validated["chosen"]],
                "driver",
            )
            unified = C.c_uint()
            check(
                api.clGetDeviceInfo(
                    inventory[ix][0], 0x1035, C.sizeof(unified), C.byref(unified), None
                )
                == 0,
                "topology",
            )
            gpu = Session(devices[ix][0])
            check(gpu.properties == devices[ix], "changed")
            for _, truth, _, packet in waves:
                check(gpu.execute(packet) == truth, "device mismatch")
            opened = tick()
            native = Native(cpu, work, gpu, workers=True)
            native.pins = (cpus[-3], cpus[-2])
            context = (native, gpu, plan, jobs, template, waves, fix, cpu, work)

            def allowed():
                state = local(backend)
                left = budget.poll(1, 3).allowance
                return [
                    d
                    for d in (1, 2, 3)
                    if permitted(
                        state, unified=bool(unified.value), remaining=left, slots=d
                    )
                ]

            depth = candidate(
                validated["records"],
                allowed(),
                "e1ffbad32ed184fd3bb1e588e8d01bed3a58f83992251ad0c2e6f1e1ee17805c",
            )
            check(depth and depth["method"] == "native", "unverified depth")
            count = depth["slots"]

            def submit(ready):
                pin(cpus[-1])
                before = tick()
                report = measure(
                    context, count, 4 * len(ready), "native", 0, profiled=False
                )
                end = tick()
                check(
                    report["count"] == 4 * len(ready)
                    and report["peakBytes"] <= 1024 * MiB,
                    "rejected",
                )
                return ready, before, end, report["first"], report["proof"]

            pin(cpus[0])
            data = []
            with ThreadPoolExecutor(1) as worker:
                durations = []
                for _ in range(3):
                    ready, a, b, _, _ = worker.submit(submit, tuple(range(8))).result(
                        timeout=10
                    )
                    durations.append((b - a) / len(ready))
                warm = tick()
                for trial in range(4):
                    for layout in (
                        ("source", "mixed") if trial % 2 == 0 else ("mixed", "source")
                    ):
                        for m in (2, 32) if trial % 2 == 0 else (32, 2):
                            check(count in allowed(), "device pressure")
                            arms = list("ABCD")
                            for arm in (
                                arms[trial:]
                                + arms[:trial]
                                + (
                                    ["feed", "last"]
                                    if trial % 2 == 0
                                    else ["last", "feed"]
                                )
                            ):
                                policy, aware = consumer.ARMS[arm]
                                wait = tick()
                                heat = monitor()
                                gc.collect()
                                before = tick()

                                def probe():
                                    return (
                                        heat
                                        if tick() - before < 1_000_000_000
                                        else monitor()
                                    )

                                row = consumer.workload(
                                    aware,
                                    policy,
                                    m,
                                    layout,
                                    ROOT,
                                    ids,
                                    costs,
                                    worker,
                                    submit,
                                    median(durations),
                                    budget,
                                    probe,
                                )
                                for which in ("peak", "opening", "after"):
                                    row[which + "WorkingSet"] = row.pop(which + "Anon")
                                row.update(
                                    trial=trial,
                                    layout=layout,
                                    mib=m,
                                    arm=arm,
                                    cool=before - wait,
                                    beforeC=heat,
                                    afterC=monitor(),
                                )
                                data.append(row)
            check(
                len({r["proof"] for r in data}) == 1 and len(data) == 96, "missing work"
            )
            dest.write_bytes(
                consumer.encode(
                    dict(
                        platform=sys.platform,
                        devices=[devices[ix]],
                        cores=len(cpus),
                        rows=data,
                        depth=count,
                        rankEligible=False,
                        build=built - start,
                        boot=opened - built,
                        ready=warm - opened,
                        prior=hashlib.sha256(consumer.encode(calibration)).hexdigest(),
                        reference={
                            str(n): hashlib.sha256(
                                b"".join(w[1] for w in waves) * n
                            ).hexdigest()
                            for n in range(1, 17)
                        },
                        predicted=median(durations),
                    )
                )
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
    check(sys.argv[2:] == ["--run"], "explicit run")
    main(Path(sys.argv[1]).resolve())
