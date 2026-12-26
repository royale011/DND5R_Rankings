"""A second ruler at the physical handoff, with the same chime and bearer."""

import gzip
import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import chime_kas as kas
from . import continuity_audit as old
from .chain_catalog import require
from .grid_policy import choose
from .stone_days import NODE, jobs
from .validation import digest, encode, verify_bundle


def audit(earlier, alternate):
    runs = {}
    receipts = []
    for who in kas.CARRIERS:
        items = {}
        for mode, d in (("square", earlier), ("alternating", alternate)):
            x = json.loads(gzip.decompress((d / (who + ".gz")).read_bytes()))
            runs[mode, who] = [x["program"], digest(x["rows"])]
            items[mode] = {}
            for b in x["rows"]:
                require(b["spec"]["grid"] == mode and b["loan"]["owner"] == who, "wrong assignment")
                old.approach(b)
                items[mode][b["q"]["seed"]] = b
        require(all(len(t) == 64 for t in items.values()), "unpaired handoffs")
        receipts.append(choose(items, old.geometry))
        for s, b in items["square"].items():
            alt = items["alternating"][s]
            require(
                b["loan"] == alt["loan"] and kas.previous.handoff(b) == kas.previous.handoff(alt),
                "separate level 19 run required for unequal arrivals",
            )
    return {"receipts": receipts, "inputs": {m + "-" + k: v for (m, k), v in runs.items()}}


def run(root, earlier, out, workers):
    require(
        1 <= workers <= 16
        and all(not x.resolve().is_relative_to(ROOT.resolve()) for x in (root, earlier, out)),
        "outside workspace",
    )
    out.mkdir()
    inputs = kas.build.inputs(root)
    v = kas.build.earlier(root, inputs, "alternating", "same")
    for who in kas.CARRIERS:
        p = kas.issued(root, v, who)
        data = jobs(
            [*NODE, str(p / "adventure/continuity_driver.mjs")],
            kas.origin.questions("same")[::60],
            workers,
            4,
        )
        verify_bundle(p, p.name)
        (out / (who + ".gz")).write_bytes(gzip.compress(encode({"program": p.name, "rows": data}), mtime=0))
    print(audit(earlier, out)["receipts"])


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), int(sys.argv[4]))
