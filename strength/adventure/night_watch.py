"""Finite roster. A call supplies a destination, not the quarry's future route."""

from functools import lru_cache

from . import night_grid as g
from . import wing_turn
from .chain_catalog import require
from .museum_floor import die

NAMES = {
    "V9-1": "ore-guard",
    "V9-2": "ore-partner",
    "V8-1": "fossils-guard",
    "V12-1": "predators-guard",
    "V12-2": "predators-partner",
    "V13-1": "wing-guard",
    "V13-2": "wing-partner",
}
ACTIVE = ("V13-1", "V13-2", "V12-1", "V12-2")
GUARDS = {k: NAMES.get(k, k) for k in wing_turn.ROSTER}
# Positions at the time of the theft. V9 and V10 share a shift.
START = {
    "V1-1": (-4, 5, -6),
    "V1-2": (-2, 5, -6),
    "V3-1": (-11, 1, -6),
    "V4-1": (-16, 1, -6),
    "V8-1": (-10, 10, 0),
    "V9-1": (3, 10, 0),
    "V9-2": (5, 10, 0),
    "V11-1": (-15, 3, 0),
    "V12-1": (-2, 2, 0),
    "V12-2": (-2, 6, 0),
    "V13-1": (1, 4, 0),
    "V13-2": (5, 5, 0),
}
assert set(START) == set(GUARDS)


@lru_cache(None)
def route(guard, secret=True):
    # Service entrances are conditional on staff knowing those entrances.
    # West hall personnel use the public corridor otherwise. No vent shortcut.
    require(guard not in ACTIVE, "already in contact")
    start = START[guard]
    home = wing_turn.ROSTER[guard]
    if home == "V9" and secret:
        return g.steps(start, g.MOUTH, g.BACK, (2, 7, 0))
    if home == "V8" and secret:
        return g.steps(start, (-10, 5, 0), (-8, 5, 0), (-8, 6, 0), (-1, 6, 0), g.POST)
    if home in ("V9", "V8", "V11"):
        return g.steps(start, (-16, start[1], 0), (-16, -1, 0), g.TURN, g.POST)
    if home == "V1":
        a, b, h = start
        side = a - 1 if guard == "V1-1" else a + 1
        return (
            g.steps(start, (side, b, h), (side, 1, h), (-3, 1, h), g.BASE)
            + g.GROUND_HALL[1:]
            + g.steps(g.TURN, g.POST)[1:]
        )
    # The V4 guard may pass the secret hallway into V3. The projected
    # starting line is the northern gallery, not a portal between floors.
    return (
        g.steps(start, (-3, 1, -6), g.BASE)
        + g.GROUND_HALL[1:]
        + g.steps(g.TURN, g.POST)[1:]
    )


def mode_check(mode, name, path):
    g.grid_audit(mode, name, path)
    require(len(path) == len(set(path)), "patrol loop")
    for p in path:
        g.grid.consistent(
            g.lane.span(p, g.lane.GRAND, mode == "alternating") > 5, "statue risk"
        )
        if p[2] == -6:
            g.grid.consistent(
                all(
                    g.lane.span(p, statue, mode == "alternating") > 5
                    for statue in [(-6, 7, -6), (0, 7, -6)]
                ),
                "V1 statues",
            )


DOORS = {
    ((2, 10, 0), (2, 9, 0)),
    ((2, 8, 0), (2, 7, 0)),
    ((-10, 10, 0), (-10, 9, 0)),
    ((-10, 8, 0), (-10, 7, 0)),
    ((-15, 1, -6), (-14, 1, -6)),
    ((-14, 1, -6), (-13, 1, -6)),
}


@lru_cache(None)
def moves(k, secret, alt):
    line = route(k, secret)
    start = 0
    turns = []
    while start < len(line) - 1:
        feet = 0
        i = start
        doors = 0
        while i < len(line) - 1:
            p, q = line[i : i + 2]
            # A second interaction spends the action instead of Dash.
            cost = g.cost((p, q), alt)
            pending = doors + int((p, q) in DOORS)
            if pending > 2 or feet + cost > (60 if pending < 2 else 30):
                break
            doors = pending
            feet += cost
            i += 1
        require(i > start, "impassable")
        turns.append(
            (start, i, feet, "open" if doors == 2 else "dash" if feet > 30 else "free")
        )
        start = i
    return tuple(turns)


def muster(seed, n, waves, alt, *, secret=True, ward=False, busy=()):
    # A separate placement probe for the actual V12 door alarm. Only
    # same-floor reserves are drawn by that alarm. No duplicate d4 dispatch.
    require(0 <= waves <= 12 and not set(ACTIVE) & set(busy), "bad incident")
    pool = set(GUARDS) - set(ACTIVE) - set(busy)
    rows = []

    def send(source, rd, want, local):
        candidates = sorted(
            (k for k in pool if not local or START[k][2] == 0),
            key=lambda k: (g.cost(route(k, secret), alt), k),
        )
        assigned = []
        for k in candidates[:want]:
            pool.remove(k)
            walk = moves(k, secret, alt)
            assigned.append((k, rd + 1, rd + len(walk), sum(step[2] for step in walk)))
        rows.append((source, rd, want, assigned))

    if ward:
        send("ward", 0, die(seed, n, "night/V12/d3", 3), True)
    for rd in range(waves):
        if not pool:
            break
        send("fight", rd, die(seed, n, "night/help/" + str(rd), 4), False)
    chosen = [k for _, _, _, who in rows for k, *_ in who]
    require(
        len(set(chosen) | set(busy) | set(ACTIVE) | pool)
        == len(GUARDS)
        == len(chosen) + len(busy) + len(ACTIVE) + len(pool)
        == 12,
        "double assignment",
    )
    return rows


def window(guard, first, round_no, secret, alt):
    idx = round_no - first
    shifts = moves(guard, secret, alt)
    if idx < 0 or idx >= len(shifts):
        return None
    start, end, cost, dash = shifts[idx]
    return route(guard, secret)[start : end + 1], cost, dash


def roster():
    frames = {}
    for mode in g.grid.MODES:
        frames[mode] = {}
        alt = mode == "alternating"
        for secret in (True, False):
            for guard in sorted(set(GUARDS) - set(ACTIVE)):
                road = route(guard, secret)
                frames[mode][guard, secret] = road
                actions = moves(guard, secret, alt)
                g.grid.consistent(
                    sum(t[2] for t in actions) == g.cost(road, alt), "turns lose steps"
                )
    return g.grid.choose(frames, mode_check)
