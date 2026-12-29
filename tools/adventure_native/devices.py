"""Local, explicitly requested precision trials. No writes to a production profile."""

import os, sys, json, subprocess, shutil, time, ctypes as C, contextlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from packet import CPU, check, encode, prepare, sha, verify
from host_compare import phys, limit, ms
from placement import profile


def reading(path):
    return Path(path).read_text().strip()


def query():
    command = shutil.which("nvidia-smi") or str(
        Path(os.environ["SystemRoot"]) / "System32/nvidia-smi.exe"
    )
    row = subprocess.run(
        [
            command,
            "--query-gpu=utilization.gpu,temperature.gpu,memory.free",
            "--format=csv,noheader,nounits",
        ],
        capture_output=True,
        text=True,
        timeout=6,
        check=True,
    )
    check(len(row.stdout.strip().splitlines()) == 1, "ambiguous NVIDIA monitor")
    return tuple(map(float, row.stdout.strip().split(",")))


@contextlib.contextmanager
def guarded(cpus):
    # Driver aliases are *not* independent devices. One monitored adapter only.
    if os.name == "nt":
        k = C.WinDLL("kernel32", use_last_error=True)
        mutex = phys._win(
            k, "CreateMutexW", C.c_void_p, C.c_void_p, C.c_int, C.c_wchar_p
        )
        end = phys._win(k, "CloseHandle", C.c_int, C.c_void_p)
        unlock = phys._win(k, "ReleaseMutex", C.c_int, C.c_void_p)
        C.set_last_error(0)
        token = mutex(None, 1, "Local\\DND5RNativeExclusive")
        check(token, "no device lock")
        if C.get_last_error() == 183:
            end(token)
            raise RuntimeError("another local GPU test")
        try:
            check(
                not list((Path.home() / ".cache/dnd5r-compute").glob("*.lock")),
                "check existing job locks first",
            )

            def window(initial=False):
                usage, heat, free = query()
                check(
                    free > 2048 and heat < 82 and (not initial or usage < 30),
                    "busy or unavailable",
                )
                return heat

            window(True)
            yield "nvidia", window
        finally:
            unlock(token)
            end(token)
        return
    import fcntl

    def busy():
        v = list(map(int, reading("/proc/stat").splitlines()[0].split()[1:]))
        return sum(v[:3]) + sum(v[5:8])

    def plugged():
        return any(
            reading(p / "online") == "1"
            for p in Path("/sys/class/power_supply").glob("*")
            if reading(p / "type") == "Mains"
        )

    root = Path.home() / ".cache/dnd5r-compute"
    with contextlib.ExitStack() as stack:
        slots = sorted(root.glob("cpu-slot-*.lock"))
        check(len(slots) >= len(cpus), "no execution lease")
        for p in [root / "power-mode.lock", *slots]:
            check(not p.is_symlink() and p.is_file(), "invalid lease")
            stream = stack.enter_context(p.open("rb"))
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        sensors = [
            p.with_name("temp1_input")
            for p in Path("/sys/class/hwmon").glob("hwmon*/name")
            if reading(p) == "k10temp"
        ]
        monitors = [
            p
            for p in Path("/sys/class/drm").glob("card*/device/gpu_busy_percent")
            if reading(p.with_name("vendor")) == "0x1002"
        ]
        check(sensors and len(monitors) == 1, "ambiguous AMD sensors")
        power = reading("/sys/firmware/acpi/platform_profile")

        def window(initial=False):
            heat = max(float(reading(p)) / 1000 for p in sensors)
            check(
                plugged()
                and power == reading("/sys/firmware/acpi/platform_profile")
                and heat < (82 if initial else 91),
                "source or thermal guard",
            )
            if initial:
                b = busy()
                time.sleep(0.26)
                check(
                    busy() - b < 0.26 * os.sysconf("SC_CLK_TCK") * min(len(cpus), 6)
                    and int(reading(monitors[0])) < 40,
                    "busy",
                )
            return heat

        window(True)
        yield "amd", window


def device_selection(devices, backend):
    def suitable(v):
        ver = v[3].lower()
        if backend == "nvidia":
            return "nvidia" in v[1].lower() and "cuda" in ver
        return backend == "amd" and "amd-app" in ver and "hsa" in v[2].lower()

    selected = [i for i, v in enumerate(devices) if suitable(v)]
    return (
        selected[0]
        if len(selected) == 1
        and sum(devices[selected[0]][0] == k[0] for k in devices) == 1
        else None
    )


def run(root, dest, cpus, monitor, backend):
    tick = ms()
    os.environ.update(
        TMP=str(root), TEMP=str(root), TMPDIR=str(root), XDG_CACHE_HOME=str(root)
    )
    if os.name != "nt":
        os.nice(6)
    cases = json.loads((HERE / "cases.json").read_bytes())
    plan, Runtime, Session, stamp = prepare(root)
    cpu = CPU(root, len(cpus))
    cpu_ready = ms()
    gpu = None
    try:
        start = ms()
        devices = [metadata for _, metadata in Runtime().devices()]
        index = device_selection(devices, backend)
        report = dict(
            devices=devices,
            chosen=index,
            cores=len(cpus),
            platform=sys.platform,
            flags=cpu.flags,
            compiler=subprocess.check_output(
                [cpu.compiler, "-dumpfullversion"], text=True
            ).strip(),
            kernel=stamp,
            profiles={
                k: sha((HERE / k).read_bytes())
                for k in (
                    "cases.json",
                    "prior.json",
                    "packet.py",
                    "ice.inc",
                    "devices.py",
                    "dice_cpu.cpp",
                )
            },
            setupCpuMS=cpu_ready - tick,
            enumerateMS=ms() - start,
            rankEligible=False,
            allowOfficial=False,
        )
        check(index is not None, "no uniquely monitored runtime")
        monitor(True)
        start = ms()
        gpu = Session(devices[index][0])
        check(gpu.properties == devices[index], "driver changed")
        report["setupGpuMS"] = ms() - start
        arms = (
            [
                (x,)
                for x in (
                    "small",
                    "real-256",
                    "real-2048",
                    "real-8192",
                    "boundaries",
                    "ticket3",
                    "ticket6",
                )
            ]
            + [("ticket3", "ticket6")]
            + [(x,) for x in ("ticket1", "extra0", "extra1", "new0", "new1")]
        )
        proof = {}
        timings = []
        for names in arms:
            flag = "+".join(names)
            data, jobs, n = encode(plan, cpu, cases, names)
            exp = cpu.execute(data)
            verify(plan, cases, names, exp, jobs, n)
            t = ms()
            raw = gpu.execute(data)
            cold = ms() - t
            verify(plan, cases, names, raw, jobs, n)
            check(raw == exp, "raw output differs")
            proof[flag] = dict(
                jobs=len(jobs),
                trials=n,
                frameBytes=len(data),
                firstGpuMS=cold,
                frame=sha(data),
                raw=sha(raw),
            )
            for num in range(8):
                for who in ["cpu", "gpu"] if num % 2 == 0 else ["gpu", "cpu"]:
                    engine = cpu if who == "cpu" else gpu
                    a = ms()
                    frame, request, count = encode(plan, cpu, cases, names)
                    packed = ms()
                    got = engine.execute(frame)
                    read = ms()
                    check(got == exp, "numeric mismatch")
                    verify(plan, cases, names, got, request, count)
                    checked = ms()
                    timings.append(
                        [
                            flag,
                            num,
                            who,
                            packed - a,
                            read - packed,
                            checked - read,
                            checked - a,
                        ]
                    )
            monitor()
        check(
            sha(cpu.execute(encode(plan, cpu, cases, ("ticket3", "ticket6"))[0]))
            == proof["ticket3+ticket6"]["raw"],
            "changed return",
        )
        report.update(
            proof=proof,
            records=timings,
            columns=[
                "packet",
                "round",
                "engine",
                "packMS",
                "dispatchAndReturnMS",
                "unroundedVerificationMS",
                "totalMS",
            ],
        )
        if backend == "amd":
            from joint import mixture

            report.update(
                mixture=mixture(root, monitor, cpus, plan, cpu, gpu, cases, proof)
            )
        check(monitor() < 91, "thermal cutoff")
        dest.write_text(
            json.dumps(report, sort_keys=True, separators=(",", ":")), encoding="ascii"
        )
    finally:
        if gpu:
            gpu.close()
        cpu.close()


def main(dest):
    check(not dest.exists(), "new receipt")
    info = profile(dest.parent, 512, None, 300 << 30)
    cpus = info["physical"][: info["cap"]]
    check(len(cpus) >= 2 and info["budgetMiB"] >= 512, "insufficient resources")
    limit(cpus)
    work = dest.parent / "dice-local"
    work.mkdir()
    try:
        with guarded(cpus) as (backend, monitor):
            run(work, dest, cpus, monitor, backend)
    finally:
        check(
            not work.is_symlink() and work.parent == dest.parent,
            "test directory changed",
        )
        shutil.rmtree(work)


if __name__ == "__main__":
    check(len(sys.argv) == 3 and sys.argv[2] == "--run", "explicit --run required")
    main(Path(sys.argv[1]).resolve())
