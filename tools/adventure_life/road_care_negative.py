"""Regression cases from the same fixed road before any cave result is read."""

import sys
from copy import deepcopy
from pathlib import Path

from strength.adventure.chain_catalog import require

from road_care_check import pack, signed, visit


def verify(path):
    tested = []

    def bad(original, mutate, reason, check):
        check(original)
        copy = deepcopy(original)
        mutate(copy)
        require(copy != original, "unchanged challenge")
        try:
            check(copy)
        except ValueError as e:
            require(reason in str(e), str(e))
            tested.append(reason)
        else:
            raise ValueError("unexpected acceptance: " + reason)
        check(original)

    def trial(v):
        return visit(v, "next")

    def report(v):
        return next(t for t in v["tape"] if t[3] == "combat-first-aid")

    def option(v):
        return next(t for t in v["aidLog"] if t["chosen"] is not None)

    def die(v):
        return next(t for t in v["rolls"] if t[9] == "road-first-aid")

    def move(v):
        return next(t for t in v["tape"] if t[:4] == [3, 14415, "seat0", "move"])

    z = pack(path / "next", "road-2", 0)["rows"][0]
    require(
        trial(z)["anotherPaid"] == 1 and trial(z)["onHeroNext"] == 1, "wrong opening"
    )
    for mutate, why in [
        (lambda x: option(x).update(readyBeforeFoe=False), "wrong timing"),
        (lambda x: option(x).update(at=0), "wrong check"),
        (
            lambda x: option(x).update(next=[3, 14415, True, 8]),
            "unverified opportunity",
        ),
        (lambda x: option(x).update(opponents=[]), "wrong check"),
        (lambda x: option(x)["plans"][0].update(cost=25), "unpaid travel"),
        (lambda x: report(x)[4].__setitem__(6, 0), "invalid patient"),
        (lambda x: report(x)[4].__setitem__(5, False), "wrong check"),
        (lambda x: report(x)[4].__setitem__(1, [60, 0, 0]), "remote aid"),
        (lambda x: die(x).__setitem__(5, 20), "invalid die"),
        (lambda x: move(x)[4].__setitem__(1, 0), "unpaid travel"),
        (
            lambda x: x["bills"].append(
                [14415, "seat0", "seat3", "Cure Wounds", "slot", 1, [], [], "", "main"]
            ),
            "double action",
        ),
        (lambda x: option(x).update(mod=5), "wrong check"),
        (lambda x: x["tape"].remove(report(x)), "incomplete treatment"),
    ]:
        bad(z, mutate, why, trial)
    failed = pack(path / "next", "road-2", 192)["rows"][0]
    bad(
        failed,
        lambda x: option(x).update(next=[2, 14412, True, 1]),
        "failed action yielded recovery",
        trial,
    )
    nearby = pack(path / "nearby", "road-2", 6)["rows"][0]

    def erase_hit(v):
        o = next(t for t in v["aidLog"] if t.get("hitAgain"))
        del o["hitAgain"]

    bad(nearby, erase_hit, "lost second blow", lambda x: visit(x, "nearby"))
    payment = pack(path / "next", "intake-2", 0)[0]
    end = pack(path / "next", "crossing-2", 0)[0]
    bad(
        payment,
        lambda x: x["actual"].update(signatures=2),
        "earlier delivery",
        lambda x: signed(z, x, end),
    )
    print(len(tested), "rejected")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
