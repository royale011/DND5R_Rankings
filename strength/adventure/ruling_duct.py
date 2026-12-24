"""Recheck a particular stop in the three-foot vent. See ruling.md for the vertical projection."""

from fractions import Fraction as F
from functools import lru_cache
from itertools import product

from . import grid_policy as grid
from . import museum_lane as lane
from . import ruling_flight as air
from .chain_catalog import require
from .museum_floor import die

# Coordinates in normal map squares. Listed movement is after sight of
# the bird stealing the egg, never before the triggering appearance.
ORIGINS = {
    "west": (1, 4, 0),
    "east": (6, 5, 0),
    "aisle": (-2, 2, 0),
    "partner": (-2, 6, 0),
}
CLOSE = {"west": [(2, 5, 0), (3, 5, 0)], "east": [(5, 5, 0), (4, 5, 0)]}
RESPONSES = ("still", "move", "yield", "call", "slit", "denied", "alerted")
VENT = lane.VENT


@lru_cache(None)
def surface(point, eye=5):
    """Vertical face of the tiny creature at mid-depth. Exact feet, no ray rounding."""
    x, y, _ = point
    require(abs(x) >= 1, "eye inside wall")
    results = []
    for dx, dy in product((-1, 1), repeat=2):
        a, b = abs(5 * x + F(5 * dx, 2)), 5 * (y - 6) + F(5 * dy, 2)
        fraction = F(5, 2) / a

        def clear(y1, z1):
            y2 = y1 + (b - y1) * fraction
            z2 = z1 + (eye - z1) * fraction
            return abs(y2) < F(3, 2) and 10 < z2 < 13

        center = clear(0, F(23, 2))
        corners = sum(
            clear(F(u * 5, 4), F(23, 2) + F(v * 5, 4))
            for u, v in product((-1, 1), repeat=2)
        )
        cover = (
            None
            if not (center or corners)
            else (5 if corners <= 1 else 2 if corners < 4 else 0)
        )
        results.append((corners, center, cover))
    return max(results, key=lambda r: r[:2])


def spot(name, response, alt):
    here = ORIGINS[name]
    steps = CLOSE.get(name, []) if response != "still" else []
    if response in ("yield", "call", "slit", "alerted") and name == "east":
        # After shooting, west moves back along its own path to make
        # space for the other guard. Never grants either a new turn.
        steps = steps + [(3, 5, 0)]
    feet = 0
    odd = False
    for there in steps:
        cost, odd = lane.next_cost(here, there, odd, alt)
        feet += cost
        here = there
    grid.consistent(feet <= 30, "post unreachable")
    corners, center, ac = surface(here)
    return_step = (
        5 if name == "west" and response in ("yield", "call", "slit", "alerted") else 0
    )
    grid.consistent(feet + return_step <= 30, "cannot clear square")
    return dict(
        after=return_step,
        guard=name,
        course=response,
        mode=grid.MODES[int(alt)],
        feet=feet,
        x=here[0],
        y=here[1],
        clearCorners=corners,
        center=int(center),
        bonus=ac,
        distance=lane.span(here, VENT, alt),
    )


def shoot(seed, n, actor, ac, bonus, dist):
    require(bonus in (0, 2, 5) and 0 < dist <= 60, "no attack")
    faces = [
        die(seed, n, "spear/" + actor + "/" + str(i)) for i in range(1 + int(dist > 20))
    ]
    roll = min(faces)
    return roll == 20 or (roll != 1 and roll + 3 >= ac + bonus)


def inside(seed, n, armor, response, alt):
    require(response in RESPONSES, "unbound guard policy")
    ac = 14 if armor else 11
    if response != "denied":
        for guard in ("west", "east"):
            line = spot(guard, response, alt)
            if line["bonus"] is None:
                continue
            cover = 5 if response == "slit" else line["bonus"]
            if shoot(seed, n, guard, ac, cover, line["distance"]):
                return "in-" + guard
    if response in ("call", "alerted"):
        # West and east have the same turn group. The call is on their
        # own turn. Both V12 watchers only ready if they act next.
        order = air.flight.initiative(seed, n)
        ring = order[order.index("owl") :] + order[: order.index("owl")]
        if response == "alerted" or ring.index("west") < ring.index("aisle"):
            for g, at in [("aisle", (-1, 3, 0)), ("partner", ORIGINS["partner"])]:
                if shoot(seed, n, g, ac, 0, lane.span(at, (-1, 6, 2), alt)):
                    return "out-" + g
    return "past"


def second(alt):
    # If the next turn starts here and Dash is available, the path is
    # clear of both rooms by its end. No inference about the street.
    pos = VENT
    total = 0
    odd = False
    for e in air.path(False)[5:]:
        cost, odd = e.debit(pos, odd, alt)
        total += cost
        pos = e.to
        if e.part == "V15":
            break
    grid.consistent(total == 80 and pos == (6, 0, 2), "cannot clear V12")
    return total


def pilot(seeds, repeats):
    lines = [
        spot(g, response, alt)
        for alt in (False, True)
        for response in ("still", "move", "yield")
        for g in ORIGINS
    ]
    rows = []
    for alt in (False, True):
        entry = air.movement(air.SOUTH, alt)
        cost = entry
        prev = lane.INSIDE
        parity = False
        for e in air.path(False)[:5]:
            debit, parity = e.debit(prev, parity, alt)
            cost += debit
            prev = e.to
        grid.consistent(cost == (60 if alt else 50) and prev == VENT, "entry budget")
        for armor in (False, True):
            for source in seeds:
                for response in RESPONSES:
                    outcomes = [
                        inside(source, n, armor, response, alt) for n in range(repeats)
                    ]
                    rows.append(
                        dict(
                            seed=source,
                            mode=grid.MODES[int(alt)],
                            armor=int(armor),
                            response=response,
                            toDuct=cost,
                            toHall=second(alt),
                            pairs=repeats,
                            stoppedInside=sum(c.startswith("in-") for c in outcomes),
                            stoppedLeaving=sum(c.startswith("out-") for c in outcomes),
                            passed=outcomes.count("past"),
                        )
                    )
    return lines, rows
