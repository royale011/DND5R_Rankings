"""Reopen the exact terminal edge. Never borrow a success from another seed."""

from . import museum_attic as attic
from . import museum_credit as credit
from . import museum_outfit as kit
from . import night_driver as pilot
from . import night_edition as ed
from . import night_second as second
from . import ruling_seat as seat
from .chain_catalog import require
from .validation import digest


def request(q, n, cards, alt, v, **opts):
    require(v["stop"] == "street" and v["hasEgg"], "no receipt path")
    prep = kit.prepare(q, n, cards, "class", False)
    require(prep["status"] == "open", "exit not ready")
    path = [[7506, "launch", "gallery"], [7506, "take", "gallery"]]
    course = second.prior.path(False, False)
    prev = 0
    for t, z, *a in v["events"]:
        if z != "move" or type(a[0]) is not int:
            continue
        start, end, budget, used, destination = a
        require(
            start == prev
            and start <= end
            and 0 <= used <= budget
            and course[end - 1].to == destination,
            "movement hole",
        )
        for j in range(start, end):
            item = course[j]
            if item.part in attic.PLACES and course[j - 1].part != item.part:
                path.append([t, "step", attic.PLACES[item.part]])
        prev = end
    require(prev == len(course), "not outside")
    path.append([v["at"], "release", "street"])
    e = dict(
        prep=prep, bird=False, path=path, trace=digest(v), stop="street", cut=v["at"]
    )
    return pilot.request(
        q | dict(repeat=n, method="retry", alternate=alt, stock="class", expedition=e),
        cards,
        tape=v,
        **opts,
    )


def requests(cards):
    old = pilot.delivered()
    for alt in (False, True):
        for base in seat.candidates():
            for n in range(seat.batch.RUNS):
                if ("Ref", False, base["seed"], n, alt) in old:
                    continue
                v = second.trial(base, n, cards, alt, climbs=64)
                require(v["stop"] != "needs-climb", "cap reached")
                if v["stop"] != "street":
                    continue
                for person in ("Ref", "Wizard"):
                    q = base | dict(subject=person)
                    req = request(q, n, cards, alt, v)
                    yield req
                    if req["expedition"]["night"]["response"] == "contested":
                        yield request(q, n, cards, alt, v, commit="surrender")


def run(root, workers):
    credit.execute(
        root,
        workers,
        ed.build(root, False),
        "retry",
        ed.driver(False),
        list(requests(kit.profiles(root))),
    )
