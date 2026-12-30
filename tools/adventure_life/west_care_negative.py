"""All challenges run against copies with a clean, real positive control first."""

import gzip
import json
from copy import deepcopy

from west_care_check import check_again, check_transport
from west_check import home, packet, require, source


def run():
    hit = []

    def sample(j, i, tag):
        raw = json.loads(gzip.decompress((source / "road-2" / f"{j}.gz").read_bytes()))[
            "rows"
        ][i]
        return raw, *(
            packet(home, what + "-rested", "ranged", j)[i]
            for what in ("torches", "move", tag)
        )

    def witness(case, style):
        raw, old, walk, result = case
        check_transport(old, walk, raw)
        check_again(raw, old, walk, result, style)

    def challenge(case, style, error, mutate):
        witness(case, style)
        mutable = deepcopy(case)
        mutate(*mutable)
        try:
            witness(mutable, style)
        except ValueError as e:
            require(error in str(e), f"{e} instead of {error}")
            hit.append(error)
        else:
            raise ValueError("accepted " + error)

    base = sample(85, 0, "shared")

    def move(error, change):
        challenge(base, "shared", error, lambda r, o, m, v: change(m))

    def act(error, change, pair=base, key="shared"):
        challenge(pair, key, error, lambda r, o, m, v: change(v))

    move("wrong number", lambda m: m["moved"].pop())
    move("incorrect member", lambda m: m["carry"]["entries"][2].update(hand=False))
    move("missing preparation", lambda m: m["carry"]["packaging"][0].__setitem__(3, 0))
    move(
        "drag or rising cost",
        lambda m: next(q for q in m["carry"]["plan"]["costs"] if q["hauling"]).update(
            seconds=6
        ),
    )
    move("false awakening", lambda m: m["wakes"][0].__setitem__(3, m["at"] - 30))
    move("free rest or property", lambda m: m["status"][2].__setitem__(2, 1))
    move("false reunion", lambda m: m.update(reason="survivors-at-cover"))
    act("missing hour", lambda v: v["pause"].update(end=v["pause"]["end"] - 1))
    act("wrong rest starter", lambda v: v["pause"]["payments"][1][3].__setitem__(0, 0))
    act("unknown die", lambda v: v["pause"]["payments"][1][4].__setitem__(0, 9))
    act("extra recovery", lambda v: v["pause"]["payments"][1][5].__setitem__(1, 1))
    act("early light", lambda v: v["relit"].update(**{"from": v["relit"]["from"] - 1}))
    act("return path", lambda v: v["legs"][2].__setitem__(2, 0))
    act("unsettled crossing", lambda v: v["follow"].update(snake=11))
    act("wrong position", lambda v: v["follow"].update(spent=0))
    paid = sample(85, 0, "heal")
    act("missing payment", lambda v: v.update(paid=[]), paid, "heal")
    act("wrong payment", lambda v: v["paid"][0][7].__setitem__(0, 1), paid, "heal")
    act(
        "wrong patient",
        lambda v: v["treatment"][0].update(patient="seat2"),
        paid,
        "heal",
    )
    act(
        "unsupported healing",
        lambda v: v["treatment"][0].update(given=16),
        paid,
        "heal",
    )
    same = sample(522, 1, "shared")
    act(
        "unsupported shared lamp",
        lambda v: v["relit"]["help"].update(donor="seat0"),
        same,
    )
    act(
        "unfunded handover",
        lambda v: v["relit"]["help"]["steps"][2].__setitem__(0, 0),
        same,
    )
    act("empty source", lambda v: v["relit"]["fuel"].__setitem__(2, 8), same)
    for case, style in [(base, "shared"), (paid, "heal"), (same, "shared")]:
        witness(case, style)
    print(len(hit), hit)


if __name__ == "__main__":
    run()
