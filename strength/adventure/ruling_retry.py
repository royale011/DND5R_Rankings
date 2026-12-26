"""Adverse V13 reading. On first failure stop just short of the opening for a turn."""

from . import museum_credit as credit
from . import museum_outfit as gear
from . import ruling_dc as dc
from . import ruling_flight as air
from . import ruling_seat as seat
from . import ruling_study as study
from .chain_catalog import require
from .museum_floor import die


def signal(order):
    ring = order[order.index("wizard") :] + order[: order.index("wizard")]
    # Earliest own turn to warn once the owl appears and first subsequent
    # own turn at the next post. The flyer is still here for a second turn.
    return (ring * 2).index("aisle", ring.index("west") + 1) < ring.index("owl") + 4


def delay(seed, n, alt, method, continuation=None):
    plan = air.PLANS[method]
    trial = air.contest(seed, n, plan, alt)
    if trial["stop"] in ("held-in-V13", "dropped-in-V13") or dc.check(seed, n, 1):
        return None
    shots = set()
    log = []
    for e in trial["events"]:
        if e[1] == "spear" and e[2] == "west":
            require(not e[8], "lost in gallery")
            shots.add("west")
        elif e[1] in ("move", "spear", "drop"):
            break
        log.append(e)
    t = next(e[0] for e in log if e[1] == "take")
    edges = air.path(True)
    lip = edges[3].to
    pos = lip
    walked = 25 if alt else 20
    log.extend([[t, "move", 0, 4, 60, walked, lip], [t, "athletics", 1, False]])

    def end(stop):
        return dict(
            stop=stop, at=t, events=log, feet=walked, location=pos, order=trial["order"]
        )

    def shot(g, source, point, how):
        require(g not in shots, "spent spear")
        shots.add(g)
        r = die(seed, n, "spear/" + g + "/0")
        distance = air.grid.span(source, point, alt)
        require(5 < distance <= 20, "cannot use normal throw")
        hit = r + 3 >= 14
        log.append([t, "spear", g, source, point, how, distance, [r], hit, 14])
        if hit:
            log.append([t, "drop", point])
        return hit

    for g, source in [("west", (1, 4, 0)), ("east", (3, 5, 0))]:
        if g in shots:
            continue
        if g == "east":
            log.append([t, "advance", g, 15])
        if shot(g, source, lip, "turn"):
            return end("lost-at-lip")
    warned = signal(trial["order"])
    t += 6
    passed = dc.check(seed, n, 2)
    log.append([t, "athletics", 2, passed])
    if not passed and continuation is None:
        return end("second-attempt-pending")
    if not passed:
        require(continuation in ("hold", "press"), "unknown response")
        # A second full turn of warning now suffices for both next-room
        # guards to Ready. Use one physical spear per guard, no fresh dice
        # for an attack postponed to a later turn.
        warned = True
        anchored = False
        attempt = 2
        while not passed:
            # Do not cross an unimplemented world event. No party ever
            # approached that cutoff in the issued seeds.
            require(t + 6 < 16200, "pending pulse")
            attempt += 1
            if continuation == "press":
                if attempt == 3:
                    log.append([t, "west-walk", [(1, 5, 0), (1, 6, 0)], 10])
                if not anchored:
                    roll = die(seed, n, "V13/west/climb/" + str(attempt))
                    anchored = roll + 1 >= 10
                    log.append([t, "west-climb", roll, anchored, 10])
                if anchored:
                    roll = die(seed, n, "V13/west/unarmed/" + str(attempt))
                    log.append([t, "west-strike", roll, 5, roll + 3 >= 14])
                    if roll + 3 >= 14:
                        log.append([t, "drop", pos])
                        return end("lost-at-lip")
            t += 6
            passed = dc.check(seed, n, attempt)
            log.append([t, "athletics", attempt, passed])
    idx = 4
    while idx < len(edges):
        start = idx
        cost = 0
        odd = False
        while idx < len(edges):
            step = edges[idx]
            debit, next_odd = step.debit(pos, odd, alt)
            if cost + debit > 120:
                break
            idx += 1
            pos = step.to
            cost += debit
            walked += debit
            odd = next_odd
            if step.part == "emerge" and warned:
                if shot("aisle", (-1, 3, 0), pos, "ready") or shot(
                    "partner", (-2, 6, 0), pos, "ready"
                ):
                    log.append([t, "move", start, idx, 120, cost, pos])
                    return end("dropped-in-V12")
        require(
            idx > start and (start != 4 or "V15" in {e.part for e in edges[start:idx]}),
            "short dash",
        )
        log.append([t, "move", start, idx, 120, cost, pos])
        t += 6
    return end("street")


def requests(cards, spell):
    for alt in (False, True):
        for q in seat.candidates():
            for n in range(seat.batch.RUNS):
                row = seat.launch(q, n, alt, cards, spell)
                trial = delay(q["seed"], n, alt, row["method"])
                if trial is None:
                    continue
                expected = {
                    "lost-at-lip": "dropped",
                    "second-attempt-pending": "still",
                }.get(trial["stop"], "retry")
                require(
                    expected == dc.first(q["seed"], n, air.PLANS[row["method"]], alt),
                    "unmatched second attempt",
                )
                req = seat.trip.route(
                    q | dict(subject="Wizard"),
                    n,
                    cards,
                    spell,
                    row["method"],
                    alt,
                    "class",
                    trial,
                )
                e = req["expedition"]
                e["study"] = row["expedition"]["study"]
                if trial["stop"] == "lost-at-lip":
                    e["path"].append([trial["at"], "lose", None])
                yield req | dict(delay=expected)


def run(root, workers):
    import json

    rows = list(
        requests(gear.profiles(root), json.loads((root / "wizard.json").read_bytes()))
    )
    credit.execute(root, workers, seat.build(root), "delay", study.driver(), rows)


def extensions(cards, spell):
    for row in requests(cards, spell):
        if row["delay"] != "still":
            continue
        q = next(q for q in seat.candidates() if q["seed"] == row["seed"]) | dict(
            subject="Wizard"
        )
        for response in ("hold", "press"):
            n, alt, method = row["repeat"], row["alternate"], row["method"]
            stop = delay(q["seed"], n, alt, method, response)
            p = seat.trip.route(q, n, cards, spell, method, alt, "class", stop)
            e = p["expedition"]
            old = row["expedition"]
            e["study"] = old["study"]
            if stop["stop"] == "lost-at-lip":
                e["path"].append([stop["at"], "lose", None])
            require(
                old["prep"] == e["prep"]
                and old["path"] == e["path"][: len(old["path"])]
                and old["cut"] <= e["cut"] < 16200,
                "different history",
            )
            yield p | dict(delay=response)


def follow(root, workers):
    import json

    rows = list(
        extensions(gear.profiles(root), json.loads((root / "wizard.json").read_bytes()))
    )
    credit.execute(root, workers, seat.build(root), "again", study.driver(), rows)
