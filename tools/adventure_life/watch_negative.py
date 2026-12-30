"""Check retained examples against independent accounting. Never save a forged event."""

from copy import deepcopy

from again_check import verify as again
from check_contact import audit_post
from meet_check import verify as meet
from post_verify import base, examine, require, roster, rows, target


def selected(j):
    def current(name):
        return rows(target / name, "ranged", j)[0]

    source = rows(base, "road-2", j)["rows"][0]
    road = rows(base, "to-entrance-3", j)[0]
    hand = rows(base, "intake-2", j)[0]
    vision = rows(base, "scouting-2", j)[0]
    return (
        source,
        road,
        hand,
        vision,
        current("expiry"),
        current("travel"),
        current("return-one"),
        current("revisit"),
    )


def rejected(check, good, *faults):
    check(good)
    for fault in faults:
        copy = deepcopy(good)
        fault(copy)
        require(copy != good, "mutation did not run")
        try:
            check(copy)
        except ValueError:
            continue
        raise AssertionError("accepted invalid receipt")
    return len(faults)


def restore_legacy(shot):
    shot["bills"].pop()
    caster = next(x for x in shot["after"] if x[0] == "seat3")
    caster[6][0] += 1


def run():
    sheets = roster()
    count = 0
    r, t, _, s, opening, *_ = selected(272)
    require(
        [z[3] for z in opening["result"]["bills"]] == ["Shield", "Shield"],
        "lost double payment",
    )
    count += rejected(
        lambda q: audit_post(r, t, s, q),
        opening["result"],
        restore_legacy,
        lambda q: q["bills"][1].__setitem__(0, q["bills"][0][0]),
    )
    r, t, _, s, opening, *_ = selected(104)

    def lingering(q):
        last = next(z for z in q["logs"] if z[1] == "watch-b" and z[2] == "attack")
        last[-1][6] = False

    count += rejected(lambda q: audit_post(r, t, s, q), opening["result"], lingering)
    r, t, invoice, s, o, b, m, v = selected(7)
    count += rejected(
        lambda z: examine(r, 0, o, t, s, z, sheets),
        b,
        lambda z: z["order"].reverse(),
        lambda z: z["dice"][0].__setitem__(-1, 0),
        lambda z: z["bill"][0].__setitem__(1, t["driver"]),
        lambda z: z["places"][0][4].__setitem__("paid", 999),
        lambda z: z["final"][0].__setitem__("ammo", 99),
    )

    def event(z, kind):
        return next(t for t in z["steps"] if t[2] == kind)

    count += rejected(
        lambda z: meet(z, r, t, invoice, b),
        m,
        lambda z: event(z, "watch").__setitem__(3, t["driver"]),
        lambda z: event(z, "watch").__setitem__(4, 0),
        lambda z: event(z, "completed").__setitem__(3, t["driver"]),
        lambda z: z.update(status="survivor-reunion"),
        lambda z: z.update(priorReceipt=None),
    )
    count += rejected(
        lambda z: again(r, 0, o, b, m, z, sheets),
        v,
        lambda z: z["watch"]["roster"][0].__setitem__(1, 500),
        lambda z: z["watch"]["actions"][1].__setitem__(-1, 99999),
        lambda z: z["watch"].update(alert=0),
        lambda z: z.update(seed=r["seed"]),
        lambda z: z["next"]["bill"][0].__setitem__(5, 0),
    )
    r, t, invoice, s, o, b, m, v = selected(6)
    require(m["status"] == "returned-cargo", "missing late freight")
    count += rejected(
        lambda z: meet(z, r, t, invoice, b),
        m,
        lambda z: z["wagon"].update(signatures=2),
        lambda z: z["wagon"]["goods"].update(holder="barthen"),
        lambda z: z["wagon"].update(intake=z["wagon"]["intake"] - 3600),
    )
    print("Rejected", count, "alterations. Verified original episodes 6, 7, 104, 272.")


if __name__ == "__main__":
    run()
