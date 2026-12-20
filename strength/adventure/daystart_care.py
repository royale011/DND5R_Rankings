"""Bound the first aid alternative after a real, paid Divination, not an extra win."""

from fractions import Fraction as F
from functools import cache

from .chain_catalog import require
from .cordon_grants import roll

# Physician order for the protected interval. Only if the actors can step
# adjacent, behind the same wall. No kit or access to another living caster.
MODS = (("wizard", 1), ("warlock", 1), ("rogue", 2))


@cache
def exact(bad, good, n):
    """Next cycle starts with Aid and ends with the patient's own save."""
    if bad >= 3:
        return (F(), F(), F(1))
    if good >= 3:
        return (F(1), F(), F())
    miss = F(1)
    for _, mod in MODS[:n]:
        miss *= F(9 - mod, 20)
    result = [1 - miss, miss / 20, F()]
    for count, x, y in ((1, 2, 0), (8, 1, 0), (10, 0, 1)):
        for i, v in enumerate(exact(bad + x, good + y, n)):
            result[i] += miss * F(count, 20) * v
    require(sum(result) == 1, "lost patient")
    return tuple(result)


def replay(b, n):
    p = b["prefix"]
    q = b["q"]
    group = p["end"]["team"]
    require(
        p["reason"] == "no-copy"
        and q["who"] == "Ref"
        and group[0][7][8] == 0
        and all(group[j][2] > 0 for j in (0, 2, 3))
        and not any(group[1][2:5])
        and n in (1, 3),
        "unsafe aid",
    )
    bad, good = group[1][5:7]
    first = exact(bad, good, n)
    elapsed = 0
    events = []
    while bad < 3 and good < 3:
        elapsed += 6
        for helper, mod in MODS[:n]:
            v = roll(q["seed"], 20, "room-aid", elapsed, helper)
            events.append(helper + str(v))
            if v + mod >= 10:
                good = 3
                break
        if good >= 3:
            break
        v = roll(q["seed"], 20, "room-aid", elapsed, "save")
        events.append("save" + str(v))
        if v == 20:
            break
        if v >= 10:
            good += 1
        else:
            bad += 1 + (v == 1)
    result = "stable" if good >= 3 else "died" if bad >= 3 else "awake"
    require(p["at"] + elapsed < p["response"]["until"], "wall expired before first aid")
    return {
        "seed": q["seed"],
        "grid": q["grid"],
        "helpers": n,
        "bad": group[1][5],
        "good": group[1][6],
        "stableChance": str(first[0]),
        "awakeChance": str(first[1]),
        "deathChance": str(first[2]),
        "result": result,
        "elapsed": elapsed,
        "events": " ".join(events),
        "earliestWake": elapsed + (3600 if result == "stable" else 0) if result != "died" else None,
        "protected": p["response"]["until"] - p["at"],
    }
