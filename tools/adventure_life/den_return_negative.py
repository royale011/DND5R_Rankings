"""Replay the real recipients first. Change a copy only, never the recorded run."""

import gzip
import json
from copy import deepcopy

from den_delivery import account
from den_pools_check import observe
from den_stair_check import check
from west_check import home, packet, require, source


def one(tag, j, i):
    return packet(home, tag, "ranged", j)[i]


def raw(j, i):
    return json.loads(gzip.decompress((source / "road-2" / f"{j}.gz").read_bytes()))[
        "rows"
    ][i]


def inspect(j, i, tag):
    x = raw(j, i)

    def stage(copy):
        if tag == "pools-standard":
            return observe(x, one("leave-den", j, i), copy)
        if tag in ("stairSecure", "stairLater"):
            return check(
                x,
                one("pools-late" if tag == "stairLater" else "pools-standard", j, i),
                copy,
                tag == "stairLater",
            )
        return account(
            x,
            one("stairSecure", j, i),
            one("den-ready", j, i),
            one("terms-after", j, i),
            one("leave-den", j, i),
            copy,
        )

    return stage, one(tag, j, i)


def action(v, kind):
    return next(t for t in v["action"]["events"] if t[3] == kind)


def leg(v, kind):
    return next(t for t in v["events"] if t["name"] == kind)


def run():
    rejected = []

    def reject(case, modify, why):
        fn, original = case
        fn(original)
        copy = deepcopy(original)
        modify(copy)
        require(copy != original, "ineffective mutation")
        try:
            fn(copy)
        except ValueError as e:
            require(why in str(e), f"{why!s} expected, got {e!s}")
            rejected.append(why)
        else:
            raise ValueError("missed " + why)

    pool = inspect(7, 0, "pools-standard")
    reject(pool, lambda x: x["fronts"][1].update(feet=0), "invented travel time")
    reject(pool, lambda x: x["scene"]["line"][0].update(hp=33), "free recharge")
    reject(pool, lambda x: action(x, "run").__setitem__(6, 0), "run budget")
    reject(
        pool, lambda x: action(x, "on-stairs")[6].update(due=0), "teleported warning"
    )
    reject(pool, lambda x: action(x, "alert-chief").__setitem__(5, 0), "early warning")
    reject(
        pool, lambda x: x["action"]["relay"].update(reported=None), "incorrect relay"
    )
    after = inspect(558, 2, "pools-standard")

    def stale(v):
        a = next(
            x
            for x in v["action"]["events"]
            if x[:1] == [11] and x[2:4] == ["pool-a", "walk"]
        )
        a[7] -= 10

    reject(after, stale, "movement ledger")
    cave = inspect(7, 0, "stairSecure")
    reject(cave, lambda x: x["scene"].update(foreseen=False), "foreknowledge")
    reject(cave, lambda x: x["scene"]["roster"].pop(), "phantom man")
    reject(cave, lambda x: x["scene"]["roster"][0].update(hp=27), "incompatible chief")
    reject(cave, lambda x: action(x, "grapple").__setitem__(5, 14), "invalid grapple")
    reject(
        cave, lambda x: x["action"]["exit"].update(escaped=True), "unverified chamber"
    )
    reject(cave, lambda x: x["travel"][0].__setitem__(2, 900), "unpaid approach")
    # An old morningstar used to spend one javelin at an inside corner.
    corner = inspect(2, 4, "stairSecure")
    function, row = corner
    function(row)
    require(
        any(
            z[2:4] == ["Klarg", "foe-attack"] and z[6:8] == ["Javelin", 5]
            for z in row["action"]["events"]
        ),
        "lost corner",
    )
    reject(
        corner,
        lambda x: x["action"]["ranks"][0].__setitem__(3, 2),
        "unverified chamber",
    )
    quiet = inspect(328, 1, "stairLater")
    reject(quiet, lambda x: x["scene"].update(foreseen=True), "foreknowledge")
    reject(quiet, lambda x: x["wait"].update(watch=[]), "invented watch")
    reject(quiet, lambda x: x["wait"].update(end=1), "fresh clock")
    reject(quiet, lambda x: x["wait"]["due"][1].__setitem__(3, 2), "early wake")
    back = inspect(570, 0, "escortDirect")
    reject(back, lambda x: leg(x, "slope-dose").update(item="bottle-a"), "wrong holder")
    reject(back, lambda x: leg(x, "slope-dose").update(toHP=77), "false healing")
    reject(back, lambda x: leg(x, "death-save").update(dying=20), "false help")
    reject(back, lambda x: leg(x, "present").update(to="Klarg"), "no presentment")
    reject(back, lambda x: leg(x, "jade").update(gp=0), "wrong payment")
    reject(back, lambda x: leg(x, "home").update(crew=["seat0"]), "early receipt")
    reject(back, lambda x: x["guide"].update(location="H6"), "false endpoint")
    reject(back, lambda x: x["carry"][0].__setitem__(3, 99999), "incorrect load")
    reject(back, lambda x: leg(x, "watch").update(by="seat1"), "no guard")
    reject(back, lambda x: x.update(casualties=[]), "missing companions")
    reject(back, lambda x: leg(x, "long").update(proof=""), "free rest")
    reject(
        inspect(182, 4, "escortDirect"),
        lambda x: leg(x, "relief")["balance"].__setitem__(0, 5),
        "incorrect care",
    )
    print(len(rejected), "rejected")


if __name__ == "__main__":
    run()
