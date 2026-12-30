"""Faults in disposable receipts, no new opportunity for a player."""

import gzip
import json
import sys
from copy import deepcopy
from pathlib import Path

from retry_check import evaluate
from shaft_check import outcome
from support_check import read

from strength.adventure.chain_catalog import require


def test(base, root, extra):
    rejected = []
    group = read(root / "shaft-visits.json")["witnesses"]

    def fail(record, fn, mutate, text):
        fn(record)
        damaged = deepcopy(record)
        mutate(damaged)
        require(damaged != record, "unchanged specimen")
        try:
            fn(damaged)
        except ValueError as e:
            require(text in str(e), (text, str(e)))
            rejected.append(text)
        else:
            raise AssertionError(text)
        fn(record)

    def reject(witness, modify, text):
        a = group[witness]
        fail(a["trace"], lambda v: outcome(a["key"], a["slot"], v), modify, text)

    reject("helper", lambda v: v["post"][8].update(food=0), "return costs")
    reject("helper", lambda v: v["post"][10][2].__setitem__(5, 1), "free crossing")
    reject("helper", lambda v: v["post"][10].pop(-3), "owner")
    reject("helper", lambda v: v["post"].__setitem__(3, 2), "uninvolved helper")
    reject("touch", lambda v: v["extra"][0].__setitem__(1, 2), "unpaid aid")
    reject("touch", lambda v: v["actions"][0].__setitem__(2, 0), "not this patient")
    reject(
        "touch",
        lambda v: v["post"][12][1][7].__setitem__(0, v["post"][11][1][7][0]),
        "slot ledger",
    )
    reject("touch", lambda v: v["post"][9].__setitem__(4, 0), "unmatched return")
    reject(
        "upperOutside",
        lambda v: v.update(post=group["helper"]["trace"]["post"]),
        "unearned retry",
    )
    reject("upperDead", lambda v: v["mask"].__setitem__(0, 1), "contradictory exit")

    def get(source):
        return json.loads(gzip.decompress((source / "44.gz").read_bytes()))[-1]

    parent = get(base)
    i = next(
        i
        for i, row in enumerate(parent)
        if row[0][0] == "Cleric/Life Domain/XPHB"
        and row[0][1] == 0
        and row[0][3] == "alternating"
    )
    key = parent[i][0]
    data = get(extra)[i][-1]

    def check(v):
        return evaluate(key, 2, v, parent[i][-1])

    fail(data, check, lambda v: v["cases"].pop(), "die coverage")
    fail(
        data,
        check,
        lambda v: v["cases"][0]["attempts"][0].__setitem__(4, 14),
        "missing face",
    )
    fail(
        data,
        check,
        lambda v: v["cases"][0]["attempts"][0][9][3][1][7].__setitem__(
            2, v["initial"][3][1][7][2]
        ),
        "wrong slot",
    )
    fail(
        data,
        check,
        lambda v: v["cases"][-1]["attempts"][0].__setitem__(8, 0),
        "invalid exit",
    )
    fail(data, check, lambda v: v["recovered"].__setitem__(4, 5), "unverified patient")
    fail(
        data,
        check,
        lambda v: v["cases"][0]["opening"][3][2].__setitem__(0, 1),
        "borrowed recovery",
    )
    print(len(rejected), "rejected")


if __name__ == "__main__":
    test(*(Path(x) for x in sys.argv[1:]))
