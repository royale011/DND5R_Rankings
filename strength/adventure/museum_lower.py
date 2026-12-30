"""V12 -> V1 and V16 route audit. Stop before claiming unmodelled custody or a delivery."""

from itertools import product

from . import museum_lane as grid
from .chain_catalog import require
from .grid_policy import consistent
from .museum_floor import die

# Separate local coordinates on each level; the stairs are not zero-cost portals.
STATUES = ((-3, 7, 0), (4, 7, 0))
PLATES = {(0, 9, 0), (1, 9, 0)}
MIMIC = (4, 3, 0)


def runline(at, *nodes):
    route = [at]
    for b in nodes:
        route.extend(grid.segment(route[-1], b))
    return route


def geometry():
    # A prospective line in the northeast of V12. One can approach
    # the grand staircase from the east without coming close to the satyr.
    aisle = runline((-1, 6, 0), (-1, 0, 0), (-3, 0, 0))
    # V1 has a central pillar and an information desk. Approach around
    # the west of each; do not assume the net is already disabled.
    front = runline((0, 0, 0), (-1, 0, 0), (-1, 8, 0), (0, 8, 0), (0, 9, 0))
    offices = runline((0, 0, 0), (6, 0, 0), (7, 0, 0), (7, -2, 0), (9, -2, 0))
    dock = runline((9, 1, 0), (5, 1, 0), (5, 0, 0))
    search = runline((5, 0, 0), (0, 0, 0))
    trap = runline((9, 1, 0), (5, 1, 0), (5, 3, 0))
    for mode in grid.policy.MODES:
        alt = mode == "alternating"
        for name, course, features in (
            ("stairs", aisle, (grid.GRAND,)),
            ("front", front, STATUES),
            ("V7", offices, STATUES),
            ("dock", dock, (MIMIC,)),
            ("search", search, (MIMIC,)),
            ("crate-control", trap, (MIMIC,)),
        ):
            minimum = min(grid.span(p, f, alt) for p, f in product(course, features))
            consistent(
                (minimum <= 5) == (name == "crate-control"), "unexpected trigger"
            )
            require(
                (name == "front") == bool(PLATES.intersection(course)), "trap overlap"
            )
            yield dict(
                mode=mode,
                section=name,
                feet=5 * (len(course) - 1),
                nearest=minimum,
                touchPlate=int(bool(PLATES.intersection(course))),
                points=" ".join(str(x) + "," + str(y) for x, y, z in course),
            )
    # No route definition makes V10 or V9 an exterior area.


def check(
    q,
    rep,
    profile,
    goal,
    *,
    alarmPass=False,
    kit=True,
    mode="inside",
    tries=1,
    priorSearch=False,
):
    """Local requirements from the landing. Conditional diagnostic, not an adventuring day."""
    require(
        goal in ("front", "loading", "tunnel")
        and mode in ("inside", "keyed")
        and 1 <= tries <= 10,
        "scope",
    )
    seed = q["seed"]
    t = 0
    events = []
    alarms = []

    def step(key, seconds=6, *a):
        nonlocal t
        t += seconds
        events.append((t, key, *a))

    def signal(area):
        if not alarmPass:
            alarms.append((t, area, die(seed, rep, "lower/bell/" + area, 3)))

    def roll(key, dc, bonus, repeat=1):
        for j in range(repeat):
            face = die(seed, rep, "lower/" + key + "/" + str(j))
            step(key, 6, face, bonus, dc)
            if face + bonus >= dc:
                return True
        return False

    def finish(state):
        return dict(status=state, seconds=t, alerts=alarms, events=events, score=None)

    pick = profile["dex"] + 2 * int(profile["tools"])
    signal("stairs")
    if goal == "front":
        step("round-pillar", 12, 50)
        if priorSearch:
            # Advance work explicitly includes finding the toggle, not
            # solely a card or knowledge that some alarms exist.
            step("toggle")
        else:
            step("plate")
            save = die(seed, rep, "lower/net-prone/0")
            fallen = save + profile["saves"][0] < 10
            step("net-prone", 0, save, profile["saves"][0], fallen)
            if not roll("get-free", 10, profile["str"], tries):
                return finish("restrained")
            if fallen:
                step("rise", 6, 15)
        signal("entrance")
        if mode == "keyed":
            if not kit:
                return finish("no-kit")
            if not roll("front-lock", 16, pick, tries):
                return finish("locked")
        else:
            step("inside-latch")
        return finish("front-threshold")
    step("east-corridor", 6, 30)
    signal("V7")
    if not kit:
        return finish("no-kit")
    if not roll("V7-lock", 12, pick, tries):
        return finish("V7")
    step("inside-V7", 6, 25)
    if mode == "keyed" and not roll("cellar-lock", 12, pick, tries):
        return finish("cellar")
    step("down", 12, 60)
    step("north-wall", 6, 25)
    if goal == "loading":
        if not roll("warehouse-lock", 14, pick, tries):
            return finish("warehouse")
        if not roll("stiff-hinges", 15, profile["athletics"], tries):
            return finish("stiff")
        step("noise-to-one-V1", 0)
        return finish("ramp-threshold")
    # The player map marks the docks but not the concealed exit.
    # Model a deliberate sweep. A failed hidden search is not repeated.
    if not priorSearch:
        step("search-to-west", 6, 25)
        if not roll("secret-door", 12, profile["perception"]):
            return finish("unknown")
    else:
        step("known-door", 6, 25)
    step("enter", 6)
    step("tunnel", 12, 50)
    return finish("copse")


def local_tables(cards):
    for name in ("Ref", "Rogue", "Artificer", "Fighter", "Ranger"):
        profile = cards[name]
        for goal in ("front", "loading", "tunnel"):
            for passage in ("inside", "keyed"):
                for token, kit, search in [
                    (False, False, False),
                    (False, True, False),
                    (True, True, False),
                    (True, True, True),
                ]:
                    n = complete = none = alerts = net = 0
                    for base in (29122310, 30122310):
                        for i, j in product(range(4), range(128)):
                            outcome = check(
                                dict(seed=base + i),
                                j,
                                profile,
                                goal,
                                alarmPass=token,
                                mode=passage,
                                kit=kit,
                                priorSearch=search,
                            )
                            n += 1
                            complete += outcome["status"] in (
                                "front-threshold",
                                "ramp-threshold",
                                "copse",
                            )
                            alerts += len(outcome["alerts"])
                            net += any(t[1] == "plate" for t in outcome["events"])
                            none += outcome["status"] == "unknown"
                    yield dict(
                        carrier=name,
                        goal=goal,
                        doors=passage,
                        passCard=int(token),
                        tools=int(kit),
                        prior=int(search),
                        n=n,
                        firstClear=complete,
                        alarmEvents=alerts,
                        net=net,
                        notFound=none,
                    )
