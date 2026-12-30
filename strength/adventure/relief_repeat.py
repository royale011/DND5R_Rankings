"""Two additional groups under the same appointments, light and enemy conditions."""

import gzip
import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import relief_workshop as entry
from .chain_catalog import require
from .validation import digest, encode, verify_bundle

ID = (62751001, 63917001)


def draws(who, stage):
    routine = entry.outer.support.sample if stage == "alert" else entry.outer.sample
    kind = "evade" if stage == "evade" else "clash"
    templates = routine(who, "two", "pair", kind)
    seq = sorted({q["seed"] for q in templates})
    require(len(seq) == 64 and not any(start in seq for start in ID), "unseen runs")
    for j, q in enumerate(templates):
        b, x = divmod(seq.index(q["seed"]), 32)
        r = {**q, "seed": ID[b] + x}
        if stage == "split":
            for k in ("rear", "partner"):
                yield {**r, "arrangement": k}
        elif stage == "originals":
            for k in (False, True):
                yield {**r, "openCover": k}
        else:
            require(stage == "alert", "unknown route")
            yield r


def run(root, out, workers):
    require(
        not root.resolve().is_relative_to(ROOT) and not out.resolve().is_relative_to(ROOT), "external only"
    )
    out.mkdir()
    actors = entry.actors(root)
    author = entry.outer
    source = json.loads((entry.audit.parent.PUBLIC / "manifest.json").read_bytes())["extra"]
    original = author.LAB.base.seal(out, author.driver()) / "driver.mjs"
    earlier = author.LAB.base.seal(out, author.support.driver()) / "driver.mjs"
    entry_driver = entry.driver(out)
    for who, base in actors.items():
        anchor = root / source["versions"][who]
        verify_bundle(anchor, anchor.name)
        for stage, program, actor in [
            ("alert", earlier, anchor),
            ("originals", original, base),
            ("split", entry_driver, entry.variant(base)),
        ]:
            jobs = list(draws(who, stage))
            rows = author.core.prior.field.execute(program, actor, jobs, workers)
            (out / (who + "-" + stage + ".json.gz")).write_bytes(gzip.compress(encode(rows), mtime=0))
            print(who, stage, len(rows), sum("goal" in r for r in rows), digest(rows), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
