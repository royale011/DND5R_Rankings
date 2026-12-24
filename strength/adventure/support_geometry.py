"""Independent contact and clock checks across the four bound episodes."""

from collections import Counter

from . import grid_policy as grid
from . import support_facts
from . import treasury_lane as shore
from .chain_catalog import require


def coast(mode, _, row):
    shore.approach(mode, row)
    fees = Counter()
    seen = Counter()
    last = 0
    ordinal = 0
    indexes = 0
    holds = False
    check = None
    aid = row.get("gift") and row["gift"]["spent"]
    for t, who, id, verb, channel, to, face, changes in row["receipts"]:
        if who != "rogue":
            continue
        if last != t:
            ordinal = 0
            last = t
        if channel in ("main", "bonus", "free"):
            seen[t, channel] += 1
            require(seen[t, channel] == 1, "duplicate channel")
        if verb == "move":
            idx = shore.NAMES.index(to)
            a, b = shore.PATH[indexes], shore.PATH[idx]
            step = [abs(u - v) for u, v in zip(a, b, strict=True)]
            grid.consistent(
                abs(idx - indexes) == 1 and max(step) == 5, "illegal coastline step"
            )
            diagonal = sum(x > 0 for x in step) > 1
            ordinal += diagonal
            fees[t] += 5 + 5 * int(
                mode == "alternating" and diagonal and ordinal % 2 == 0
            )
            require(
                ["rogue", shore.NAMES[indexes], to, None, None] in changes,
                "wrong guide",
            )
            if holds:
                require(
                    ["B6-gem", shore.NAMES[indexes], to, "rogue", "rogue"] in changes,
                    "abandoned cargo",
                )
            indexes = idx
        if verb == "take" and to == "B6-gem":
            require(
                not holds
                and ["B6-gem", "B6-room", "B6-room", None, "rogue"] in changes,
                "pickup",
            )
            holds = True
        if aid and id == aid["action"]:
            skill = aid["skill"]
            check = id
            require(
                verb == ("unlock" if skill == "Tools" else "hide")
                and aid["die"]
                == support_facts.roll(
                    [
                        "2D/watch/v1",
                        row["seed"],
                        "inspiration/" + skill,
                        aid["attempt"],
                        10,
                    ],
                    10,
                ),
                "wrong support die",
            )
    grid.consistent(
        all(fees[t] == use <= maxCost for t, use, maxCost in row["stats"])
        and set(fees) <= {t[0] for t in row["stats"]},
        "unpaid route",
    )
    require(
        row["guide"] == shore.NAMES[indexes] and (bool(aid) == bool(check)),
        "bonus or arrival mismatch",
    )


def compare_lanes(cases):
    groups = {m: {} for m in grid.MODES}
    for mode, k, r in cases:
        require(k not in groups[mode], "duplicate request")
        groups[mode][k] = r
    return grid.choose(groups, coast)
