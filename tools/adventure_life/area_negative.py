"""Reject a wrong centre, a leaked victim or a second damage roll on live copies only."""

import gzip
import json
import os
from copy import deepcopy
from pathlib import Path

from acid_check import check_road, read8
from area_legs import pre_cut
from post_verify import roster

from strength.adventure.chain_catalog import require


def test():
    work = Path(os.environ["LC"])
    obj = read8(work / "road-2", 0)[0]

    def event(record):
        return next(v for v in record["tape"] if v[3] == "area")[4]

    def zone(record):
        return event(record)[0]

    def throws(record):
        return next(q for q in record["rolls"] if q[9] == "Acid Splash")

    def funds(record):
        return next(q for q in record["bills"] if q[3] == "Acid Splash")

    errors = []

    def refuse(basis, fn, change, reason):
        fn(basis)
        copy = deepcopy(basis)
        change(copy)
        try:
            fn(copy)
        except ValueError as exc:
            require(reason in str(exc), f"{exc}, expected {reason}")
            errors.append(reason)
        else:
            raise AssertionError("accepted " + reason)

    require(len(zone(obj)["targets"]) == 2, "lost clustered target")

    def fault(change, reason):
        refuse(obj, check_road, change, reason)

    fault(lambda v: zone(v)["aim"].__setitem__(0, 2), "intersection")
    fault(lambda v: zone(v)["footprint"].pop(), "footprint")
    fault(lambda v: zone(v)["targets"].pop(), "wrong targets")
    fault(lambda v: zone(v).update(unit=1), "wrong frame")
    fault(lambda v: zone(v).update(range=5), "outside spell range")
    fault(
        lambda v: zone(v)["avoid"].append(["hostage", zone(v)["footprint"][0]]),
        "unaccounted ally",
    )
    fault(lambda v: zone(v)["avoid"].pop(), "occupants")
    fault(lambda v: zone(v).update(count=70), "missed safe alternative")
    fault(lambda v: v["rolls"].append(throws(v)), "incorrect effect roll")
    fault(lambda v: event(v).__setitem__(1, 7), "not one damage pool")
    fault(lambda v: v["bills"].remove(funds(v)), "missing or repeated area")
    fault(lambda v: v["bills"].append(funds(v)), "missing or repeated area")
    entry = json.loads(gzip.decompress((work / "to-entrance-3/369.gz").read_bytes()))[5]
    raw = read8(work / "road-2", 369)[5]
    actors = roster()

    def validate(t):
        pre_cut(raw, t, actors)

    def warn(t):
        return next(z for z in t["memo"] if z[1] == "before-cut")

    refuse(
        entry,
        validate,
        lambda q: warn(q).__setitem__(0, warn(q)[0] + 6),
        "payment after cut",
    )
    refuse(entry, validate, lambda q: q["cost"].clear(), "omitted slot")
    refuse(
        entry, validate, lambda q: warn(q)[2][4].__setitem__(0, 8), "unknown healing"
    )
    refuse(
        entry, validate, lambda q: warn(q)[2].__setitem__(0, "seat1"), "borrowed spell"
    )
    check_road(obj)
    validate(entry)
    print(len(errors), errors)


if __name__ == "__main__":
    test()
