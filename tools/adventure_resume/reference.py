"""A fresh run with the same job boundaries and reporting shortcuts as the saved frames."""

from time import perf_counter

import bank
import batch
import branch
import play

from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.storage import checksum


def run(cache, work, day, reverse, dest):
    start = perf_counter()
    directory = play.read(work / "blocks/directory.json")
    ids = [i for b in directory["book"] for i in b["ids"] if i in bank.IDS[day]]
    require(sorted(ids) == bank.IDS[day], "incomplete independent roster")
    if reverse:
        ids.reverse()
    branch.configure(cache, dest / "runtime")
    ready = perf_counter()
    batch.run(dest / "runtime", dest / "output", ids, "team", width=8 if day == "doors" else 1)
    timing = {
        "total": perf_counter() - start,
        "prepared": ready - start,
        "day": day,
        "reverse": reverse,
        "index": checksum(dest / "output/index.json"),
        "rankEligible": False,
    }
    (dest / "timing.json").write_bytes(encode(timing))
    print(timing, flush=True)
