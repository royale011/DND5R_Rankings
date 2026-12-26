"""Separate a disputed entry condition from its potential downstream consequences."""

from . import ruling_flight as air
from .chain_catalog import require
from .museum_floor import die


def check(seed, n, attempt):
    # Owl (XMM) Strength 3, no Athletics proficiency. No trained PC's bonus.
    return die(seed, n, "owl/vent/access/" + str(attempt)) - 4 >= 10


def first(seed, n, plan, alt):
    shot = air.contest(seed, n, plan, alt)
    if shot["stop"] in ("dropped-in-V13", "held-in-V13"):
        return "before"
    if check(seed, n, 1):
        return "took"
    # Pressure control only. On failure, pause on the hall's near lip
    # until the next turn. The book specifies neither this cost nor a fall.
    spent = {e[2] for e in shot["events"] if e[1] == "spear" and e[2] == "west"}
    for guard in ("west", "east"):
        if guard in spent:
            continue
        # West can see the near lip. East can approach from (6,5) to
        # (3,5) on its own turn, drawing a stowed spear for the attack.
        source = (1, 4, 0) if guard == "west" else (3, 5, 0)
        distance = air.grid.span(source, (1, 6, 2), alt)
        require(5 < distance <= 20, "unavailable shot")
        if die(seed, n, "spear/" + guard + "/0") + 3 >= (14 if plan.protection else 11):
            return "dropped"
    return "retry" if check(seed, n, 2) else "still"


def challenge(results, modes, repeats, names):
    for seed in sorted({k[2] for k in results}):
        for mode in modes:
            for name in names:
                row = dict(
                    seed=seed,
                    mode=mode,
                    plan=name,
                    n=repeats,
                    before=0,
                    took=0,
                    dropped=0,
                    retry=0,
                    still=0,
                    receipts=0,
                    strictUnchanged=0,
                    refUnchanged=0,
                )
                for n in range(repeats):
                    tag = first(seed, n, air.PLANS[name], mode == "alternating")
                    row[tag] += 1
                    delivered = results["Rogue", mode, seed, n, name]
                    row["receipts"] += int(delivered)
                    if tag == "took":
                        row["strictUnchanged"] += int(delivered)
                        row["refUnchanged"] += int(results["Ref", mode, seed, n, name])
                yield row
