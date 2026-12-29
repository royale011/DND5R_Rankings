"""On FLOW: execute live, currently owed guard damage only. No ahead-of-time draws."""

from pathlib import Path
import ctypes as C
import time, subprocess, sys, os, json, shutil
from contextlib import contextmanager
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.storage import ROOT, checksum

HERE = Path(__file__).resolve().parent
now = time.perf_counter_ns


@contextmanager
def kernel(device):
    from local_dice.opencl import Runtime, ptr, integer, check, size

    runtime = Runtime()
    (handle,) = [k for k, desc in runtime.devices() if desc == device]
    code = integer()
    allocated = []

    def get(name, value):
        check(code.value, name)
        allocated.append((getattr(runtime, "clRelease" + name), value))
        return value

    try:
        context = get(
            "Context",
            runtime.clCreateContext(
                None, 1, C.byref(handle), None, None, C.byref(code)
            ),
        )
        queue = get(
            "CommandQueue",
            runtime.clCreateCommandQueue(context, handle, 0, C.byref(code)),
        )
        source = (C.c_char_p * 1)((HERE / "damage.cl").read_bytes())
        program = get(
            "Program",
            runtime.clCreateProgramWithSource(context, 1, source, None, C.byref(code)),
        )
        check(
            runtime.clBuildProgram(
                program, 1, C.byref(handle), b"-cl-std=CL1.2", None, None
            ),
            "damage kernel",
        )
        task = get("Kernel", runtime.clCreateKernel(program, b"resolve", C.byref(code)))
        a = ptr(
            get(
                "MemObject",
                runtime.clCreateBuffer(context, 4, 16 * 12, None, C.byref(code)),
            )
        )
        b = ptr(
            get(
                "MemObject",
                runtime.clCreateBuffer(context, 2, 16 * 8, None, C.byref(code)),
            )
        )
        for k, v in enumerate((a, b)):
            check(runtime.clSetKernelArg(task, k, C.sizeof(ptr), C.byref(v)), "bind")

        def solve(rows):
            n = len(rows)
            require(
                0 < n <= 16
                and all(
                    len(row) == 3
                    and all(type(x) is int for x in row)
                    and 0 < row[0] < 2**32
                    and 1 <= row[1] <= 64
                    and 1 <= row[2] <= 100
                    for row in rows
                ),
                "live scope",
            )
            samples = (C.c_uint * (3 * n))(*(v for row in rows for v in row))
            answer = (C.c_uint * (2 * n))()
            check(
                runtime.clEnqueueWriteBuffer(
                    queue, a, 1, 0, 12 * n, samples, 0, None, None
                ),
                "send",
            )
            width = size(n)
            check(
                runtime.clEnqueueNDRangeKernel(
                    queue, task, 1, None, C.byref(width), None, 0, None, None
                ),
                "dispatch",
            )
            check(
                runtime.clEnqueueReadBuffer(
                    queue, b, 1, 0, 8 * n, answer, 0, None, None
                ),
                "return",
            )
            return [
                row + [int(answer[2 * i]), int(answer[2 * i + 1])]
                for i, row in enumerate(rows)
            ]

        yield solve
    finally:
        for free, item in reversed(allocated):
            free(item)


def cpu(request):
    x, n, sides = request
    result = 0
    for _ in range(n):
        x ^= x << 13 & 0xFFFFFFFF
        x ^= x >> 17
        x ^= x << 5 & 0xFFFFFFFF
        result += 1 + ((x * sides) >> 32)
    return [request[0], n, sides, result, x]


def summarize(folder):
    d = json.loads((folder / "measured.json").read_bytes())
    measures = [
        t["numeric"] for q in d["workers"] for t in q["details"] if "numeric" in t
    ]
    require(len(measures) == 16 and d["receipts"]["parts"] == 104, "missing work")
    return dict(
        workerS=sum(r["wall"] for r in d["workers"]),
        seconds=d["seconds"],
        execution=d["report"]["seconds"],
        events=d["report"]["proof"],
        history=d["receipts"]["log"],
        replies=sorted(r for q in measures for r in q["replies"]),
        **{
            k: sum(q[k] for q in measures)
            for k in (
                "count",
                "faces",
                "offered",
                "ns",
                "rolls",
                "uniform",
                "hostNS",
                "waitNS",
            )
        },
    )


def test(kit, cache, day, dest):
    sys.path.insert(0, str(kit))
    from devices import device_selection, guarded, limit, profile
    from local_dice.opencl import Runtime

    require(
        os.name == "posix"
        and not dest.exists()
        and day.resolve().is_relative_to("/tmp")
        and shutil.disk_usage("/tmp").free > 5 << 30,
        "fresh local output",
    )
    env = profile(Path.home(), 1024, None, 300 << 30)
    cpus = env["physical"][:16]
    require(len(cpus) == 16 and env["budgetMiB"] >= 1024, "resource envelope")
    limit(cpus)
    start = now()
    root = day / ("transit-" + dest.stem)
    root.mkdir()
    os.environ["XDG_CACHE_HOME"] = str(root)
    source = summarize(day / "diceBase")
    with guarded(cpus) as (backend, monitor):
        devices = [d for _, d in Runtime().devices()]
        chosen = device_selection(devices, backend)
        require(chosen is not None, "no unique monitored device")
        gpu = devices[chosen]
        with kernel(gpu) as compute:
            for x in ([1, 1, 6], [4378, 5, 8], [0xFFFFFFFF, 64, 100]):
                require(compute([x]) == [cpu(x)], "canary mismatch")
            warm = now() - start
            before = monitor()
            history = []
            for index, delay in enumerate((0, 250000)):
                path = root / str(index)
                path.mkdir()
                out = day / ("numeric-live-" + dest.stem+"-"+ str(index))
                env = dict(os.environ, DND5R_NUMERIC=str(path))
                rows = []
                submitted = []
                temp = monitor()
                clock = now()
                last = clock
                with subprocess.Popen(
                    [
                        sys.executable,
                        "-B",
                        str(HERE / "chambers.py"),
                        str(cache),
                        str(day / "observed"),
                        str(day / "ref"),
                        str(out),
                        "court+numeric",
                        "fast",
                        "7",
                    ],
                    env=env,
                    cwd=ROOT,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                ) as job:
                    try:
                        while job.poll() is None:
                            if now() - last > 400000000:
                                temp = max(temp, monitor())
                                last = now()
                                require(last - clock < 100000000000, "timeout")
                            names = sorted(path.glob("*.request"))
                            if not names:
                                time.sleep(0.0001)
                                continue
                            if delay:
                                time.sleep(delay / 1e9)
                                names = sorted(path.glob("*.request"))
                            current = [json.loads(f.read_bytes()) for f in names]
                            begin = now()
                            answers = compute(current)
                            end = now()
                            require(
                                answers == [cpu(x) for x in current], "different stream"
                            )
                            for name, r in zip(names, answers, strict=True):
                                name.unlink()
                                tmp = name.with_suffix(".pending")
                                tmp.write_bytes(encode(r))
                                tmp.rename(name.with_suffix(".reply"))
                            rows.append(
                                [len(names), begin - clock, end - begin, now() - end]
                            )
                            submitted.extend(answers)
                    except BaseException:
                        job.terminate()
                        job.communicate()
                        raise
                    stdout, stderr = job.communicate()
                    require(job.returncode == 0, stderr.decode(errors="replace")[-775:])
                stats = summarize(out)
                require(
                    all(
                        source[k] == stats[k]
                        for k in (
                            "events",
                            "history",
                            "count",
                            "faces",
                            "rolls",
                            "uniform",
                        )
                    )
                    and stats["offered"] == len(submitted) == 64
                    and sorted(submitted) == stats["replies"],
                    "not equivalent",
                )
                history.append(
                    dict(
                        delayNS=delay,
                        rows=rows,
                        evidence=stats,
                        clockNS=now() - clock,
                        peakSampleC=temp,
                    )
                )
    dest.write_bytes(
        encode(
            dict(
                device=gpu,
                peakBefore=before,
                prepareNS=warm,
                baseline=source,
                runs=history,
                program=checksum(HERE / "damage.cl"),
                rankEligible=False,
            )
        )
    )
    print(
        [
            (len(a["rows"]), max(z[0] for z in a["rows"]), a["evidence"]["waitNS"])
            for a in history
        ]
    )


if __name__ == "__main__":
    test(*map(Path, sys.argv[1:5]))
