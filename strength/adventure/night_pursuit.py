"""Compare a pursuit with verified egress. An unresolved contact never awards escape."""

from . import museum_flight as base
from . import night_grid as g
from . import night_rope as rope
from .chain_catalog import require
from .museum_floor import die


def rooftop(
    seed,
    n,
    who,
    alt,
    release,
    arrival,
    profile,
    *,
    bird,
    from_stair=False,
    press=True,
    fast=False,
    road="side",
    commit="contest",
    rope_share=True,
    identification="seen",
    anticipate=False,
):
    """Continue a witnessed chase, then disperse on the street.
    The lead carrier and the courier are different actors. The lead
    sentry has already thrown the only spear (owl) or put it away to grab.
    """
    # The guard comes from the high aisle after seeing the chase. Compare
    # a rapid Dash when a Ready attack used the previous action. Otherwise
    # the thrown spear uses the first action. Do not reveal a hidden wizard.
    require(
        road in ("side", "crowd", "direct")
        and commit in ("contest", "surrender", "hold")
        and identification in ("seen", "probe"),
        "strategy",
    )
    origin = (-1, 3, 0) if fast and bird else (-2, 2, 0)
    path = g.steps(origin, (-1, 2, 0), g.TURN, (6, -1, 0), g.STAIR) + g.UP[2:]
    edge = path.index(g.EDGE)
    stair = path.index(g.STAIR)
    pane = path.index(g.PANE)
    top = path.index(g.ANCHOR)
    street = len(path) - 1
    cut = path.index(g.TURN)
    # This street leads away from the Sage's Quill rendezvous.
    x, y, z = g.GROUND
    side = road != "direct"
    blocks = (
        g.steps(
            g.GROUND,
            (x + 6, y, z),
            (x + 6, y + 8, z),
            (x + 16, y + 8, z),
            (x + 16, y + 16, z),
            (x + 28, y + 16, z),
        )
        if side
        else g.steps(g.GROUND, (x + 44, y, z))
    )
    path += blocks[1:]
    checkpoints = (cut, stair, top, pane, edge) + (
        (street + 6, street + 14, street + 24, street + 32) if side else ()
    )
    ground_time = None
    grabbed = 0
    last = street + 44
    ticks = []
    moves = []
    fatigue = [0, 0]
    dashes = [0, 0]
    spotted = not bird
    chasing = press
    captured = False
    if bird:
        runner = stair if not from_stair else path.index((6, 0, 3))
        guard = 0
        t = 7506
        spent = 5 if not from_stair else 0
        # The two groups' real order determines the initial separation.
        order = base.initiative(seed, n)
        ring = order[order.index("wizard") :] + order[: order.index("wizard")]
        require(
            arrival == 7506 + 6 * int(order.index("owl") < order.index("wizard")),
            "turn drift",
        )
        wait = 6 * int(ring.index("aisle") < ring.index("owl"))
    else:
        # Actual prior pilot movement is authoritative through the
        # runner's last step to the lip, before the egg is let go.
        actions = [e for e in arrival["events"] if e[1] == "move" and type(e[2]) is int]
        e = actions[-1]
        require(0 < e[5] <= 60 and e[0] + 6 == release and e[6] == g.GROUND, "handoff")
        runner = edge
        tail = [e for e in arrival["events"] if e[1] == "chase"]
        course = base.path(False, False)
        guard = path.index(course[tail[-1][3] - 1].to)
        require(guard in (runner - 8, runner - 10), "last visible gap")
        # Prior rounds and duty are not reset at the skylight.
        dashes[0] = sum(e[4] > 30 for e in actions[:-1] if e[0] >= 7524)
        dashes[1] = sum(r[5] > r[6] for r in tail)
        for event in arrival["events"]:
            if event[1] == "fatigue":
                fatigue[event[2]] = event[-1]
        t = e[0]
        spent = e[5]
        wait = 0

    def conclude(stop):
        return dict(
            stop=stop,
            end=max(t, release if not bird else 0),
            seen=spotted,
            caught=captured,
            ground=ground_time,
            guard=path[guard],
            grabs=grabbed,
            ticks=ticks,
            moves=moves,
            fatigue=fatigue,
            dashes=dashes,
            where=path[runner],
        )

    def exert(w, cap, con, save):
        if cap <= 30 - 5 * fatigue[w]:
            return
        dashes[w] += 1
        if dashes[w] > 3 + con:
            face = die(seed, n, f"roof/{w}/fatigue/{dashes[w]}")
            fatigue[w] += int(face + save - 2 * fatigue[w] < 10)
            moves.append([t, "save", w, face, fatigue[w]])

    for rd in range(40):
        here = runner
        testing = captured
        if captured:
            check = die(seed, n, "roof/free/" + str(grabbed))
            add = max(profile["athletics"], profile["acrobatics"]) - 2 * fatigue[0]
            captured = check + add < 11
            moves.append([t, "escape", check, add, not captured])
            if captured:
                # No automatic custody for a missed escape attempt.
                if commit == "surrender":
                    return conclude("submitted")
                return conclude("contested")
        pace = 30 - 5 * fatigue[0]
        # Clear the first landing as part of the same movement. A Magic
        # action and Dash are mutually exclusive. Disperse on the ground.
        budget = pace if bird and rd == 0 else pace * 2
        if rd == 0 and not bird:
            budget = actions[-1][4]
        if not chasing or testing:
            budget = pace if rd else budget
        if not rd and bird:
            ticks.append([t, who, "stair"])
        require(rd or 0 <= spent <= budget, "opening budget")
        runner, cost = rope.advance(
            path, runner, budget - (spent if rd == 0 else 0), alt
        )
        moves.append([t, "runner", here, runner, budget, cost + int(rd == 0) * spent])
        at = t if bird else max(t, release)
        if here < street <= runner:
            ground_time = at
        for step, zone in (
            (stair + 6, "loft"),
            (pane, "pane"),
            (pane + 1, "roof"),
            (edge, "rim"),
            (edge + 1, "line"),
            (street, "street"),
            (street + 1, "side"),
        ):
            if here < step <= runner:
                ticks.append([at, who, zone])
        exert(0, cost + int(rd == 0) * spent, profile["con"], profile["conSave"])
        if fatigue[0] >= 5:
            return conclude("exhaustion")
        if chasing and t >= 7506 + wait:
            start = guard
            pace = 30 - 5 * fatigue[1]
            budget = pace if bird and t == 7506 + wait and not fast else 2 * pace
            # Follow the last seen bend, not the wizard's hidden position.
            # The projected upper landing leads only to the attic.
            limit = runner - 1
            if not rope_share and runner < street:
                limit = min(limit, edge)
            if bird and t == 7506 + wait and not anticipate:
                # Guard saw only the flight as far as the aisle. No
                # future turn or knowledge of the roof exit. Keep watch
                # from beneath the last visible position.
                limit = min(limit, path.index((-1, 2 if alt else 0, 0)))
            if guard < limit:
                guard, cost = rope.advance(path[: limit + 1], guard, budget, alt)
            else:
                cost = 0
            moves.append([t, "guard", start, guard, budget, cost])
            overt = not any(guard < s < runner for s in checkpoints)
            if overt and (not bird or guard >= stair):
                spotted = True
            if (
                bird
                and not spotted
                and guard >= top
                and runner > pane
                and identification == "seen"
            ):
                chasing = False
            if (
                spotted
                and guard + 1 == runner
                and cost <= pace
                and not (bird and t == 7506 + wait and not fast)
            ):
                face = die(seed, n, "roof/catch/" + str(rd))
                captured = face + max(profile["saves"]) - 2 * fatigue[0] < 11
                grabbed += int(captured)
                moves.append([t, "grab", face, captured])
                if captured and commit == "hold":
                    return conclude("grapple")
            exert(1, cost, 1, 1)
            # A chase concealment check is only allowed when the lead
            # guard has lost sight. Resolve once after both turns.
            if fatigue[1] >= 5:
                chasing = False
            elif not overt and not captured and spotted:
                dice = [die(seed, n, f"roof/obscured/{rd}/{i}") for i in range(2)]
                score = (
                    (
                        max(dice)
                        if top <= runner < pane or runner > street and road == "crowd"
                        else min(dice)
                    )
                    + profile["stealth"]
                    - 2 * fatigue[0]
                )
                hidden = score > 12
                moves.append([t, "lost", dice, score, hidden])
                if hidden:
                    chasing = False
        if runner >= street and not chasing:
            return conclude("clear")
        if runner == last:
            return conclude("street-contact")
        t += 6
    return conclude("time-pending")
