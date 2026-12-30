"""Read-only rejection tests for real survivors and a second kennel visit."""

import gzip
import json
import sys
from copy import deepcopy
from pathlib import Path

from town_check import base, replay, require, roster, rows


def check(where):
    actors = roster()
    rejected = []

    def get(j, i, label):
        r = rows(base, "road-2", j)["rows"][i]
        old = rows(base, "intake-2", j)[i]
        v = next(
            x
            for x in json.loads(gzip.decompress((where / f"{j}.gz").read_bytes()))
            if x["mode"] == label and x["key"][1] == i
        )

        def test(item):
            return replay(r, i, old, actors, item, [])

        test(v)
        return v, test

    def fail(case, edit, reason):
        v, test = case
        a = deepcopy(v)
        edit(a)
        require(v != a, "failed to change receipt")
        try:
            test(a)
        except ValueError as e:
            require(reason in str(e), f"wanted {reason}, got {e}")
            rejected.append(reason)
        else:
            raise AssertionError(reason)
        test(v)

    case = get(560, 5, "mixed")
    fail(case, lambda v: v["trail"].update(lootCp=4000), "borrowed facts")
    fail(case, lambda v: v["band"]["crew"].pop(), "incorrect road report")
    fail(case, lambda v: v["band"].update(by="road-goblin-4"), "incorrect road report")
    fail(case, lambda v: v["band"].update(reported=1), "incorrect road report")
    fail(case, lambda v: v["trail"]["town"].update(credit=9999), "invented money")
    fail(
        case,
        lambda v: v["trail"]["town"]["purchases"][0].update(cp=1),
        "invalid merchant",
    )
    fail(
        case,
        lambda v: v["trail"]["town"]["purchases"][0].update(shop="linene"),
        "invalid merchant",
    )
    fail(
        case,
        lambda v: v["trail"]["town"]["purchases"][0].update(received=100),
        "uncollected order",
    )
    fail(case, lambda v: v["trail"]["town"].update(loan=0), "unfunded loan")
    fail(
        case,
        lambda v: v["trail"]["town"]["entries"][0].update(mass=0),
        "restored stolen item",
    )
    fail(case, lambda v: v["outcome"]["home"].update(cargo=True), "unearned delivery")
    fail(
        case,
        lambda v: v["outcome"]["home"]["carry"][0].__setitem__(1, 0),
        "incorrect load",
    )
    repeat = get(463, 1, "bulky")
    fail(repeat, lambda v: v.pop("wolves"), "wrong kennel trigger")
    fail(repeat, lambda v: v["wolves"].update(visit=1), "different visit")
    print(len(rejected), "rejected")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
