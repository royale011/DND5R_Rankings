"""A fixed, public level-12 audience. No new characters or rolls."""

import json
import sys
from fractions import Fraction as F
from itertools import product
from math import prod
from pathlib import Path
from time import perf_counter_ns as tick

from strength.adventure import current_openings, opening_checks
from strength.adventure import nightsea_terms as sea
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode

LIFE = "Cleric/Life Domain/XPHB"
SEATS = ("Ref", "Cleric", LIFE, "Artificer")


def actor(c):
    n = c["levels"].get("Artificer", 0)
    return sea.profile(c), n, max(1, c["stat"][3]) if n else 0


def prepare(folder, out):
    start = tick()
    pins = []
    hands = {}
    for id_, role, lv, variant, group in current_openings.records(folder, 12):
        pins.append(digest([id_, role, lv, variant, group]))
        if variant or id_ not in {
            *SEATS,
            *{k for t in opening_checks.TEAMS for k in t},
        }:
            continue
        hands[id_] = opening_checks.distribution(group, actor)
    require(
        digest(pins) == sea.LEVEL and len(pins) == 548 and len(hands) == 15,
        "wrong hand",
    )
    ready = tick()
    table = []
    for subject, trio in product(SEATS, opening_checks.TEAMS):
        cells = []
        for party in product(*(hands[name].items() for name in (subject, *trio))):
            weight = prod(x[1] for x in party)
            cells.append([[k[0] for k in party], weight.numerator, weight.denominator])
        require(sum(F(n, d) for _, n, d in cells) == 1, "profile mass")
        table.append([subject, trio, cells])
    payload = dict(eligible=False, basis=sea.LEVEL, rows=table)
    with out.open("xb") as f:
        f.write(encode(payload))
    require(digest(json.loads(out.read_bytes())) == digest(payload), "readback")
    print(
        len(hands),
        len(table),
        sum(len(c[2]) for c in table),
        digest(payload),
        ready - start,
        tick() - ready,
    )


if __name__ == "__main__":
    prepare(*(Path(s) for s in sys.argv[1:]))
