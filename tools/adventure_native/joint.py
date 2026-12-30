"""Concurrent T5 and independent DPR. Clock from packing to durable re-read of both."""

import os, json, shutil, subprocess
from concurrent.futures import ThreadPoolExecutor
from host_compare import limit, ms
from packet import HERE, check, encode, verify, sha
from spool_bench import trial


def mixture(root, monitor, cpus, plan, cpu, gpu, cases, proof):
    check(os.name == "posix" and len(cpus) >= 3, "needs local physical groups")
    exe = root / "column-writer"
    origin = ms()
    flags = [
        "-std=c++17",
        "-O3",
        "-pthread",
        "-fno-fast-math",
        "-ffp-contract=off",
        "-Werror",
        "-Wall",
        "-Wextra",
    ]
    subprocess.run(
        [shutil.which("g++"), *flags, str(HERE / "spool.cpp"), "-o", str(exe)],
        check=True,
        timeout=45,
    )
    scene_setup = ms() - origin
    journal = json.loads((HERE / "digests.json").read_bytes())

    def work(engine, packets, reps):
        start = ms()
        output = []
        for label in packets:
            names = (label,)
            f, j, n = encode(plan, cpu, cases, names)
            expected = proof[label]["raw"]
            check(sha(f) == proof[label]["frame"], "wrong tape")
            last = None
            for k in range(reps):
                if extended and k % 24 == 0:
                    monitor()
                data = engine.execute(f)
                if k == 0:
                    check(sha(data) == expected, "different packet")
                    verify(plan, cases, names, data, j, n)
                else:
                    check(data == last, "different repeat")
                last = data
                output.append(data)
        return b"".join(output), ms() - start

    # Repetitions are a thermal / throughput experiment. One output per
    # dispatch, with identical packing for all arms. Never count repeated
    # draws as distinct evidence for the leaderboard.
    arms = ("cpu", "sequential", "reserve", "share")
    menu = [
        ("registered", "all", ("real-8192", "ticket1", "ticket3"), 1),
        ("separate", "held", ("extra1", "new1", "boundaries"), 1),
        ("burst", "all", ("extra0", "new0", "boundaries"), 48),
    ]
    extended = os.environ.get("DND5R_HEAT_CHECK") == "1"
    if extended:
        menu = [("sustained", "held", ("extra1", "new1", "boundaries"), 96)]
    times = []
    samples = []

    def commit(payload):
        path = root / "packet.out"
        with path.open("xb") as f:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        with path.open("rb") as f:
            check(f.read() == payload, "incomplete receipt")
        path.unlink()

    def submit(names, repetitions):
        limit(cpus[-1:])
        return work(gpu, names, repetitions)

    temp0 = monitor()
    series_start = ms()
    with ThreadPoolExecutor(max_workers=1) as pool:
        for phase, subset, names, reps in menu:
            src = HERE / (subset + ".txt")
            for i in range(64 if extended else 8):
                order = arms[i % 4 :] + arms[: i % 4]
                for mode in order:
                    limit(cpus)
                    heat = monitor()
                    start = ms()
                    task = (
                        pool.submit(submit, names, reps)
                        if mode in ("reserve", "share")
                        else None
                    )
                    active = cpus[:-1] if mode == "reserve" else cpus
                    scene = trial(
                        exe, root, active, "background", src, journal, len(times)
                    )
                    payload, elapsed = (
                        task.result()
                        if task
                        else work(cpu if mode == "cpu" else gpu, names, reps)
                    )
                    close = ms()
                    commit(payload)
                    end = ms()
                    times.append(
                        dict(
                            stage=phase,
                            mode=mode,
                            round=i,
                            cpuCores=len(active),
                            cases=scene["count"],
                            packets=len(names) * reps,
                            sceneMS=scene["totalMS"],
                            diceMS=elapsed,
                            finalMS=end - close,
                            totalMS=end - start,
                            peakQueue=scene["pending"],
                            proof=sha(payload),
                            temp=heat,
                        )
                    )
        # Short sustained window. Chunking preserves termination and AC checks.
        for round_no in range(3):
            for name, engine in (
                [("cpu", cpu), ("gpu", gpu)]
                if round_no % 2 == 0
                else [("gpu", gpu), ("cpu", cpu)]
            ):
                names = ("extra1", "new1", "boundaries")
                heat = monitor()
                start = ms()
                for _ in range(6):
                    data, _ = work(engine, names, 24)
                    monitor()
                samples.append(
                    [round_no, name, ms() - start, heat, monitor(), sha(data)]
                )
    limit(cpus)
    return dict(
        durationMS=ms() - series_start,
        sceneSetupMS=scene_setup,
        flags=flags,
        cases=menu,
        startC=temp0,
        endC=monitor(),
        records=times,
        segments=samples,
    )
