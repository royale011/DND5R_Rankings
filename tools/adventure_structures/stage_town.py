"""Build a temporary, transportable 2A test for one user's two computers."""

import gzip
import hashlib
import json
import shutil
import sys
from pathlib import Path

import bench
import flight
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.storage import ROOT

from strength.adventure.verified_bytes import read_edition as opened


def sha(x):
    return hashlib.sha256(x).hexdigest()


def package(work, cache, path):
    path.mkdir()
    depot = path / "pool"
    depot.mkdir()
    ref = work / "move-0-js"
    reference = {p.name: sha(gzip.decompress(p.read_bytes())) for p in ref.glob("*.gz")}
    require(len(reference) == 384, "missing consultations")
    plans = {}
    for mode in ["js", "native"]:
        src = work / ("new-" + mode)
        jobs = bench.makejobs(
            cache, src, ref, "2A", "standard", flight.select("2A", "mixed"), 24
        )
        index = {}
        rows = []
        for job in jobs:
            addr = Path(job.argv[3])
            if addr.name not in index:
                members = opened(addr)
                inventory = {}
                for k, v in members.items():
                    if k == "adventure/route.node":
                        continue
                    digest = sha(v)
                    inventory[k] = digest
                    f = depot / (digest + ".txt")
                    if not f.exists():
                        f.write_bytes(v)
                index[addr.name] = inventory
            q = json.loads(job.argv[-1])
            for row in q:
                row["file"] = Path(row["file"]).name
            rows.append([list(index).index(addr.name), job.env, q])
        if plans:
            require(rows == plans["js"]["rows"], "different assignments")
        plans[mode] = {"files": list(index.values()), "rows": rows}
    shutil.copyfile(work / "new-js/2A.mjs", path / "town.mjs")
    for p in (
        "node_api.h",
        "node_api_types.h",
        "js_native_api.h",
        "js_native_api_types.h",
    ):
        shutil.copyfile(Path("/usr/include/node") / p, path / p)
    (path / "tasks.json").write_bytes(encode({"modes": plans, "proof": reference}))
    for name in ("route.cpp", "town.py", "host_compare.py"):
        shutil.copyfile(Path(__file__).with_name(name), path / name)
    shutil.copyfile(ROOT / "strength/physical_workers.py", path / "physical_workers.py")


if __name__ == "__main__":
    package(*map(Path, sys.argv[1:4]))
