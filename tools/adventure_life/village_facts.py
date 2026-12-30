"""Verified 1A primary route. Use the original scenarios and no cross-case state."""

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

from den_bridge import bridge
from den_inputs import floor
from den_lair import lair
from west_run import inputs


def config():
    return dict(
        **inputs(), bridge=bridge(), lair=lair(), den=floor(), waitForPatients=False
    )


def run(dest, lo, hi):
    base = Path(os.environ["LC"])
    old = Path(os.environ["WATCH_WORK"])
    cpus = physical_cpus()
    require(
        0 <= lo < hi <= 572 and 1 <= len(cpus) <= min(16, hi - lo), "physical cores"
    )
    require(
        not dest.resolve().is_relative_to(Path.cwd())
        and not dest.exists()
        and dest.is_absolute(),
        "new scratch folder",
    )
    previous = json.loads((old / "symmetric-report.json").read_bytes())
    require(
        not previous["eligible"]
        and os.environ.get("LIFE_ROAD_AID", "historical") in ("historical", "next"),
        "wrong entry",
    )
    dest.mkdir()
    cfg = config()
    (dest / "sources.json").write_bytes(encode(cfg))
    for side, folder in (
        ("ranged", base),
        ("close", base / "history-first/near-travel"),
    ):
        src = folder / "level-one"
        addr = (src / "address").read_text()
        verify_bundle(src / addr, addr)
        out = dest / side
        out.mkdir()

        def execute(i, out=out, folder=folder, side=side):
            a, b = [lo + (hi - lo) * t // len(cpus) for t in (i, i + 1)]
            env = {
                **os.environ,
                "LC": str(folder),
                "LIFE_FORK": side,
                "WEST_LIGHT": "restore",
                "WEST_PAUSE": "actual",
                "WEST_PICKUP": "on",
                "WEST_TEND": "individual",
                "WEST_POOL": "on",
                "H6_POLICY": "corners",
                "POOL_WAIT": "off",
                "POOL_CONTROL": "standard",
            }
            cmd = [
                "taskset",
                "-c",
                str(cpus[i]),
                "node",
                "--v8-pool-size=1",
                Path(__file__).with_name("road_to_village.mjs"),
                out,
                str(a),
                str(b),
            ]
            with (out / f"{i}.log").open("xb") as log:
                subprocess.run(
                    cmd, check=True, env=env, stdout=log, stderr=subprocess.STDOUT
                )

        with ThreadPoolExecutor(len(cpus)) as tasks:
            list(tasks.map(execute, range(len(cpus))))
        proof = []
        for j in range(lo, hi):
            v = json.loads(gzip.decompress((out / f"{j}.gz").read_bytes()))
            require(len(v) == 8, "partial run")
            proof.append([j, digest(v)])
        sign = dict(
            eligible=False,
            first=lo,
            last=hi,
            scenario=os.environ.get("LIFE_ROAD_AID", "historical"),
            actors=addr,
            side=side,
            source=digest(previous),
            config=digest(cfg),
            proof=digest(proof),
        )
        (out / "manifest.json").write_bytes(encode(sign))
        print(side, lo, hi, sign["proof"], flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), *map(int, sys.argv[2:4]))
