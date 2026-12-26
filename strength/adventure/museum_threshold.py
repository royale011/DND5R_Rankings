"""V13 at turn scale: a bounded contest. Interception never grants detention."""

from . import museum_evidence as e
from . import museum_floor as floor
from . import museum_path as path
from . import wing_grip as grip
from .chain_catalog import require
from .museum_path import EAST, SILL
from .wing_turn import SOUTH, movement

RUN = SOUTH[1:]


def cross(
    p,
    n,
    c,
    report,
    *,
    alt=False,
    retreat="passage",
    rush=True,
    forceLate=False,
    drag=True,
    cautious=False,
    assist=False,
):
    require(not c["stop"] and retreat in ("passage", "sill"), "no entry")
    who = c["actor"]
    first = floor.wins(who, p, n, "wing", continuing=c.get("chasing", False))
    t = c["at"]
    events = []

    def log(when, k, *rest):
        events.append((when, k, *rest))

    early = report["early"] and not forceLate
    ready = early and report["ready"]
    stage = report["staged"] and not forceLate
    wait = not rush
    # In a slow approach, a positively identified suspect can be stopped
    # on the guard's own turn before declaring a rush. No second free turn.
    if not rush:
        log(t, "pause")
        # During a halt the guard can close the distance on a real turn.
        # Grabbing on that turn and preparing a second action are exclusive.
        ready = False
        t += 6
    result = dict(
        pause=wait,
        first=first,
        early=early,
        ready=ready,
        at=t,
        got=False,
        clean=False,
        door=False,
        gripped=False,
        hold=False,
        stop="",
        events=events,
    )

    def finish(reason, when):
        events.sort(key=lambda event: event[0])
        result.update(stop=reason, end=when)
        return result

    def attempt(guard, when, label, at, position, kind):
        require(grip.distance(position, at) <= 5, "out of reach")
        # A guard stows the spear on its own Attack, or before preparing
        # its action. Each reaction is consumed even when the save succeeds.
        escaped = floor.roll_guard(p, n, who, "wing/" + guard + "/" + label)
        log(when, "grapple", guard, label, kind, position, at, escaped)
        return not escaped

    blocked = False
    if stage:
        events.insert(0, (c["at"] - 6, "prepare", "west", e.WEST, (1, 7), 15))
    approached = wait and early
    if wait and not early and cautious and not stage:
        log(t - 6, "prepare", "west", e.WEST, (1, 7), 15)
        stage = True
        ready = True
        result["ready"] = True
    if approached:
        if not stage:
            log(t - 6, "move", "west", e.WEST, (1, 7), 15)
        blocked = attempt("west", t - 6, "early", e.LIP, (1, 7), "action")
    # The V9 guard must wait for his own next turn. He can't step over
    # the runner. The departure from that reach happens at the lip, before
    # a later departure from the west guard's reach.
    chasing = c.get("chasing", False)
    if chasing and wait and not blocked:
        when = t - 6 if c["lead"] else t
        log(when, "move", "rear", e.SOUTH, e.NORTH, 5)
        blocked = attempt("rear", when, "early", e.LIP, e.NORTH, "action")
    if not first and not blocked:
        if not (stage or approached):
            log(t, "move", "west", e.WEST, (1, 7), 15)
        blocked = attempt("west", t, "first", e.LIP, (1, 7), "action")
    elif ready and first and not blocked:
        blocked = attempt("west", t, "ready", e.LIP, (1, 7), "reaction")
    if chasing and wait and not blocked:
        blocked = attempt("rear", t, "leaving", e.LIP, e.NORTH, "reaction")
    if not blocked and (not first or approached):
        blocked = attempt(
            "west", t, "leaving", grip.leave((1, 7), RUN), (1, 7), "reaction"
        )
    if blocked:
        result["gripped"] = True
        # Do not call this a lost heist. A check to get away consumes
        # the same action needed for a swap. A further chase is a new state.
        freed = floor.die(p.seed, n, "wing/escape") + who["escape"] >= 11
        log(t, "escape", events[-1][2], freed)
        return finish("freed-at-door" if freed else "held-at-door", events[-1][0])
    # The east guard covers the stone. If already on watch it can prepare
    # against the observed reach. A grapple alone does not erase an action.
    caught = set()
    if not first:
        log(t, "prepare", "east", EAST, EAST, 0)
    cost, step = path.debit(alt, wait)
    require(
        cost <= who["speed"] and grip.distance(RUN[-1], grip.STONE) <= 5,
        "cannot reach display",
    )
    log(t, "walk-in", cost)
    if not first and attempt("east", t, "ready", RUN[-1], EAST, "reaction"):
        caught.add("east")
    has = c.get("jade", True)
    face = floor.die(p.seed, n, "wing/exchange") if has else 0
    result.update(got=True, clean=has and face + who["skill"] >= 10)
    log(t, "exchange" if has else "snatch", face, result["clean"])
    if not result["clean"] and retreat == "passage":
        return finish("locked-with-egg", t)
    # The 30 ft drop is the project window condition only. It is never
    # offered on the printed floor by virtue of seeing the solution.
    position = RUN[-1]
    if retreat == "sill" and cost + step <= who["speed"] and not caught:
        position = SILL
        log(t, "sill-step", step)
    # One actual enemy turn between two hero turns, with the same group
    # initiative and no automatic attacks from guards outside this room.
    when = t if first else t + 6
    west = (5, 3)
    start = e.WEST if first and not (stage or approached) else (1, 7)
    approach = [
        start,
        *([(1, 6), (1, 5), (1, 4)] if start == (1, 7) else []),
        (2, 4),
        (3, 4),
        (4, 4),
        west,
    ]
    if movement(approach, alt) > 30:
        # Take the shorter lane toward the carrier. Never grant a free Dash.
        approach = [start, (2, 6), (3, 5), (4, 4), west]
    require(position not in approach, "west approach")
    travel = path.check(approach, alt, 30)
    log(when, "move", "west", start, west, travel)
    if attempt("west", when, "stone", position, west, "action"):
        caught.add("west")
    # A guard at the east post can take one step to stay between
    # the runner and the exit while remaining within reach of the display.
    east = EAST
    handover = assist and drag and "west" in caught and travel + 10 > 30
    if position == SILL and (not caught or handover):
        east = (5, 4)
        log(when, "move", "east", EAST, east, path.check((EAST, east), alt, 30))
    if "east" not in caught and grip.distance(east, position) <= 5:
        if attempt("east", when, "stone", position, east, "action"):
            caught.add("east")
    if chasing and retreat == "passage":
        # The first pursuit has already been witnessed and paid for.
        # Continue from the pursuer's actual side of the open door. Do not
        # let a runner retrace through an occupied square.
        from_square = e.NORTH if wait else e.SOUTH
        chase = ([e.SOUTH] if not wait else []) + list(SOUTH[:-1])
        travel = movement(chase, alt)
        require(travel <= 30 and from_square == chase[0], "impossible pursuit")
        pursuit = t if c["lead"] else t + 6
        log(pursuit, "move", "rear", from_square, chase[-1], travel)
        if attempt("rear", pursuit, "at-display", position, chase[-1], "action"):
            caught.add("rear")
        result["hold"] = bool(caught)
        return finish("held-on-return" if caught else "route-occupied", t + 6)
    # A successful hold, while still ON the sill, does not stop the
    # hands. Drag only on the grappler's turn, before the next action.
    if position == SILL and caught and drag:
        if handover and "east" in caught:
            log(when, "release", "west")
            caught.remove("west")
        if "west" in caught:
            guard, origin, end, spent = "west", west, (5, 4), travel
        else:
            guard, origin, end, spent = "east", east, EAST, 5
        if spent + 10 <= 30:
            require(
                end not in (position, west, east) and origin != position,
                "occupied landing",
            )
            path.check((origin, end), alt, 5)
            log(when, "pull", guard, origin, end, position, origin, spent, 10)
            result["hold"] = True
            return finish("pulled-from-sill", t + 6)
    result["hold"] = bool(caught)
    later = t + 6
    if position != SILL and caught:
        if len(caught) > 1:
            return finish("two-holds", later)
        guard = next(iter(caught))
        escaped = floor.die(p.seed, n, "wing/escape") + who["escape"] >= 11
        log(later, "escape", guard, escaped)
        if not escaped:
            return finish("held-with-egg", later)
        if retreat == "sill":
            return finish("freed-needs-action", later)
        for name, post in [("west", west), ("east", east)]:
            # A readied grab spent before the next guard turn no longer
            # consumes its reaction in this later round.
            where = grip.leave(post, SOUTH[::-1])
            if where and attempt(name, later, "return", where, post, "reaction"):
                return finish("caught-returning", later)
    elif retreat == "passage":
        log(later, "disengage")
    if retreat == "sill":
        if position != SILL:
            # On the first step leaving the east sentry's reach.
            if attempt("east", later, "sill", position, EAST, "reaction"):
                return finish("caught-by-window", later)
            log(later, "sill-step", 5)
        log(later, "break-window")
        return finish("at-open-window", later)
    log(later, "retreat", movement(SOUTH[::-1], alt))
    result["door"] = True
    return finish("back-in-passage", later)
