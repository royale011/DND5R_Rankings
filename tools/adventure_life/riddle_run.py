"""One worker per permitted physical core. Only sealed independent positions cross process boundaries."""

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
from strength.storage import ROOT

here = Path(__file__).resolve().parent
p = Path(os.environ["PHASE"])
root = Path(os.environ["LC"])


def run(out):
    require(not out.resolve().is_relative_to(ROOT) and out.parent == p, "external only")
    forms = json.loads((p / "forms.json").read_bytes())
    verify_bundle(root / "bound" / forms["edition"], forms["edition"])
    cpus = physical_cpus()
    require(cpus and len(cpus) <= 16, "check eligible workers")
    pin = digest(
        [
            forms,
            sha256((here / "riddle_party.mjs").read_bytes()).hexdigest(),
            sha256(Path(__file__).read_bytes()).hexdigest(),
        ]
    )
    out.mkdir(exist_ok=True)
    marker = out / "plan"
    if marker.exists():
        require(marker.read_text() == pin, "different program")
    else:
        marker.write_text(pin)

    def launch(index):
        lo = 572 * index // len(cpus)
        hi = 572 * (index + 1) // len(cpus)
        with (out / f"log.{index}").open("ab") as log:
            subprocess.run(
                [
                    "taskset",
                    "-c",
                    str(cpus[index]),
                    "node",
                    here / "riddle_party.mjs",
                    out.name,
                    str(lo),
                    str(hi),
                ],
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
            )

    with ThreadPoolExecutor(len(cpus)) as workers:
        list(workers.map(launch, range(len(cpus))))
    print(pin, len(cpus), len(list(out.glob("*.gz"))))


if __name__ == "__main__":
    run(p / sys.argv[1])
