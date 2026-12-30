"""Same confirmed pre-choice seed and native party; no fitting to the rescue outcome."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import crag_edition, shaft_edition
from . import crag_runs as crag
from .chain_catalog import require
from .ritual_trials import load, record
from .validation import digest, verify_bundle

COMMON = {"intent": "hold", "brace": "shelf", "cover": True, "listen": "active"}
ARMS = {
    "shelf": {},
    "grip": {"brace": "grip"},
    "press": {"intent": "press", "brace": "none"},
    "tandem": {"intent": "tandem"},
    "glow": {"cover": False},
    "quiet": {"listen": "masked"},
    "passive": {"listen": "passive"},
    "posted": {"listen": "ordinary"},
    "pack": {"listen": "pack"},
    "warning": {"alert": True},
    "scout": {"front": "scout"},
    "captives": crag.LATE,
    "grip-glow": {"brace": "grip", "cover": False},
    "grip-scout": {"brace": "grip", "front": "scout"},
    "grip-passive": {"brace": "grip", "listen": "passive"},
    "grip-quiet": {"brace": "grip", "listen": "masked"},
    "no-rest": {"shelter": False},
}


def cases(tag):
    return [{**q, **COMMON, **ARMS[tag]} for q in crag.cases("line")]


def run(work, n, keys):
    require(
        not work.resolve().is_relative_to(ROOT.resolve()) and 0 < n <= 16 and set(keys) <= ARMS.keys(),
        "external jobs",
    )
    work.mkdir(exist_ok=True)
    if not (work / "package.gz").exists():
        base = crag_edition.build(work / "code")
        src = shaft_edition.edition(work / "programs", base)
        record(work, "package", src.name)
    src = work / "programs" / load(work, "package")
    verify_bundle(src, src.name)
    for key in keys or ARMS:
        rows = crag.work(src, cases(key), n)
        record(work, key, rows)
        print(key, len(rows), sum(x["reason"] == "delivered" for x in rows), digest(rows), flush=True)
    verify_bundle(src, src.name)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3:])
