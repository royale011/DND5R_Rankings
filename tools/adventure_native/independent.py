"""Distinct per-request seeds on a single tested task family. Compare the full tape."""

from pathlib import Path
from array import array
import json, os, sys, subprocess, ctypes as C, shutil
from time import perf_counter_ns as tick

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from packet import prepare, CPU, check, sha
from devices import guarded, profile, device_selection, limit


class Seeds:
    def __init__(self, cpu, work, plan):
        path = work / ("layout.dll" if os.name == "nt" else "layout.so")
        subprocess.run(
            [cpu.compiler, *cpu.flags, str(BASE / "seed_rows.cpp"), "-o", str(path)],
            check=True,
            timeout=55,
        )
        self.lib = C.CDLL(str(path))
        self.fn = self.lib.seed_rows
        self.fn.argtypes = [C.c_void_p, C.c_uint32, C.c_void_p, C.c_uint32, C.c_void_p]
        self.fn.restype = C.c_int
        self.tables = array(
            "I",
            (
                x
                for stride in range(2, 6)
                for table in plan.jump_table(stride * 32)
                for x in table
            ),
        )
        check(len(self.tables) == 4096, "stride table")

    def replace(self, raw, seeds):
        buf = C.create_string_buffer(raw, len(raw))
        a = array("I", seeds)
        check(
            self.fn(
                buf,
                len(raw) // 4,
                a.buffer_info()[0],
                len(a),
                self.tables.buffer_info()[0],
            )
            == 0,
            "unsupported frame",
        )
        return buf.raw

    def close(self):
        if os.name == "nt":
            import _ctypes

            _ctypes.FreeLibrary(self.lib._handle)


def verify_words(tape, i, single):
    def extract(data, index):
        a = memoryview(data).cast("I")
        j = a[5 + 16 * index : 5 + 16 * (index + 1)]
        k = 5 + a[1] + a[2] + a[3] + j[12] * 4
        b = a[k : k + j[13] * 4]
        check(len(b) == 4 * j[13] and all(v == index for v in b[::4]), "ownership")
        return (
            j[7:12].tobytes(),
            j[13],
            b[1::4].tobytes(),
            b[2::4].tobytes(),
            b[3::4].tobytes(),
        )

    check(extract(tape, i) == extract(single, 0), "different starting state")


def run(root, out, cpus, backend, monitor):
    os.environ.update(
        TMP=str(root), TEMP=str(root), TMPDIR=str(root), XDG_CACHE_HOME=str(root)
    )
    if os.name != "nt":
        os.nice(6)
    check(
        sha((BASE / "seeds.json").read_bytes())
        == "5e24104057ff43ea690159bbaa6dc58f7d2351ce431aeee952fb4b7638fa825e",
        "changed JS observations",
    )
    cases = json.loads((BASE / "cases.json").read_bytes())
    expected = json.loads((BASE / "seeds.json").read_bytes())
    plan, Runtime, Session, kernel = prepare(root)
    cpu = CPU(root, len(cpus))
    gpu = seeder = None
    try:
        t = tick()
        seeder = Seeds(cpu, root, plan)
        setup = tick() - t
        monitor(True)
        t = tick()
        devices = [meta for _, meta in Runtime().devices()]
        slot = device_selection(devices, backend)
        check(slot is not None, "no monitored device")
        gpu = Session(devices[slot][0])
        check(devices[slot] == gpu.properties, "wrong runtime")
        startup = tick() - t
        rows = []
        proof = {}
        for name in ("real-256", "extra0", "extra1"):
            monitor()
            jobs = cases[name]["jobs"]
            n = cases[name]["trials"]
            size = len(jobs)
            seeds, accepted = zip(*expected[name], strict=True)
            check(len(seeds) == len(set(seeds)) == size, "not distinct")
            single = [plan.emit([j], n, s) for j, s in zip(jobs, seeds, strict=True)]
            original = b"".join(cpu.execute(frame) for frame in single)
            packed = seeder.replace(plan.emit(jobs, n, 0), seeds)
            for i, f in enumerate(single):
                verify_words(packed, i, f)
            check(
                cpu.execute(packed) == gpu.execute(packed) == original,
                "different integer rows",
            )

            def serial(v):
                return json.dumps(v, separators=(",", ":"), allow_nan=False)

            text = serial(accepted)
            check(serial(plan.results(original, jobs, n)) == text, "JS mismatch")
            proof[name] = dict(
                count=size,
                trials=n,
                tape=sha(packed),
                output=sha(original),
                js=sha(text.encode()),
            )

            def execute(engine, method):
                # Preserve every draw. Compare true one-job requests and
                # gather on the caller side with a native seed fix-up.
                start = tick()
                if method == "single":
                    frames = [
                        plan.emit([j], n, s) for j, s in zip(jobs, seeds, strict=True)
                    ]
                else:
                    frames = [seeder.replace(plan.emit(jobs, n, 0), seeds)]
                encoded = tick()
                results = b"".join(engine.execute(frame) for frame in frames)
                got = tick()
                check(
                    results == original
                    and serial(plan.results(results, jobs, n)) == text,
                    "incomplete batch",
                )
                verified = tick()
                return [
                    encoded - start,
                    got - encoded,
                    verified - got,
                    verified - start,
                ]

            methods = [(a, b) for b in ("single", "batch") for a in ("cpu", "gpu")]
            for j in range(8):
                for device, method in methods[j % 4 :] + methods[: j % 4]:
                    # Flush only the seed-specific shortcut before cold input,
                    # not the loaded worker, the device or the rules program.
                    plan.block_pattern.cache_clear()
                    for temperature in ("new", "repeat"):
                        t = execute(cpu if device == "cpu" else gpu, method)
                        rows.append([name, j, device, method, temperature, *t])
        monitor()
        doc = dict(
            devices=devices,
            platform=sys.platform,
            chosen=slot,
            cores=len(cpus),
            compiler=subprocess.check_output(
                [cpu.compiler, "-dumpfullversion"], text=True
            ).strip(),
            kernel=kernel,
            setup=setup,
            startup=startup,
            hashes={
                name: sha((BASE / name).read_bytes())
                for name in (
                    "devices.py",
                    "dice_cpu.cpp",
                    "independent.py",
                    "seed_rows.cpp",
                    "packet.py",
                    "seeds.json",
                    "cases.json",
                )
            },
            clock="ns",
            rows=rows,
            columns=[
                "tag",
                "round",
                "device",
                "method",
                "state",
                "pack",
                "compute",
                "verify",
                "total",
            ],
            proof=proof,
            rankEligible=False,
        )
        out.write_text(
            json.dumps(doc, sort_keys=True, separators=(",", ":")), encoding="ascii"
        )
    finally:
        if gpu:
            gpu.close()
        if seeder:
            seeder.close()
        cpu.close()


def main(out):
    check(not out.exists(), "new receipt required")
    info = profile(out.parent, 512, None, 300 << 30)
    cpus = info["physical"][: info["cap"]]
    check(info["budgetMiB"] >= 512 and len(cpus) > 1, "resource budget")
    limit(cpus)
    work = out.parent / "seed-check"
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
