"""Inspect only the paired conditions that have actually run."""

import json
import sys
from pathlib import Path

from .adventure import bell_review as data
from .adventure.chain_catalog import require
from .adventure.sortie_results import rows
from .storage import ROOT

TEMPLATE = ROOT / "strength/weight-preview/bell.html"
PAGE = ROOT / "docs/weight-preview/bell.html"


def model():
    data.public()

    def assemble(file, fields, values):
        packed = {}
        for r in rows(data.PUBLIC / file):
            key = "/".join(r[f] for f in fields.split())
            require(key not in packed, "duplicate condition")
            packed[key] = {k: int(r[k]) for k in values.split()}
        return packed

    party = assemble(
        "paired.csv",
        "plan info enemy part arm mode",
        "start original other both fromStart fromRef wonFull wonRef wonNet deathFull deathRef deadFull deadRef tookFull tookRef releaseFull releaseRef relayedFull relayedRef timeoutFull timeoutRef strictFull stricterFull stricterRef gained lost",
    )
    cave = assemble("cave_pair.csv", "key armor arm part mode", "n giftFull giftRef giftNet homeFull homeRef")
    den = assemble(
        "den.csv",
        "level part",
        "n offered answered refusedWin noWin open hostageDead deadParty noYeemik available replyInOpen answeredBefore",
    )
    require((len(party), len(cave), len(den)) == (456, 72, 6), "incomplete panel")
    for x in party.values():
        require(
            x["both"] > 0 and x["wonFull"] - x["wonRef"] == x["wonNet"] == x["gained"] - x["lost"],
            "unmatched parties",
        )
    return {"party": party, "cave": cave, "den": den}


def render():
    text = TEMPLATE.read_text()
    require(text.count("@@DATA@@") == 1, "template split")
    return text.replace("@@DATA@@", json.dumps(model(), separators=(",", ":"))).encode()


if __name__ == "__main__":
    if len(sys.argv) == 2:
        Path(sys.argv[1]).write_bytes(render())
    else:
        require(render() == PAGE.read_bytes(), "regenerate bell inspector")
