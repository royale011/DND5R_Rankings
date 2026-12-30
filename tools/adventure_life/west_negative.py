"""Challenge the accepted ledger in memory only. A rejected specimen never enters the route."""

import gzip
import json
from copy import deepcopy

from lamp_check import examine
from west_check import arrival, entry, home, packet, require, roll, source, verify
from west_geometry import scene


def exercise():
    j, i, side = 85, 1, "ranged"
    src = json.loads(gzip.decompress((source / "road-2" / f"{j}.gz").read_bytes()))[
        "rows"
    ][i]
    prior = [
        packet(entry, name, side, j)[i]
        for name in ("return-one", "revisit", "symmetric")
    ]
    x = packet(home, "torches-rested", side, j)[i]
    y = packet(home, "rested", side, j)[i]

    def check(row):
        z = {k: v for k, v in row.items() if k not in ("battle", "choosing")}
        arrival(z, src, prior, True)
        verify(src, row, y, True)
        scene(src, row)
        examine(row)

    check(x)
    cases = []

    def reject(reason, edit):
        row = deepcopy(x)
        edit(row)
        try:
            check(row)
        except ValueError as exc:
            require(
                reason in str(exc), "wrong rejection: " + str(exc) + " for " + reason
            )
            cases.append(reason)
        else:
            raise ValueError("accepted: " + reason)

    def log(row, action):
        return next(q for q in row["battle"]["moves"] if q[3] == action)

    def fee(row, i=0):
        return row["battle"]["fees"][i]

    def collision(row):
        b = row["battle"]
        target = next(v for v in b["draws"] if v[2] == "rubble" and v[4] == 0)
        # Both values are numerically valid for their own die size. Reusing
        # the address still has to fail even when the sides differ.
        pair = target[:5] + [20, roll(b["seed"], 20, "west-lane", *target[:5])]
        b["draws"].append(pair)

    reject("changed die", collision)
    reject(
        "wrong hour", lambda a: a["stopover"].update(end=a["stopover"]["end"] - 3600)
    )
    reject(
        "wrong Hit Dice", lambda a: a["stopover"]["payments"][2][5].__setitem__(1, 99)
    )
    reject("empty source", lambda a: a["light"]["fuel"].__setitem__(2, 10))
    reject("wrong debit", lambda a: fee(a).__setitem__(7, fee(a)[6][:]))
    reject("wrong spell", lambda a: fee(a).__setitem__(1, "seat3"))
    reject("missing payment", lambda a: fee(a).__setitem__(2, "seat0"))
    reject("unearned passage", lambda a: log(a, "west").__setitem__(7, 3))
    reject("movement price", lambda a: log(a, "west").__setitem__(6, 0))
    reject("wrong flood timing", lambda a: log(a, "flood").__setitem__(4, 2))
    reject("flood exposure", lambda a: log(a, "flood")[5].pop())
    reject("slope extent", lambda a: log(a, "collapse")[6].append("seat3"))
    reject("collapse mismatch", lambda a: log(a, "collapse").__setitem__(5, 1))
    reject("invalid collapse save", lambda a: log(a, "save").__setitem__(9, 2))
    reject("wrong venom", lambda a: log(a, "bite").__setitem__(12, 0))
    reject("unpaid aid", lambda a: log(a, "recover").__setitem__(4, "Cure Wounds"))
    reject(
        "unobserved water",
        lambda a: a["battle"]["lamp"]["events"][1].__setitem__(2, "seat1"),
    )
    reject(
        "missing magical ownership",
        lambda a: a["battle"]["lamp"]["events"][2][5].__setitem__(0, "unknown"),
    )
    reject("lost light", lambda a: a["battle"]["lamp"].update(holder="seat1"))
    reject("end balance", lambda a: a["battle"]["final"][0]["slots"].__setitem__(0, 2))
    check(x)
    print("Rejected", len(cases), cases)


if __name__ == "__main__":
    exercise()
