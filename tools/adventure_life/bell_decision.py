"""The ninth slot has an already declared later use. Preserve it except for a visible risk."""

import json
import os
import sys
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.cove_eye_edition import install
from strength.adventure.validation import encode


def planned(parent, target):
    files = opened(parent)
    install(
        files,
        "adventure/dismantle.mjs",
        [
            (
                "    function hero(id){",
                Path(__file__).with_name("hold_ninth.inc").read_text()
                + "\n    function hero(id){",
            ),
            (
                """          const urgent=ids.some(k=>pc(k).hp*2<=pc(k).p.hp);
          const via=quote(id,'Power Word Stun','slot',8)?'slot':
            id===subject?'grand':urgent?'wish':null;""",
                """          const via=decideStun(id,timing);""",
            ),
        ],
    )
    return seal(target, files)


if __name__ == "__main__":
    work = Path(os.environ["PHASE"])
    src = work / "check-h"
    target = work / sys.argv[1]
    target.mkdir()
    booked = json.loads((work / "bell/cases.json").read_bytes())
    require(all(q["forecast"] for q in booked), "unannounced plan")
    data = json.loads((src / "made.json").read_bytes())
    found = {k: planned(src / q, target).name for k, q in data.items()}
    (target / "made.json").write_bytes(encode(found))
    print(found)
