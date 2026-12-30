"""Bounded probe of the ready-set handoff, including process startup."""

import json, time, sys, subprocess, shutil
from pathlib import Path
from strength.physical_workers import physical_cpus


def run(kit, folder, digest, parent, options):
    sys.path.insert(0, str(kit))
    from devices import guarded

    cpu = physical_cpus()
    if (
        len(cpu) != 16
        or parent.exists()
        or not parent.resolve().is_relative_to("/tmp")
        or shutil.disk_usage(Path.home()).free < 301 << 30
    ):
        raise ValueError("probe scope")
    parent.mkdir()
    with guarded(cpu) as (_, monitor):
        for width in (15, 16) if options else (16, 15):
            start = time.monotonic()
            while monitor() > 62 and time.monotonic() - start < 60:
                time.sleep(2)
            levels = [monitor()]
            if levels[0] > 70:
                raise ValueError("cooldown")
            dest = parent / str(width)
            before = time.perf_counter_ns()
            # Child owns its subprocesses and always drains them on interruption.
            program = Path(__file__).with_name("ready.py")
            proc = subprocess.Popen(
                [
                    sys.executable,
                    "-B",
                    str(program),
                    str(folder),
                    digest,
                    str(dest),
                    str(width),
                    *options,
                ],
                start_new_session=True,
            )
            try:
                while proc.poll() is None:
                    levels.append(monitor())
                    if time.perf_counter_ns() - before > 70_000_000_000:
                        raise TimeoutError("unverified")
                    time.sleep(0.05)
            finally:
                if proc.poll() is None:
                    import signal

                    proc.send_signal(signal.SIGINT)
                    proc.wait()
            if proc.returncode:
                raise ValueError("discard partial trial")
            data = dict(
                sampleC=levels, outer=time.perf_counter_ns() - before, signed=digest
            )
            (dest / "monitor.json").write_text(json.dumps(data))


if __name__ == "__main__":
    run(
        Path(sys.argv[1]),
        Path(sys.argv[2]),
        sys.argv[3],
        Path(sys.argv[4]),
        sys.argv[5:],
    )
