"""Separate fresh worker processes. Parent uses an already bound CPU."""

import hashlib
import json
import os
import resource
import subprocess
import sys
import time
from pathlib import Path


def one(data, mode, out):
    begin = time.perf_counter_ns()
    from court import attempt, clear, evaluate, panel

    from strength.adventure.validation import digest, encode

    imported = time.perf_counter_ns()
    rows = panel(data)
    loaded = time.perf_counter_ns()
    clear()
    bank = evaluate(rows, mode)
    evaluated = time.perf_counter_ns()
    doc = [
        [k, trio, *[str(v[q]) for q in ("accept", "wind", "uses", "gain")]]
        for (k, trio), v in bank.items()
    ]
    raw = encode(doc)
    with out.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    actual = json.loads(out.read_bytes())
    assert len(actual) == 1144 and digest(doc) == digest(actual)
    checked = time.perf_counter_ns()
    print(
        json.dumps(
            dict(
                mode=mode,
                importNS=imported - begin,
                readNS=loaded - imported,
                executeNS=evaluated - loaded,
                writeCheckNS=checked - evaluated,
                peakKiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                jobs=attempt.cache_info().misses,
                sha=hashlib.sha256(raw).hexdigest(),
            )
        )
    )


def pairs(data, out):
    out.mkdir()
    bank = {}
    rows = []
    for n in range(6):
        for mode in ("mean", "flash") if n % 2 == 0 else ("flash", "mean"):
            begin = time.perf_counter_ns()
            payload = subprocess.check_output(
                [
                    sys.executable,
                    "-B",
                    __file__,
                    "one",
                    str(data),
                    mode,
                    str(out / f"{n}-{mode}.json"),
                ]
            )
            ns = time.perf_counter_ns() - begin
            cell = json.loads(payload)
            assert cell["sha"] == bank.setdefault(mode, cell["sha"])
            rows.append(dict(wallNS=ns, pair=n, **cell))
    (out / "pairs.json").write_text(json.dumps(rows, indent=2))
    print(bank)


if __name__ == "__main__":
    if sys.argv[1] == "one":
        one(Path(sys.argv[2]), sys.argv[3], Path(sys.argv[4]))
    else:
        pairs(Path(sys.argv[1]), Path(sys.argv[2]))
