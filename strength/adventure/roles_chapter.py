"""Independent, rotating L28 tests. Hold the entry condition fixed, without assigning a rating."""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from . import roles_exit as route
from . import roles_trials as day
from .chain_catalog import require
from .landro_return import Stream
from .relay_profile import catalogue
from .relay_trials import SIGNATURE, load, teams
from .roles_engine import PLANS, Room
from .roles_loadout import choose
from .station_trials import dispatch

BINARY = (
    "trigger",
    "collected",
    "rodOut",
    "allOut",
    "rescuePending",
    "backOnFeet",
    "interrupted",
    "mouth",
    "lostFly",
    "fly",
    "dispel",
)
TOTALS = (
    "guardDown",
    "raisedDuringAid",
    "blast",
    "blastDown",
    "slots",
    "outside",
    "jumps",
    "dodge",
    "deflect",
    "touched",
    "shield",
    "turns",
)


def work(args):
    *folders, health, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    cards = load(folders, SIGNATURE)
    options = teams.choices(cards)
    cost = catalogue(health, cards)
    subjects = day.pick(cards, "compare")
    maps, _ = route.maps()
    table = defaultdict(Counter)
    for seed, order, trio in list(day.independent())[i::n]:
        slot = order.index(0)
        rng = Stream(seed)
        team = [rng.hand(options[trio[k - 1]], j) if k else None for j, k in enumerate(order)]
        forms = [""] * 4
        for identity, hands in subjects:
            team[slot] = rng.hand(hands, slot)
            forms[slot] = choose(identity[0], team[slot])
            for mode, paths in maps.items():
                for tag, plan in PLANS.items():
                    try:
                        e = Room(team, forms, cost, mode, seed, paths, plan)
                        row = e.play()
                    except Exception as ex:
                        raise ValueError((seed, identity, tag, mode)) from ex
                    total = table[identity, tag, mode, seed // 10000]
                    total["n"] += 1
                    total["bits"] |= 1 << (seed % 10000)
                    for key in BINARY:
                        require(row[key] in (0, 1), "duplicate")
                        total[key] |= row[key] << (seed % 10000)
                    for key in TOTALS:
                        total[key] += row[key]
                    total["everDown"] += int(bool(row["guardDown"]))
                    total["ownDown"] += int(not e.party[slot].hp)
                    for k, v in row.items():
                        if isinstance(k, tuple) and k[1] == slot:
                            total["use/" + k[2]] += v
    data = [[i, [[k, dict(v)] for k, v in sorted(table.items())]]]
    (out / f"{i}.json").write_text(json.dumps(data, separators=(",", ":")), encoding="utf8")


def readout(data):
    result = defaultdict(Counter)
    for _, rows in data:
        for (key, tag, m, b), r in rows:
            q = result[tuple(key), tag, m, b]
            require(r["n"] == r["bits"].bit_count() and not (r["bits"] & q["bits"]), "unpaired encounter")
            for k, x in r.items():
                if k in (*BINARY, "bits"):
                    q[k] |= x
                else:
                    q[k] += x
    for r in result.values():
        require(r["bits"] == (1 << 286) - 1 and r["n"] == 286, "incomplete rotation")
        for k in BINARY:
            require(not (r[k] & ~r["bits"]), "missing pair")
        for x, y in zip(
            ("allOut", "rodOut", "collected", "rescuePending"),
            ("rodOut", "collected", "trigger", "trigger"),
            strict=True,
        ):
            require(not (r[x] & ~r[y]), "unsupported claim")
        require(
            not (r["allOut"] & r["rescuePending"])
            and r["everDown"] == r["rescuePending"].bit_count() + r["backOnFeet"].bit_count(),
            "open rescue",
        )
    return [[*k, dict(sorted(v.items()))] for k, v in sorted(result.items())]


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("roles_chapter", sys.argv[1:-1], int(sys.argv[-1]))
        dest = Path(sys.argv[-2])
        data = readout(json.loads((dest / "sums.json").read_bytes()))
        (dest / "chapter.json").write_text(json.dumps(data, separators=(",", ":")), encoding="utf8")
