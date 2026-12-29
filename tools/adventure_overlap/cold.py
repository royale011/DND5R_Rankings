"""Fresh-process admission experiment. Use only in the numeric stage_queue kit."""

from pathlib import Path
import sys, subprocess, os, json, ctypes as C, shutil
from time import perf_counter_ns as tick
from array import array

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from handoff import run
from cooperate import team, pin
from devices import profile, guarded, device_selection, limit
from packet import CPU, check, prepare, sha
from long_queue import Template, wire
from independent import Seeds


def attach(work, n, plan):
    cpu = CPU.__new__(CPU)
    cpu.library = C.CDLL(str(work / ("dice.dll" if os.name == "nt" else "dice.so")))
    ptr = C.c_void_p
    size = C.c_size_t
    for name, ret, args in [
        ("team_create", ptr, [C.c_int]),
        ("team_close", None, [ptr]),
        ("team_run", C.c_int, [ptr, ptr, size, ptr, size]),
    ]:
        f = getattr(cpu.library, name)
        f.argtypes = args
        f.restype = ret
    cpu.team = cpu.library.team_create(n)
    fix = Seeds.__new__(Seeds)
    fix.lib = C.CDLL(str(work / ("layout.dll" if os.name == "nt" else "layout.so")))
    fix.fn = fix.lib.seed_rows
    fix.fn.argtypes = [ptr, C.c_uint32, ptr, C.c_uint32, ptr]
    fix.fn.restype = C.c_int
    fix.tables = array(
        "I", (v for w in range(2, 6) for t in plan.jump_table(32 * w) for v in t)
    )
    return cpu, fix


def input_data(kernel, plan, cpu, fix, source):
    check(
        sha((BASE / "waves.json").read_bytes())
        == "8bb66e854573695b811dad5eddf9c784cf007fa942f5b01e2ca02f0e20da736a",
        "unknown waves",
    )
    jobs = json.loads((BASE / "cases.json").read_bytes())["extra1"]["jobs"]
    template = Template(jobs, 8192, kernel, plan)
    signed = source["answers"]
    packets = []
    for i, wave in enumerate(json.loads((BASE / "waves.json").read_bytes())):
        seeds, values = zip(*wave, strict=True)
        data = template.apply(jobs, 8192, kernel, seeds, fix)
        truth = cpu.execute(data)
        check(
            [sha(truth), sha(data)] == signed[i]
            and wire(plan.results(truth, jobs, 8192)) == wire(values),
            "different signed result",
        )
        packets.append((seeds, truth, wire(values), data))
    check(len(packets) == 4 and len(jobs) == 73, "shape")
    return jobs, template, packets


def once(work, variant, count, backend, cores):
    started = tick()
    sys.path.insert(0, str(work))
    from pilot import plan
    from pilot.opencl import Runtime
    from pilot.gpu import Session

    info = json.loads((work / "build.json").read_bytes())
    key = info["kernel"]
    signed = json.loads((BASE / "controls.json").read_bytes())
    check(
        signed["kernel"] == key and list(cores) == info["cpus"],
        "changed affinity or code",
    )
    for name, v in info["binary"].items():
        check(sha((work / name).read_bytes()) == v, "changed code")
    cpu, fix = attach(work, len(cores), plan)
    full = cpu.team
    reduced = cpu.library.team_create(len(cores) - 1)
    try:
        jobs, template, packets = input_data(key, plan, cpu, fix, signed)
        names = []
        stable = variant.endswith("-sealed")
        action = variant.removesuffix("-sealed")
        meter = [[0] * 6 for _ in range(count)]
        canonical = wire([key, 8192, jobs])
        if stable:
            check(canonical == template.actions, "shape changed")
        # No external access to jobs or template for the duration of this
        # batch. Decoding and checking the unrounded response stay per item.

        def open_checked():
            devices = [v for _, v in Runtime().devices()]
            slot = device_selection(devices, backend)
            if slot is None:
                raise ValueError("unmonitored")
            props = devices[slot]
            names.extend(props)
            check(props in signed["devices"], "different driver")
            obj = Session(props[0])
            try:
                check(obj.properties == props, "device changed")
                for _, truth, _, raw in packets:
                    check(obj.execute(raw) == truth, "reference mismatch")
            except BaseException:
                obj.close()
                raise
            return obj

        def compute(engine, i):
            a = tick()
            seeds = packets[i % 4][0]
            if not stable:
                check(wire([key, 8192, jobs]) == canonical, "shape changed")
            b = tick()
            data = fix.replace(template.start, seeds)
            c = tick()
            result = engine.execute(data)
            d = tick()
            meter[i][:4] = [int(engine is cpu), b - a, c - b, d - c]
            return result

        def compute_cpu(i, joined):
            cpu.team = reduced if joined or action in ("reserve", "handover") else full
            return compute(cpu, i)

        def verify(i, data):
            _, truth, gold, _ = packets[i % 4]
            a = tick()
            if data != truth:
                return False
            rows = plan.results(data, jobs, 8192)
            b = tick()
            ok = wire(rows) == gold
            meter[i][4:] = [b - a, tick() - b]
            return ok

        def watch():
            if os.name != "nt":
                from devices import reading

                check(
                    all(
                        float(reading(p.with_name("temp1_input"))) < 91000
                        for p in Path("/sys/class/hwmon").glob("hwmon*/name")
                        if reading(p) == "k10temp"
                    )
                    and any(
                        reading(p / "online") == "1"
                        for p in Path("/sys/class/power_supply").glob("*")
                        if reading(p / "type") == "Mains"
                    ),
                    "safety stop",
                )

        mode = "overlap" if action in ("full", "reserve") else action
        # A fresh task process, identical precompiled CPU baseline and hot CPU
        # workers. No device enumeration or unvalidated work before t=0.
        t = tick()
        if variant == "auto":
            from dispatch_ready import dispatch, from_record

            history = json.loads((BASE / "calibration.json").read_bytes())
            model = from_record(history, backend, len(cores), key)
            values, r = dispatch(
                count,
                compute_cpu,
                open_checked,
                compute,
                verify,
                signature=key,
                profile=model,
                permitted=True,
                monitor=watch,
                on_start=lambda: pin(cores[-1]),
            )
        else:
            dropped = []

            def deliver(obj, i):
                result = compute(obj, i)
                if variant == "reject" and i == 3:
                    return b""
                return result

            def retry(i, joined):
                if variant == "reject":
                    dropped.append(i)
                return compute_cpu(i, joined)

            values, r = run(
                count,
                retry,
                open_checked,
                deliver,
                verify,
                warm_ns=signed["batchEstimateNS"],
                mode="only" if variant == "reject" else mode,
                on_start=lambda: pin(cores[-1]),
                monitor=watch,
            )
            if variant == "reject":
                check(
                    dropped == list(range(count)) and r["first"] >= r["closed"],
                    "different retry order",
                )
                r["replayed"] = dropped
        drained = tick()
        output = work / "answers"
        encoded = b"".join(values)
        with output.open("xb") as f:
            f.write(encoded)
            f.flush()
            os.fsync(f.fileno())
        saved = tick()
        check(output.read_bytes() == encoded, "readback")
        result = sha(encoded)
        output.unlink()
        complete = tick()
        r.update(
            variant=variant,
            device=names,
            proof=result,
            setup=t - started,
            saved=saved - t,
            verified=complete - t,
            write=saved - drained,
            check=complete - saved,
        )
        if stable:
            check(wire([key, 8192, jobs]) == canonical, "shape mutated within session")
        for group, lane in enumerate(("gpu", "cpu")):
            rows = [v for v in meter if v[0] == group]
            r[lane + "Steps"] = [sum(col) for col in zip(*rows)][1:] if rows else []
        print(json.dumps(r, separators=(",", ":")))
    finally:
        cpu.team = full
        cpu.library.team_close(reduced)
        fix.close()
        cpu.close()


def suite(out, work, cpus, backend, monitor):
    os.environ.update(
        TMP=str(work), TEMP=str(work), TMPDIR=str(work), XDG_CACHE_HOME=str(work)
    )
    if os.name != "nt":
        os.nice(6)
    start = tick()
    plan, _, _, kernel = prepare(work)
    cpu = team(work, cpus)
    try:
        fix = Seeds(cpu, work, plan)
        fix.close()
        flags = cpu.flags
        version = subprocess.check_output(
            [cpu.compiler, "-dumpfullversion"], text=True
        ).strip()
    finally:
        cpu.close()
    binaries = {
        p.name: sha(p.read_bytes())
        for p in work.iterdir()
        if p.suffix in (".dll", ".so")
    }
    check(len(binaries) == 2, "fresh local build")
    (work / "build.json").write_text(
        json.dumps(dict(kernel=kernel, binary=binaries, cpus=cpus)), encoding="ascii"
    )
    built = tick() - start
    trials = []
    final = os.environ.get("DND5R_AUTOMATIC") == "1"
    transfer = os.environ.get("DND5R_HANDOVER") == "1"
    followup = transfer or final or os.environ.get("DND5R_ADMISSION_RECHECK") == "1"

    def execute(variant, n, round_no):
        heat = monitor()
        check(shutil.disk_usage(work).free > 301 << 30, "reserve")
        env = os.environ.copy()
        if followup:
            isolated = work / ("run-" + str(len(trials)))
            isolated.mkdir()
            env["XDG_CACHE_HOME"] = str(isolated)
        before = tick()
        p = subprocess.run(
            [
                sys.executable,
                "-IB",
                str(BASE / "cold.py"),
                "one",
                str(work),
                variant,
                str(n),
                backend,
                ",".join(map(str, cpus)),
            ],
            cwd=work,
            env=env,
            timeout=45,
            capture_output=True,
        )
        after = tick()
        if p.returncode:
            raise RuntimeError(p.stderr.decode(errors="replace")[-740:])
        r = json.loads(p.stdout)
        check(
            (
                r["fault"] == "InvalidResult"
                and r["discarded"] == 3
                and r["cpu"] == r["retried"] == n
                if variant == "reject"
                else r["fault"] is None
                and r["retried"] == 0
                and r["cpu"] + r["gpu"] == n
            ),
            "unqualified run",
        )
        r.update(round=round_no, tempC=heat, outer=after - before)
        trials.append(r)

    if transfer:
        for k in range(4):
            arms = ["reserve", "cpu", "handover", "only"]
            for variant in arms[k:] + arms[:k]:
                execute(variant, 1024, k)
        for k in range(3):
            arms = ["only-sealed", "reserve-sealed", "handover-sealed"]
            for variant in arms[k:] + arms[:k]:
                execute(variant, 1024, k)
        execute("cpu-sealed", 1024, 0)
        execute("cpu", 8, 0)
        execute("reject", 8, 0)
    elif final:
        for n in (32, 256, 1024, 2048):
            execute("auto", n, 0)
        execute("cpu", 8, 0)
        execute("reject", 8, 0)
    elif followup:
        for k in range(3):
            arms = ["reserve", "only", "serial", "cpu"]
            for variant in arms[k:] + arms[:k]:
                execute(variant, 1024, k)
        for n in (256, 2048):
            for variant in ("cpu", "reserve"):
                execute(variant, n, 0)
    else:
        arms = ["cpu", "serial", "full", "reserve"]
        for k in range(4):
            for variant in arms[k:] + arms[:k]:
                execute(variant, 1024, k)
        for n in [32, 2048]:
            for variant in ("cpu", "full"):
                execute(variant, n, 0)
    monitor()
    for count in {r["count"] for r in trials}:
        check(
            len({r["proof"] for r in trials if r["count"] == count}) == 1,
            "mismatched runs",
        )
    latest = dict(
        devices=[x["device"] for x in trials if x["device"]][:1],
        cores=len(cpus),
        platform=sys.platform,
        flags=flags,
        compiler=version,
        clock="ns",
        kernel=kernel,
        build=built,
        rows=trials,
        hashes={
            name: sha((BASE / name).read_bytes())
            for name in (
                "cold.py",
                "handoff.py",
                "dispatch_ready.py",
                "controls.json",
                "cooperate.py",
                "long_queue.py",
                "devices.py",
                "dice_cpu.cpp",
                "waves.json",
            )
        },
        rankEligible=False,
    )
    out.write_text(
        json.dumps(latest, sort_keys=True, separators=(",", ":")), encoding="ascii"
    )


def main(out):
    check(not out.exists(), "new receipt")
    info = profile(out.parent, 512, None, 300 << 30)
    cpus = info["physical"][: info["cap"]]
    check(len(cpus) > 2 and info["budgetMiB"] >= 512, "resource budget")
    limit(cpus)
    place = out.parent / "cool"
    place.mkdir()
    try:
        with guarded(cpus) as (backend, monitor):
            suite(out, place, cpus, backend, monitor)
    finally:
        check(not place.is_symlink() and place.parent == out.parent, "work changed")
        shutil.rmtree(place)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[2] == "--run":
        main(Path(sys.argv[1]).resolve())
    elif len(sys.argv) == 7 and sys.argv[1] == "one":
        once(
            Path(sys.argv[2]),
            sys.argv[3],
            int(sys.argv[4]),
            sys.argv[5],
            tuple(map(int, sys.argv[6].split(","))),
        )
    else:
        raise SystemExit("pass a fresh output path and --run")
