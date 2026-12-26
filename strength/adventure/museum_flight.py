"""First contest and egress. Only measured route segments may become a delivery."""

from functools import lru_cache

from . import museum_evidence as face
from . import museum_floor as checks
from . import museum_lane as grid
from . import museum_outfit as gear
from . import museum_threshold as gate
from .chain_catalog import require
from .museum_floor import die
from .museum_follow import Tail
from .wing_turn import SOUTH, movement

BIRD = (
    "fly",
    "appear",
    "care",
    "ready",
    "alarmed",
    "narrow",
    "late",
    "warned",
    "instant",
    "vertical",
    "vertical-narrow",
    "two-axes",
    "halt",
    "fixed-post",
    "grip-only",
    "two-sentries",
)
HUMAN = ("sprint", "avoid", "unopposed")


@lru_cache(None)
def path(bird, narrow, rise="slope"):
    edges = grid.roof(bird, narrow, rise)
    for alt in (False, True):
        grid.verify(edges, alt, bird)
    return edges


def initiative(seed, n):
    # Separate groups in separate rooms. Break ties with an isolated draw.
    def turn(label, mod):
        return (
            die(seed, n, label + "/init") + mod,
            die(seed, n, label + "/tie", 65536),
            label,
        )

    return [
        x[2]
        for x in sorted(
            [turn("wizard", 2), turn("owl", 1), turn("west", 1), turn("aisle", 1)],
            reverse=True,
        )
    ]


def contest(q, n, cards, mode, alt=False):
    seed = q["seed"]
    order = initiative(seed, n)
    log = []
    bird = mode in BIRD
    require(bird or mode in HUMAN, "unknown approach")
    runner = gear.roles(q, bird, cards)[0]
    who = cards[gear.roster(q)[runner]]
    if bird:
        require(q["team"] == "learned" and "Find Familiar" in who["known"], "no grant")
    start = 7506
    t = start
    reached = set()
    spears = set()
    moved = 0
    location = grid.INSIDE
    turn = 0

    def outcome(stop):
        log.sort(key=lambda x: x[0])
        return dict(
            stop=stop,
            at=t,
            location=location,
            rounds=turn,
            reached=sorted(reached),
            feet=moved,
            order=order if bird else None,
            events=log,
        )

    def shot(g, origin, point, trigger, close=False):
        if g in spears:
            return False
        dist = grid.span(origin, point, alt)
        if dist > 60:
            return False
        spears.add(g)
        rolls = [
            die(seed, n, "spear/" + g + "/" + str(i))
            for i in range(1 + int(dist > 20 or close))
        ]
        hit = min(rolls) + 3 >= 11
        log.append([t, "spear", g, origin, point, trigger, dist, rolls, hit])
        if hit:
            log.append([t, "drop", point, "egg" if "take" in reached else "empty"])
        return hit

    ready_in_12 = mode in ("alarmed", "warned", "fixed-post", "two-sentries")
    if bird:
        # The caster hides in V13's short service passage. A return at the
        # stand requires an open sight line and an unoccupied destination.
        after = order[order.index("wizard") + 1 :] + order[: order.index("wizard")]
        before = after[: after.index("owl")]
        at_stand = mode in (
            "appear",
            "care",
            "alarmed",
            "narrow",
            "instant",
            "vertical",
            "vertical-narrow",
            "two-axes",
            "fixed-post",
            "grip-only",
            "two-sentries",
        )
        readied = mode == "ready"
        if at_stand:
            require(
                face.aperture((5, 4), face.NORTH, True, False)
                and grid.span((2, 8, 0), grid.INSIDE, alt) <= 30,
                "invalid familiar return",
            )
        # The owl is dismissed before admission. Returning it before a
        # readied door opening uses a separate Magic action in the passage.
        log.append(
            [
                start - 6 if not at_stand else start,
                "magic-return" if at_stand else "return-in-passage",
                grid.INSIDE if at_stand else (2, 8, 0),
            ]
        )
        log.append([start, "ready-door" if readied else "open-door"])
        if order.index("owl") < order.index("wizard"):
            t += 6
        if readied:
            log.append([t, "door-reaction"])
        ready_in_13 = not readied and "west" in before
        if ready_in_12 and mode != "fixed-post":
            log.append([start - 6, "warned-post", (-2, 2, 0), (-1, 3, 0), 10])
            if mode == "two-sentries":
                log.append([start - 6, "second-post", (-2, 6, 0)])
        if mode == "instant":
            ready_in_13 = False  # watch only after confirmed theft
        # Opening the secret door may alert the guards. They ready a grab
        # and a throw against a witnessed theft, not an attack through a wall.
        if ready_in_13:
            log.append(
                [
                    start + 6 * int(order.index("west") < order.index("wizard")),
                    "watch-stand",
                ]
            )
        if not at_stand:
            moved = movement(SOUTH, alt)
            log.append([t, "fly-in", moved])
        reached.add("take")
        log.append([t, "take", "utilize" if mode == "care" else "interaction"])
        if ready_in_13:
            # The east guard has a free hand after stowing his spear.
            trapped = die(seed, n, "owl/hold") + 1 < 11
            log.append([t, "ready-grab", trapped])
            if mode != "grip-only" and shot("west", (1, 4, 0), location, "ready"):
                return outcome("dropped-in-V13")
            if trapped:
                return outcome("held-in-V13")
        # A bird in flight does not provoke opportunity attacks. A normal
        # action by the next sentry and a previously readied attack still work.
        remaining = (60 if mode == "care" else 120) - moved
        parity = False  # the entrance route used an even number of diagonal steps
    else:
        p = checks.Party(seed, runner, runner, False, start, {runner: who})
        enter = gate.cross(
            p,
            n,
            dict(at=start, actor=who, stop="", jade=False),
            face.decision(face.Observation(start, "carrier", True), [], "blocked"),
            alt=alt,
        )
        if mode != "unopposed":
            log.extend(enter["events"])
            if not enter["got"]:
                location = (2, 7, 0)
                return outcome("held-at-door")
        else:
            log.append([t, "snatch"])
        reached.add("take")
        moved = movement(SOUTH, alt)
        # The caster is not the carrier and never lends this actor a turn.
        caught = []
        if mode != "unopposed":
            if any(
                row[1] == "grapple" and row[2] == "east" and not row[-1]
                for row in enter["events"]
            ):
                caught.append("east")
            when = start if enter["first"] else start + 6
            for g in ("west", "east"):
                if g in caught:
                    continue
                held = not checks.roll_guard(p, n, who, "wing/" + g + "/stone")
                log.append([when, "grab", g, held])
                if held:
                    caught.append(g)
        t += 6
        if len(caught) > 1:
            return outcome("double-hold")
        if caught:
            freed = die(seed, n, "wing/escape") + who["escape"] >= 11
            log.append([t, "escape", freed])
            if not freed:
                return outcome("held-with-egg")
        disengaged = mode == "avoid" and not caught
        remaining = 30 if caught or disengaged else 60
        log.append(
            [t, "depart", "escape" if caught else "disengage" if disengaged else "dash"]
        )
        parity = False
    course = path(bird, *grid.course_for(mode))
    tail = None if bird or mode == "unopposed" else Tail(course, seed, n, who, log)
    wall_wait = False
    ground_watch = False
    rear_reacted = False
    # The patrol near V12 has one usable spear. The western guard is
    # screened by the central exhibit in this slice; alertness is separate.
    first = True
    index = 0
    while index < len(course):
        turn += 1
        require(turn <= 30, "unclosed route")
        budget = remaining
        begin = index
        if not bird and wall_wait:
            # An adjacent sentry can catch the runner before the second
            # push. If free after the attempts, Disengage is still available.
            caught = []
            for g in ("west", "east"):
                held = not checks.roll_guard(p, n, who, "vent/wall/" + g)
                log.append([t, "wall-grab", g, held])
                if held:
                    caught.append(g)
            if len(caught) > 1:
                return outcome("wall-holds")
            if caught:
                freed = die(seed, n, "vent/wall-release") + who["escape"] >= 11
                log.append([t, "wall-release", freed])
                if not freed:
                    return outcome("wall-hold")
                disengaged = False
            else:
                disengaged = True
            remaining = budget = 30
            log.append([t, "wall-action", "disengage" if disengaged else "escape"])
        while index < len(course):
            edge = course[index]
            z = edge.part
            cost, odd = edge.debit(location, parity, alt)
            if z == "drop":
                cost = 0
            if cost > remaining:
                break
            if (
                not bird
                and first
                and index == 1
                and not disengaged
                and mode != "unopposed"
            ):
                for g in ("west", "east"):
                    # At (4,4) both guards can react before the departure.
                    caught = not checks.roll_guard(p, n, who, "wing/" + g + "/return")
                    log.append([t, "reaction", g, location, caught])
                    if caught:
                        return outcome("caught-leaving")
            if wall_wait and not disengaged and z == "scale" and edge.to[2] == 2:
                for g in ("west", "east"):
                    held = not checks.roll_guard(p, n, who, "vent/last/" + g)
                    log.append([t, "wall-reaction", g, held])
                    if held:
                        return outcome("caught-on-wall")
            if ground_watch and z == "lower" and edge.to[2] == 1:
                caught = not checks.roll_guard(p, n, who, "V12/ready")
                log.append([t, "catch-descent", caught])
                if caught:
                    return outcome("caught-descending")
                rear_reacted = True
            if not bird and z == "scale" and "scale" not in reached:
                d = die(seed, n, "vent/climb")
                log.append([t, "scale", d, who["athletics"]])
                if d + who["athletics"] < 10:
                    return outcome("failed-climb")
            if z == "drop" and "drop" not in reached:
                log.append([t, "release-at-edge", location])
            if (
                not bird
                and mode != "unopposed"
                and z == "east aisle"
                and edge.to[1] == 4
                and "lower" in reached
                and not rear_reacted
            ):
                if turn > 1 and begin >= 8:
                    held = not checks.roll_guard(p, n, who, "V12/reaction")
                    log.append([t, "aisle-reaction", held])
                    if held:
                        return outcome("caught-in-aisle")
            remaining -= cost
            parity = odd
            location = edge.to
            moved += cost
            index += 1
            reached.add(z)
            if bird and ready_in_12 and z == "emerge":
                line = (-2, 2, 0) if mode == "fixed-post" else (-1, 3, 0)
                if shot("aisle", line, location, "warned-before-entry"):
                    return outcome("dropped-in-V12")
                if mode == "two-sentries" and shot(
                    "partner", (-2, 6, 0), location, "second-ready"
                ):
                    return outcome("dropped-in-V12")
        log.append([t, "move", begin, index, budget, budget - remaining, location])
        require(index > begin or first, "no progress")
        if location == grid.GARDEN:
            t += 6
            return outcome("street")
        # Only observed movement supports a pursuit. The eastern aisle,
        # V14 landing and the screened turn into the attic are distinct.
        x, y, h = location
        if bird:
            if "duct" not in reached:
                if shot("west", (1, 4, 0), location, "turn"):
                    return outcome("dropped-in-V13")
            elif "emerge" in reached and "V15" not in reached:
                if "V14" in reached:
                    # Walk twenty feet to the seen turn before looking along the hall.
                    source = (-1, -1, 0)
                    log.append([t, "seek-corner", 20])
                    # At the corner the runner is visible. Spend only
                    # movement left from this turn to improve a long throw.
                    if (
                        mode not in ("halt", "late")
                        and grid.span(source, location, alt) > 20
                    ):
                        for k in (0, 1):
                            source = (k, -1, 0)
                            log.append([t, "close-range", source, 5])
                            if grid.span(source, location, alt) <= 20:
                                break
                else:
                    source = (-2, 2, 0)
                if mode not in ("late",) and shot("aisle", source, location, "turn"):
                    return outcome("dropped-in-hall")
        elif mode != "unopposed":
            wall_wait = "duct" not in reached and h < 2
            if wall_wait:
                log.append([t, "pursuit-to-wall", location, [(2, 6), (2, 7)]])
            if "emerge" in reached:
                if "lower" not in reached and h > 0:
                    ground_watch = True
                    log.append([t, "ready-below", location, (-2, 6, 0), 25])
                else:
                    reason = tail.follow(t, index, ground_watch)
                    if reason:
                        return outcome(reason)
            # An active pursuer can react to an actual departure, but a
            # readied grab paid for on this descent used that Reaction.
        t += 6
        first = False
        parity = False
        remaining = 120 if bird else 2 * tail.stride() if tail else 60
    raise ValueError("unreachable")
