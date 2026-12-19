"""Let two companions precede the wizard without moving the wizard's turn."""

import gzip
import sys
from pathlib import Path

from strength.storage import ROOT

from . import relief_workshop as study
from .chain_catalog import require
from .cove_eye_edition import install
from .relief_repeat import draws
from .validation import digest, encode


def inputs(who):
    first = study.outer.sample(who, "two", "pair", "clash")
    second = [q for q in draws(who, "originals") if not q["openCover"]]
    return [{**q, "arrangement": "duo"} for q in first + second]


def run(root, out, n):
    require(
        not out.resolve().is_relative_to(ROOT) and not root.resolve().is_relative_to(ROOT), "external only"
    )
    out.mkdir()
    actors = study.actors(root)
    files = study.outer.LAB.base.files(study.driver(out).parent)
    install(
        files,
        "driver.mjs",
        [
            (
                "q.arrangement==='partner'&&id==='cleric'?-1:0",
                "q.arrangement==='duo'&&['cleric','warlock'].includes(id)?-1:0",
            )
        ],
    )
    driver = study.outer.LAB.base.seal(out, files) / "driver.mjs"
    for who, base in actors.items():
        rows = study.outer.core.prior.field.execute(driver, study.variant(base), inputs(who), n)
        print(who, digest(rows), sum("goal" in r for r in rows), flush=True)
        (out / (who + ".json.gz")).write_bytes(gzip.compress(encode(rows), mtime=0))


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
