"""Mutate isolated witness copies. Never create extra live actions."""

import sys
from copy import deepcopy
from pathlib import Path

from pack_check import witness
from pack_evidence import joined
from post_verify import base, require, roster, rows, target


def run(folder):
    actors = roster()

    def get(j, i, tag):
        v = next(t for t in rows(folder / tag, "ranged", j) if t["key"][1] == i)
        args = (
            rows(base, "road-2", j)["rows"][i],
            i,
            rows(target / "expiry", "ranged", j)[i],
            rows(base, "to-entrance-3", j)[i],
            rows(base, "scouting-2", j)[i],
            rows(target / "travel", "ranged", j)[i],
        )
        return v, lambda x: witness(*args, x, actors, rows(base, "intake-2", j)[i])

    tested = []

    def fail(case, change, reason):
        old, fn = case
        fn(old)
        bad = deepcopy(old)
        change(bad)
        require(bad != old, "unchanged witness")
        try:
            fn(bad)
        except ValueError as e:
            require(reason in str(e), f"{reason} wanted, got {e}")
            tested.append(reason)
        else:
            raise RuntimeError("bad record accepted: " + reason)
        fn(old)

    # The source movement ledger is verified before any later clock.
    x = get(490, 1, "throughstandNew")
    fail(x, lambda t: t["pack"]["initiative"].update(face=0), "wrong animal initiative")
    fail(x, lambda t: t["pack"]["fight"].update(at=0), "evidence")
    fail(
        x,
        lambda t: t["reinforcements"]["band"].update(index=99),
        "wrong reserve initiative",
    )
    fail(x, lambda t: t["reinforcements"]["diverted"].pop(), "wrong reinforcement")
    fail(
        x,
        lambda t: t["reinforcements"]["marches"][0].update(spent=300),
        "movement budget",
    )
    fail(x, lambda t: t["reinforcements"]["observed"].clear(), "witness mismatch")
    fail(x, lambda t: t["reinforcements"]["joined"].pop(), "double assignment")
    fail(x, lambda t: t["beyond"]["missing"].update(chief=[]), "double duty")
    fail(x, lambda t: t["beyond"]["missing"].update(pools=[]), "double duty")
    fail(
        x,
        lambda t: t["beyond"]["result"]["home"]["guide"].update(bound=True),
        "false endpoint",
    )
    fail(x, lambda t: t["beyond"]["result"]["home"].update(cargo=False), "new bargain")
    y = get(505, 1, "throughstandNew")
    fail(y, lambda t: t["meeting"]["wagon"].update(signatures=2), "unsigned")
    fail(y, lambda t: t["meeting"]["wagon"].update(arrival=0), "after closing")
    z = get(505, 1, "throughhandleNew")
    fail(z, lambda t: t["pack"]["attempt"].update(passed=True), "evidence")
    fail(z, lambda t: t["meeting"].update(priorReceipt=123), "wrong initial receipt")
    stage = {"west": {"stop": "no-complete-departure"}}
    prior = rows(target / "return-one", "ranged", 505)[1]

    def validate(p):
        return joined(p[0], p[1], p[2], None)

    bad = ([stage, prior, y[0]["meeting"]], validate)
    fail(bad, lambda t: t[0].update(home={}), "prior terminal overlap")
    fail(bad, lambda t: t[1].update(wagon={"confirmed": True}), "changed outside input")
    print(len(tested), "rejected")


if __name__ == "__main__":
    run(Path(sys.argv[1]))
