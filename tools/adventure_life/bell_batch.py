"""Only complete per-seed files are checkpointed. No rerolls after failure."""

import gzip
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, verify_bundle
from strength.physical_workers import physical_cpus

root = Path(os.environ["PHASE"])


def run(label, folder, variant, mode, approach, first, last):
    source = root / folder
    mark = json.loads((source / "made.json").read_bytes())[mode]
    ctrl = source / mark
    verify_bundle(ctrl, mark)
    cps = physical_cpus()
    cases = root / "bell/cases.json"
    source_id = digest(
        [mark, variant, mode, approach, sha256(cases.read_bytes()).hexdigest()]
    )
    dest = root / label
    dest.mkdir(exist_ok=True)
    pin = dest / "plan"
    if pin.exists():
        require(pin.read_text() == source_id, "program change")
    else:
        pin.write_text(source_id)

    def block(cpu, start, stop):
        for n in range(start, stop, 4):
            end = min(n + 4, stop)
            exists = [(dest / f"{i}.gz").exists() for i in range(n, end)]
            if all(exists):
                continue
            batch = dest / f"block{n}"
            batch.mkdir(exist_ok=True)
            with (dest / f"job-{n}.log").open("ab") as stream:
                subprocess.run(
                    [
                        "taskset",
                        "-c",
                        str(cpu),
                        "node",
                        "--v8-pool-size=1",
                        ctrl / "adventure/field_run.mjs",
                        cases,
                        batch,
                        str(n),
                        str(end),
                        approach,
                        variant,
                    ],
                    check=True,
                    stdout=stream,
                    stderr=subprocess.STDOUT,
                )
            for i in range(n, end):
                path = batch / f"{i}.gz"
                rows = json.loads(gzip.decompress(path.read_bytes()))
                require(
                    len(rows) == 25
                    and all(
                        r["report"]["q"]["seed"] == jcases[i]["seed"]
                        and r["report"]["rankEligible"] is False
                        for r in rows
                    ),
                    "missing member",
                )
                live = dest / path.name
                if live.exists():
                    require(
                        live.read_bytes() == path.read_bytes(),
                        "interrupted pack changed",
                    )
                else:
                    path.rename(live)
            print(cpu, n, end, flush=True)

    jcases = json.loads(cases.read_bytes())
    require(0 <= first < last <= len(jcases) == 144 and len(cps) <= 16, "out of range")
    with ThreadPoolExecutor(len(cps)) as pool:
        workers = []
        for i, cpu in enumerate(cps):
            low = first + (last - first) * i // len(cps)
            high = first + (last - first) * (i + 1) // len(cps)
            workers.append(pool.submit(block, cpu, low, high))
        for f in workers:
            f.result()
    print(label, first, last, source_id)


if __name__ == "__main__":
    run(*sys.argv[1:6], *map(int, sys.argv[6:]))
