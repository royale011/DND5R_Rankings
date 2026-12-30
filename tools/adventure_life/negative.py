"""Reject locally perturbed in-memory copies. Never write a bad receipt."""

import json
from copy import deepcopy

from check_contact import audit_post, read

from strength.adventure.chain_catalog import require


def source(j, n):
    return (
        read("road-2", j)["rows"][n],
        read("to-entrance-3", j)[n],
        read("scouting-2", j)[n],
        read("shots-2", j)[n]["result"],
    )


def bad(original, edit):
    parts = deepcopy(original)
    edit(parts[-1])
    try:
        audit_post(*parts)
    except ValueError:
        return
    raise AssertionError("fault was accepted")


def set_field(i, v):
    return lambda shot: shot["bills"][0].__setitem__(i, v)


def alter_id(i, value):
    def mix(shot):
        bill = shot["bills"][0]
        parts = json.loads(bill[8])
        parts[i] = value
        bill[8] = json.dumps(parts)

    return mix


def run():
    row = source(209, 1)
    audit_post(*row)
    bill = row[-1]["bills"][0]
    require(
        bill[1:6] == ["seat2", "seat1", "Cure Wounds", "slot", 1], "changed opening"
    )

    def no_pay(shot):
        shot["bills"].clear()
        shot["after"][2][6][0] = 2

    def move_again(shot):
        event = next(x for x in shot["logs"] if x[2] == "vacate")
        event[3][2]["paid"] += 5

    def skip_die(shot):
        event = next(x for x in shot["logs"] if x[2] == "healed")
        event[3][3] += 1

    cases = [
        no_pay,
        move_again,
        skip_die,
        alter_id(0, "seat1"),
        alter_id(1, "stale"),
        alter_id(2, "unowned"),
        set_field(0, bill[0] + 6),
        set_field(1, "seat0"),
        set_field(2, "seat3"),
        set_field(3, "Healing Word"),
        set_field(5, 2),
        set_field(7, [0] * 5),
        set_field(9, "bonus"),
    ]
    for edit in cases:
        bad(row, edit)
    for n in range(8):
        cast = source(159, n)
        shots = cast[-1].get("logs", [])
        if not any(
            entry[2] == "attack" and entry[3][3] == [11, 20] and entry[3][4] == 15
            for entry in shots
        ):
            continue
        audit_post(*cast)

        def move_reaction(r, arrival=cast[0]["arrival"]):
            item = next(x for x in r["bills"] if x[3] == "Shield")
            item[0] = r["at"] - 1 + arrival

        bad(cast, move_reaction)
        print(len(cases) + 1, "refused; original records accepted")
        return
    raise AssertionError("lost shield example")


if __name__ == "__main__":
    run()
