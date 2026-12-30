"""Counterexamples affect disposable copies only."""

import sys
from copy import deepcopy
from pathlib import Path

from strength.adventure.chain_catalog import require

from compare_paths import read_policy
from witness import read, rows, verify, view


def audit(base):
    samples = read(base / "cases.json")["examples"]
    lookup = {q["index"] for q in samples.values()}
    older = {j: v for j, case, v in rows("current") if j in lookup}

    def evaluate(q):
        piece = [
            q["role"],
            q["grid"],
            q["profile"],
            q["entrance"],
            q["time"],
            q["decision"],
            q["context"],
            q["actions"],
        ]
        verify(q["opening"], piece, older[q["index"]][q["role"], q["grid"]])

    for q in samples.values():
        evaluate(q)
        # Withhold all later information, and perturb all other arms.
        original = read_policy(q["context"])
        bad = deepcopy(q)
        bad["actions"] = {}
        bad["index"] = -1
        bad["opening"] = None
        require(original == read_policy(bad["context"]), "unsafe observation")
    rejected = []

    def fail(key, change, why):
        original = samples[key]
        altered = deepcopy(original)
        change(altered)
        require(original != altered, "no change")
        try:
            evaluate(altered)
        except ValueError as e:
            require(why in str(e), ("unexpected", why, str(e)))
            rejected.append(why)
        else:
            raise ValueError("accepted " + why)
        evaluate(original)

    win = "2.switch.plus"
    portal = "2.transport.minus"
    fail(
        win,
        lambda q: q["context"].update(reason="transport"),
        "future-dependent action",
    )
    fail(
        win,
        lambda q: q["context"]["route"][2].__setitem__(2, 300),
        "overloaded recipient",
    )
    fail(win, lambda q: q["context"]["route"][1][0].__setitem__(1, 100), "movement")
    fail(win, lambda q: q["context"]["view"][0].__setitem__(0, 0), "unfunded")
    fail(
        win,
        lambda q: q["actions"]["same"][2].__setitem__(1, q["context"]["at"]),
        "unpaid handoff",
    )
    fail(win, lambda q: q["actions"]["key"][2].__setitem__(3, 2), "unpaid handoff")
    fail(win, lambda q: q["actions"]["touch"][2][4].reverse(), "unpaid handoff")
    fail(win, lambda q: q["actions"].pop("fast"), "missing assignment")
    fail(portal, lambda q: q["context"].update(payer=[0, 7]), "wrong reserved slot")
    fail(
        portal,
        lambda q: q["context"]["resources"][0].__setitem__(5, False),
        "ineligible transport",
    )
    fail(portal, lambda q: q["actions"]["fast"][3].pop(1), "unpaid escape")
    fail(portal, lambda q: q["actions"]["fast"][3].pop(), "omitted room spell")
    fail(portal, lambda q: q["actions"]["fast"][5][1].pop(), "omitted room spell")
    fail(
        portal,
        lambda q: q["actions"]["fast"][5][2][0][0].__setitem__(6, 1),
        "wrong balance",
    )
    fail(
        portal,
        lambda q: q["actions"]["fast"][5][2][0].__setitem__(1, 999),
        "terminal slots",
    )
    fail(
        portal, lambda q: q["actions"]["fast"][3][1].__setitem__(3, 9), "unfunded spell"
    )
    fail(
        portal,
        lambda q: q["actions"]["fast"][1].__setitem__(4, 0),
        "lost or double-counted party member",
    )
    # A seventh slot already committed to suppression is not a second ticket.
    special = deepcopy(samples[portal]["context"])
    for t in special["resources"]:
        t[3] = []
    special["resources"][0][2] = [0] * 6 + [1, 0, 0]
    special["resources"][0][3] = ["Dispel Magic", "Teleport"]
    special["payer"] = [0, 7]
    special["teleport"] = []
    special["reason"] = "switch"
    view(special, "square")
    special["teleport"] = [0]
    try:
        view(special, "square")
    except ValueError as exc:
        require("ineligible transport" in str(exc), "wrong rejection")
        rejected.append(str(exc))
    else:
        raise ValueError("promised a spent slot")
    print(len(samples), "unchanged", len(rejected), "rejected")


if __name__ == "__main__":
    audit(Path(sys.argv[1]))
