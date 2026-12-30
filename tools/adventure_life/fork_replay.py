"""Inherit verified road outcomes exactly and start the alternative at the first decision."""

import os
import shutil
import sys
from pathlib import Path

import replay

from strength.adventure.chain_catalog import require
from strength.adventure.validation import verify_bundle
from strength.physical_workers import physical_cpus

if __name__ == "__main__":
    previous = Path(os.environ["LC"])
    root = Path(os.environ["PHASE"]) / sys.argv[1]
    require(
        not root.exists() and __debug__ and root.parent == previous / "history-first",
        "use an isolated output",
    )
    root.mkdir()
    addr = (previous / "level-one/address").read_text()
    verify_bundle(previous / "level-one" / addr, addr)
    for d in ("level-one", "road-2"):
        shutil.copytree(previous / d, root / d)
    shutil.copyfile(previous / "full-queue.json", root / "full-queue.json")
    os.environ.update(LC=str(root), LIFE_FORK="close")
    replay.run(root, physical_cpus(), inherit=True)
