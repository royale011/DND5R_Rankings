"""Paid roof rigging and travel. A passage is never proof of release."""

from . import museum_outfit as kit
from . import night_grid as g
from .chain_catalog import read, require
from .museum_floor import die

PRICE = read("items.json", "/item/1938/value")


def rope(q, n, cards, prep, launch=7506, *, length=50, count=3, loss=5, catch=True):
    """Stretch from the confirmed catch at the pane, not a loose brick."""
    require(
        launch >= prep["at"] and length > 0 and loss >= 0 and 0 <= count <= 6,
        "purchase",
    )
    budget = prep["resources"]
    cost = PRICE * count
    actor = cards[kit.roster(q)[prep["agent"]]]
    t = prep["at"]
    actions = []
    need = g.cost(g.OUTSIDE, False, False)

    def out(state):
        return dict(
            status=state,
            at=t,
            paid=cost if budget["cash"] >= cost + budget["spent"] else 0,
            balance=budget["cash"]
            - budget["spent"]
            - (cost if budget["cash"] >= cost + budget["spent"] else 0),
            feet=need,
            spans=count,
            length=length,
            allowance=loss,
            actions=actions,
        )

    if budget["cash"] < cost + budget["spent"]:
        return out("unaffordable")
    if not catch or not budget["catch"] or prep["status"] != "open":
        return out("anchor")
    if count * (length - loss) < need:
        return out("short")
    # Each segment is in the case, never also in its former owner's pack.
    # With the pane braced, step onto the roof, unpack, join and secure.
    t += 6
    actions.append([t, "step-out"])
    for section in range(count):
        t += 6
        actions.append([t, "unpack", section])
        j = 0
        while True:
            face = die(q["seed"], n, f"rigging/{section}/{j}")
            j += 1
            t += 6
            actions.append([t, "knot", section, face, actor["sleight"]])
            if face + actor["sleight"] >= 10:
                break
            if t >= launch:
                return out("late")
    t += 6
    actions.append([t, "lay", 30])
    t += 6
    actions.append([t, "lower", 95])
    return out("ready" if t <= launch else "late")


def advance(route, idx, speed, alt):
    """One turn. No saved movement or inherited diagonal parity."""
    feet = 0
    while idx + 1 < len(route):
        a, b = route[idx : idx + 2]
        require(sum(i != j for i, j in zip(a, b, strict=True)) == 1, "non-axial stride")
        step = g.cost((a, b), alt)
        if feet + step > speed:
            break
        idx += 1
        feet += step
    return idx, feet


def descent(start, alt, link="guide"):
    # No Dash required or counted. A second person cannot start before
    # the previous climber reaches ground and moves out of the way.
    i = 0
    while i + 1 < len(g.DESCEND):
        j, cost = advance(g.DESCEND, i, 30, alt)
        start += 6
        yield [start, link, i, j, cost]
        i = j


def threshold(seed, n, role, alt, head=False):
    # Before calling the owl, a wizard can wait inside a private stall
    # (x=5) or step up the stair, depending on a prior measurement.
    require(role == "Wizard", "no reappearance")
    source = (6, 0, 3) if head else g.WC
    distance = g.lane.span(source, g.STAND, alt)
    return dict(source=source, range=distance, inside=distance <= 30, surveyed=True)
