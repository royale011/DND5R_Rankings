"""Lossless framing for a single long adventure receipt. Keep the worker's
stream bound. No partial JSON, missing worker, or extra row is acceptable."""

import base64
import hashlib
import json
import subprocess
import sys
import zlib
from pathlib import Path


def unpack(data):
    marker, expected, packed = data.strip().split(b" ")
    if marker != b"turn-v1":
        raise ValueError("unknown result format")
    blob = base64.b64decode(packed, validate=True)
    stream = zlib.decompressobj()
    raw = stream.decompress(blob, 1024 * 1024)
    if (
        not stream.eof
        or stream.unused_data
        or stream.unconsumed_tail
        or hashlib.sha256(raw).hexdigest() != expected.decode("ascii")
    ):
        raise ValueError("incomplete or invalid receipt")
    return json.loads(raw)


def jobs(engine, requests, workers):
    from strength.physical_workers import Job, run_jobs

    from .field_profiles import require

    tasks = [
        Job(
            str(i),
            [
                sys.executable,
                "-IB",
                str(Path(__file__).resolve()),
                str(engine),
                json.dumps([q]),
            ],
            timeout=240,
            env={"UV_THREADPOOL_SIZE": "1"},
        )
        for i, q in enumerate(requests)
    ]
    results = {}
    for r in run_jobs(tasks, workers):
        require(
            r.exitcode == 0
            and not r.stdout_truncated
            and not r.timed_out
            and not r.error
            and r.key not in results,
            f"record {r.key} (exit {r.exitcode}, truncated {r.stdout_truncated}, timeout {r.timed_out}): {r.error} "
            + r.stderr.decode(errors="replace"),
        )
        results[r.key] = unpack(r.stdout)
    require(len(results) == len(tasks), "missing receipt")
    return [results[t.key] for t in tasks]


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    if (
        hashlib.sha256((folder / "manifest.json").read_bytes()).hexdigest()
        != folder.name
    ):
        raise ValueError("unknown edition")
    raw = subprocess.check_output(
        ["node", "--v8-pool-size=1", str(folder / "cove_west_run.mjs"), sys.argv[2]],
        timeout=220,
    )
    if not raw or len(raw) > 1024 * 1024 or len(raw.splitlines()) != 1:
        raise ValueError("expected one bounded episode")
    sys.stdout.buffer.write(
        b"turn-v1 "
        + hashlib.sha256(raw).hexdigest().encode()
        + b" "
        + base64.b64encode(zlib.compress(raw))
        + b"\n"
    )
