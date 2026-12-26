"""Dispatch and the earliest new contact. An assigned guard is not a free attack."""

from . import night_grid as g
from . import night_watch as watch
from .chain_catalog import require
from .museum_floor import die


def send(seed, n, alt, secret, rounds, offset=0, *, bell=False):
    rows = watch.muster(seed, n, rounds, alt, secret=secret, ward=bell)
    for signal, rd, d, alloc in rows:
        for k, first, last, distance in alloc:
            steps = watch.moves(k, secret, alt)
            row = watch.route(k, secret)
            yield dict(
                guard=k,
                source=signal,
                roll=d,
                wave=rd,
                first=first + offset,
                arrival=last + offset,
                feet=distance,
                point=row[-1],
                act=steps[-1][-1],
            )


def response(seed, n, alt, *, secret=True, rounds=3, delay=0, bell=False):
    # One designated assistant covers V12. Other responders stay in
    # reserve. Their destinations are not added to its occupied space.
    group = list(send(seed, n, alt, secret, rounds, delay, bell=bell))
    central = [x for x in group if x["point"] == g.POST]
    bay = [x for x in group if x["point"] == (2, 7, 0)]

    def lead(rows):
        return min(
            rows,
            key=lambda r: (
                r["arrival"],
                r["feet"],
                die(seed, n, "dispatch/order/" + r["guard"], 65536),
                r["guard"],
            ),
            default=None,
        )

    x = lead(central)
    y = lead(bay)
    # V9-2 acting in the same turn can pass through the door opened
    # by V9-1, but our finite test commits only one to the chokepoint.
    return dict(count=len(group), central=x, service=y, staff=group)


def detour(alt, dash, source, blocked):
    # The backup is not allowed to stand on top of an existing sentry.
    # Stay off the large displays. The gap immediately west of the
    # east aisle is a separate project condition.
    require(source in ((-1, 6, 2), (1, 6, 2)), "wrong floor")
    cells = [source]
    if source[0] > 0:
        cells.extend([(0, 6, 2), (-1, 6, 2)])
    cells.extend([(-1, 6, 1), (-1, 6, 0), (-1, 5, 0), (-1, 4, 0)])
    if blocked:
        cells.append((-2, 3, 0))
    else:
        cells.append((-1, 3, 0))
    cells.extend([(-1, 2, 0), (-1, 1, 0), (-1, 0, 0), g.TURN, (0, -1, 0)])
    start = source
    total = 0
    odd = False
    for a, b in zip(cells, cells[1:]):
        fee, odd = g.lane.next_cost(a, b, odd, alt)
        factor = 3 if a == g.VENT or b == g.VENT else 2 if a[2] != b[2] else 1
        if total + fee * factor > (60 if dash else 30):
            break
        total += fee * factor
        start = b
    # Alternate venue: the projection cannot prove cover inside a
    # passage still in use. Do not assert a clean exit on exhaustion.
    walked = cells[: cells.index(start) + 1]
    require(not blocked or g.POST not in walked, "walked through an enemy")
    return walked, total


SETTINGS = (
    ("none", True, 0, 0),
    ("one", True, 1, 0),
    ("ongoing", True, 3, 0),
    ("late", True, 3, 1),
    ("public", False, 3, 0),
)


def check(v, alt, bird, seed, n):
    # The extra sentry covers the V12 approach, not the chosen exit.
    # Check only one physical responder. A backup arriving on this
    # turn cannot take the already passing runner by surprise.
    if not bird:
        step = next(
            z for z in v["events"] if z[1] == "move" and type(z[2]) is int and z[3] >= 9
        )
        activation = (step[0] - 7506) // 6
        require(step[2] in (6, 8), "not a descent")
    else:
        activation = 1
    groups = []
    for name, secret, rounds, lag in SETTINGS:
        r = response(seed, n, alt, secret=secret, rounds=rounds, delay=lag)
        h, b = r["central"], r["service"]
        early = h and h["arrival"] < activation
        gap = spare = intervention = None
        status = "no-post" if not h else "late"
        if bird:
            require(not early, "unexpected air interception")
        elif early:
            # Slight shift toward the aisle. A blocked corner is checked
            # separately. Spending the action to Dash rules out Disengage.
            origin = (-1 if step[2] == 8 else 1, 6, 2)
            cells, cost = detour(alt, True, origin, True)
            near = [g.lane.span(z, g.POST, alt) <= 5 for z in cells]
            spare = detour(alt, False, origin, True)[0][-1]
            require(cost <= 60 and any(near) and g.POST not in cells, "obstruction")
            # If still adjacent after Dash, the guard has a normal
            # action on the intervening turn, not a free early Reaction.
            gap = cells[-1]
            intervention = "action" if near[-1] else "opportunity"
            face = die(seed, n, "new-guard/" + h["guard"] + "/" + intervention)
            status = "held" if face + 5 < 11 else "evaded"
        groups.append(
            dict(
                seed=seed,
                repeat=n,
                mode=g.grid.MODES[int(alt)],
                route="owl" if bird else "runner",
                rule=name,
                assigned=r["count"],
                front=h["guard"] if h else "",
                arrival=h["arrival"] if h else None,
                bay=b["arrival"] if b else None,
                passing=activation,
                intercept=intervention,
                terminal=status,
                dash=gap,
                disengage=spare,
            )
        )
    return groups
