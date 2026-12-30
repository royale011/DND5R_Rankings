"""Reconnect the actual Hit Die sequence and pact ranks to sealed level 13 openings."""

import json
import sys
from pathlib import Path
from unittest.mock import patch

from strength.damage.named_cards import HIT_DIE

from . import trail_cards as old
from .chain_catalog import require
from .station_trials import dispatch
from .validation import digest


def wellness(c):
    die = int(c["hitDieFaces"])
    count = int(c["hitDieCount"])
    source = c.get("publication", {}).get("chassis", {}).get("template", "")
    require(die in (4, 6, 8, 10, 12, 20) and count > 0 and c["level"] == 13, "unrecognized hit dice")
    return [c["cls"], c["hp"], [die] * count, source, c.get("short", ""), [], []]


def named(c):
    profile = old.inputs(c)
    levels = sorted(c["levels"].items())
    dice = sorted((HIT_DIE[name] for name, n in levels for _ in range(n)), reverse=True)
    require(len(dice) == 13, "stale advancement")
    return [
        c["first_class"],
        c["hit_points"],
        dice,
        "",
        "/".join(profile["subclass"].values()),
        levels,
        [profile["pact"]["rank"], profile["pact"]["count"]],
    ]


def extract(args):
    root, out, i, n = args
    with patch.object(old, "stock", wellness):
        records = old.part(int(i), int(n))
    if not int(i):
        for r in json.loads((Path(root) / "openings.json").read_bytes()):
            if r["level"] == 13 and r["role"] == "build":
                body = old.card(Path(root) / "cards", r["key"], 13, r["variant"])
                require(digest(body) == r["source"], "manuscript changed")
                records[r["source"]] = named(body)
    (Path(out) / f"{i}.json").write_text(json.dumps(list(records.items())), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        extract(sys.argv[2:])
    else:
        dispatch("relay_hands", sys.argv[1:-1], int(sys.argv[-1]))
