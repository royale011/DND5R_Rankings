"""Stage a benchmark from the pinned program image, not the developer checkout."""

import json
import shutil
import sys
from pathlib import Path

import column
import mine_input
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.storage import ROOT

from strength.adventure.verified_bytes import read_edition as opened


def stage(root, dest):
    dest.mkdir(exist_ok=False)
    shutil.copyfile(Path(__file__).with_name("host_compare.py"), dest / "pair.py")
    for path in ["mine.cpp", "mine.mjs"]:
        shutil.copyfile(Path(__file__).with_name(path), dest / path)
    shutil.copyfile(ROOT / "strength/physical_workers.py", dest / "physical_workers.py")
    (dest / "mine.txt").write_bytes(mine_input.raw())
    address = column.setup(root)
    parent = root / json.loads((address / "column.json").read_bytes())["parent"]
    for d in (address, parent):
        opened(d)
        shutil.copytree(d, dest / d.name)
    # Ship the referenced runtime dependencies together with the episode.
    engine = root / "79a6ab2b9e34c4c092d7a5580805c5d48844f464f4eb7d013bfa290c9916349f"
    opened(engine)
    shutil.copytree(engine, dest / engine.name)
    orig = json.loads((ROOT / "docs/work-notes/panel-20261229/waits.json").read_bytes())
    rows = json.loads((root / "delivery.json").read_bytes())["observed"]
    require(orig["program"] == column.SOURCE and len(rows) == 20, "changed program")
    for r, v in zip(rows, orig["rows"], strict=True):
        r.update(log=v["log"], events=v["events"])
    data = {
        "args": [
            address.name,
            column.SOURCE,
            parent.name,
            json.loads((root / column.SOURCE / "column.json").read_bytes())["parent"],
        ],
        "cases": rows,
        "waits": [{k: z["b"][k] for k in ("visits", "skipped")} for z in orig["rows"]],
    }
    (dest / "convoy.json").write_bytes(encode(data))


if __name__ == "__main__":
    stage(*map(Path, sys.argv[1:3]))
