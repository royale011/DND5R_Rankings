"""One continuous set of 1A starts per independent block. No new trials on recovery."""

import gzip
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.validation import verify_bundle
from strength.storage import ROOT


def run(root, cores, *, inherit=False, road_only=False, after_payment=False):
    here = Path(__file__).resolve().parent
    require(
        root.is_dir() and not root.resolve().is_relative_to(ROOT),
        "external work folder required",
    )
    require(
        Path.cwd().resolve() == ROOT.resolve() and os.environ["W"] == str(ROOT),
        "wrong runtime",
    )
    source = root / "level-one"
    addr = (source / "address").read_text()
    verify_bundle(source / addr, addr)
    require(
        cores
        and len(set(cores)) == len(cores)
        and set(cores) <= os.sched_getaffinity(0)
        and len(
            {
                Path(
                    f"/sys/devices/system/cpu/cpu{i}/topology/thread_siblings_list"
                ).read_text()
                for i in cores
            }
        )
        == len(cores),
        "physical Linux cores",
    )
    batches = [
        ("road-2", "run_road.mjs"),
        ("crossing-2", "crossing.mjs"),
        ("intake-2", "dispatch.mjs"),
        ("to-entrance-3", "trail.mjs"),
        ("scouting-2", "approach.mjs"),
        ("shots-2", "contact.mjs"),
    ]
    if after_payment:
        require(
            not inherit and not road_only and (root / "road.json").is_file(),
            "existing payment required",
        )
        batches = batches[3:]
    if road_only:
        require(not inherit, "cannot reuse a decision that changed")
        batches = batches[:3]
    if inherit:
        # Only road combat predates the observed fork. Output remains isolated.
        require((root / "road-2").is_dir(), "missing opening")
        batches = batches[1:]
    require(
        all(not (root / folder).exists() for folder, _ in batches),
        "use a new output folder",
    )
    for f in () if inherit or road_only or after_payment else ("symbols", "open1"):
        subprocess.run(["node", str(here / (f + ".mjs"))], check=True)
    for folder, script in batches:
        tmp = root / folder
        tmp.mkdir()

        def jobs(i, script=script, tmp=tmp):
            start, stop = (572 * h // len(cores) for h in (i, i + 1))
            args = [
                "taskset",
                "-c",
                str(cores[i]),
                "node",
                str(here / script),
                str(tmp),
                str(start),
                str(stop),
            ]
            with (tmp / f"worker{i}.log").open("xb") as fp:
                subprocess.run(args, stdout=fp, check=True)

        with ThreadPoolExecutor(len(cores)) as pool:
            for task in as_completed([pool.submit(jobs, i) for i in range(len(cores))]):
                task.result()
        for j in range(572):
            loaded = json.loads(gzip.decompress((tmp / f"{j}.gz").read_bytes()))
            require(
                len(loaded["rows"] if folder == "road-2" else loaded) == 8,
                "incomplete crossing",
            )
        print(folder, 572, flush=True)
        if folder == "crossing-2":
            subprocess.run([sys.executable, "-B", here / "split.py"], check=True)
    if not after_payment:
        subprocess.run([sys.executable, "-B", here / "read_road.py"], check=True)
    if not road_only:
        subprocess.run([sys.executable, "-B", here / "check_contact.py"], check=True)


if __name__ == "__main__":
    require(__debug__, "run without -O")
    run(Path(os.environ["LC"]), [int(k) for k in sys.argv[1].split(",")])
