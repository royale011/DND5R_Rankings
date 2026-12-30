"""Per-process Linux measurements including module imports and final output validation."""

import json
import resource
import runpy
import sys
import time
from pathlib import Path

if __name__ == "__main__":
    t = time.monotonic_ns()
    target = sys.argv[1]
    if target not in (
        "source",
        "isolate",
        "inspect_plans",
        "execute",
        "compare",
        "cross_check",
    ):
        raise ValueError("unknown measurement")
    program = Path(__file__).with_name(target + ".py")
    sys.argv = [str(program), *sys.argv[2:]]
    runpy.run_path(str(program), run_name="__main__")
    used = resource.getrusage(resource.RUSAGE_SELF)
    print(
        json.dumps(
            dict(
                phase=target,
                wallNS=time.monotonic_ns() - t,
                cpuMS=round(1000 * (used.ru_utime + used.ru_stime), 3),
                peakKiB=used.ru_maxrss,
            )
        )
    )
