"""Resume both forks from the same checked pre-contact footage, in physical-core lanes."""

import gzip
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode, verify_bundle
from strength.physical_workers import physical_cpus


def batch(label, script, start, end):
    path = Path(os.environ["LC"])
    work = Path(os.environ["WATCH_WORK"])
    previous = Path(os.environ["PHASE"]) / "near-travel"
    require(
        start == 0
        and end == 572
        and work.is_absolute()
        and not work.resolve().is_relative_to(Path.cwd().resolve())
        and Path(label).name == label,
        "full batch in isolated directory only",
    )
    here = Path(__file__).resolve().parent
    cores = physical_cpus()
    require(
        cores
        and len(cores) <= 16
        and 0 <= start < end <= 572
        and end - start >= len(cores),
        "physical lanes",
    )
    require(
        script in ("contact", "after_post", "meet_at_fork", "reenter", "revisit_all"),
        "unknown job",
    )
    if not work.is_dir():
        work.mkdir()
    target = work / label
    target.mkdir()
    for mode, source in (("ranged", path), ("close", previous)):
        dest = target / mode
        dest.mkdir()
        addr = (source / "level-one/address").read_text()
        verify_bundle(source / "level-one" / addr, addr)

        def lane(i, source=source, dest=dest, mode=mode):
            low, high = [start + (end - start) * j // len(cores) for j in (i, i + 1)]
            cfg = {**os.environ, "LC": str(source), "LIFE_FORK": mode}
            with (dest / ("worker" + str(i) + ".log")).open("xb") as stream:
                subprocess.run(
                    [
                        "taskset",
                        "-c",
                        str(cores[i]),
                        "node",
                        "--v8-pool-size=1",
                        here / (script + ".mjs"),
                        dest,
                        str(low),
                        str(high),
                    ],
                    env=cfg,
                    stdout=stream,
                    stderr=subprocess.STDOUT,
                    check=True,
                )

        with ThreadPoolExecutor(max_workers=len(cores)) as workers:
            list(workers.map(lane, range(len(cores))))
        manifests = []
        for j in range(start, end):
            rows = json.loads(gzip.decompress((dest / f"{j}.gz").read_bytes()))
            require(len(rows) == 8, "lost role")
            manifests.append([j, digest(rows)])
        proof = dict(
            mode=mode,
            program=script,
            source=addr,
            starts=len(manifests),
            signature=digest(manifests),
            eligible=False,
        )
        (dest / "complete.json").write_bytes(encode(proof))
        print(proof, flush=True)


if __name__ == "__main__":
    batch(sys.argv[1], sys.argv[2], *map(int, sys.argv[3:5]))
