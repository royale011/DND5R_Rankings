"""Replay only the crossing turn. No fresh cover, move or choice of a favorable die."""

from . import reacquire_sight as sight
from .chain_catalog import require
from .museum_floor import die
from .outrun_bounds import speed

ENDS = ("line", "paid", "stride")


def boundary(r):
    # The movement which crossed the mark, not a later wait for the
    # sentry to finish checking a junction.
    return next(
        (
            i
            for i, a in enumerate(r["actions"])
            if a[1] == "walk" and a[2] == 0 and a[3] < sight.END <= a[4]
        ),
        None,
    )


def project(key, x, previous, rule, arm):
    require(arm in ENDS and rule.branch == sight.GROUND, "unreviewed street")
    index = boundary(previous)
    if index is None or arm == "line":
        return previous
    move = previous["actions"][index]
    when, _, _, start, limit, cost, cap, method, inherited = move
    pace = speed(inherited[2])
    # The observed schedule only charged a Dash if more than base
    # movement was used. At most the same paid allotment in this arm.
    if arm == "paid" and cost <= pace:
        cap = min(pace, cap)
    if cap == cost:
        return previous
    seed, n, _, song = key
    require(
        limit == sight.END and not cap % 5 and cost < cap and method != "away",
        "no residual",
    )
    actor = start + cap // 5
    log = previous["actions"][:index]
    guard = next(z[4] for z in reversed(log) if z[1:3] == ["walk", 1])
    require(sight.RIM < guard < start, "no visible route")
    ticks = [z for z in previous["ticks"] if z[0] < when or z[1] != "predators-guard"]
    # Only read the history through the last decision. In particular a
    # previously clipped attack cannot spend a die in the new branch.
    rush = inherited[:2]
    wear = inherited[2:]
    grants = 0
    left = int(song == "grasp" and not x["spentV13"] and not x["spent"])
    lost = found = 0
    for e in log:
        if e[1] == "give":
            left = 2
            grants += 1
        if e[1] == "spend":
            left = 0
        if e[1] == "break" and e[7] != "pursuit":
            lost += 1
        if e[1] == "found":
            found += 1
    require(lost == found and max(wear) < 5, "search still active")

    def state():
        return rush + wear

    def save(use, label, roll, bonus, dc):
        nonlocal left
        result = roll + bonus
        if result >= dc:
            return True
        if (
            not left
            or (left == 1 and when >= 9006)
            or (use != "grip" and rule.gift not in (use, "early"))
        ):
            return False
        value = die(
            seed, n, "night/bardic/three" if left == 1 else "trail/street/three", 6
        )
        ok = result + value >= dc
        log.append([when, "spend", left, use, label, roll, bonus, dc, value, ok])
        left = 0
        return ok

    def dash(who):
        rush[who] += 1
        face = None
        if rush[who] > (4 if who else 5):
            line = f"aid/chase/{who}/con/{rush[who]}"
            face = die(seed, n, line)
            ok = (
                face + 1 - 2 * wear[1] >= 10
                if who
                else save("save", line, face, 2 - 2 * wear[0], 10)
            )
            wear[who] += int(not ok)
        log.append([when, "dash", who, face, state()])

    log.append(
        [
            when,
            "walk",
            0,
            start,
            actor,
            cap,
            cap,
            method if cap > pace or method == "escape" else "move",
            state(),
        ]
    )
    if cap > pace:
        dash(0)
    stopped = wear[0] == 5
    if stopped:
        log.append([when, "withdraw", 0, state()])

    def finish(reason, phase):
        return previous | {
            "actions": log,
            "at": when,
            "runner": actor,
            "guard": guard,
            "wear": wear,
            "rush": rush,
            "ticks": ticks,
            "stop": reason,
            "trail": phase,
            "losses": lost,
            "regained": found,
            "help": [a for a in log if a[1] == "spend"],
            "grants": grants,
        }

    pace = speed(wear[1])
    budget = pace * (1 + int(wear[1] < rule.patrol))

    def advance(dst, allowance, searching=False):
        nonlocal guard
        pre = guard
        fee = 0
        while guard < dst:
            step = 10 if guard < sight.GROUND else 5
            if searching:
                log.append([when, "seek", guard, dst, None, fee, allowance])
            if step + fee > allowance:
                break
            guard += 1
            fee += step
            if guard in (66, 67):
                ticks.append(
                    [
                        when,
                        "predators-guard",
                        "move",
                        "street" if guard == 66 else "side",
                    ]
                )
        log.append(
            [
                when,
                "walk",
                1,
                pre,
                guard,
                fee,
                allowance,
                "scan"
                if searching and rule.cautious
                else "dash"
                if fee > pace
                else "move",
                state(),
            ]
        )
        if fee > pace:
            dash(1)
        if wear[1] == 5:
            log.append([when, "withdraw", 1, state()])
        return fee

    before = guard
    fee = advance(actor - 1, budget)
    if wear[1] == 5:
        return finish("both-stopped" if stopped else "clear", "withdrawn")
    if guard + 1 == actor and fee <= pace:
        label = f"watch/rope/grab/{(when - previous['release']) // 6}"
        face = die(seed, n, label)
        held = not save("grip", label, face, 5 - 2 * wear[0], 11)
        log.append([when, "grab", face, held])
        if held:
            return finish("held-after-stop" if stopped else "street-contact", "pursuit")
    if stopped:
        return finish("runner-stopped", "pursuit")
    bend = next((c for c in sight.SIDE if before < c < actor), None)
    if bend is not None and guard + 1 < actor:
        label = f"watch/hide/{when}"
        faces = [die(seed, n, label + "/" + str(j)) for j in (0, 1)]
        mod = 5 - 2 * wear[0]
        total = min(faces) + mod
        ok = save("corner", label, min(faces), mod, 13)
        goal = max(guard, min(bend, 66) if guard < 66 else bend) if ok else None
        if ok and not rule.route:
            goal = guard
        phase = "pursuit" if not ok else "cold" if goal == guard else "search"
        log.append(
            [when, "break", before, guard, actor, faces, total, phase, goal, state()]
        )
        if ok:
            lost += 1
            while guard < goal:
                # Only inspect the already known fork. There is no
                # travel toward a hidden coordinate past that point.
                when += 6
                log.append([when, "walk", 0, actor, actor, 0, 0, "away", state()])
                pace = speed(wear[1])
                budget = pace * (1 + int(not rule.cautious and wear[1] < rule.patrol))
                advance(goal, budget, True)
                if wear[1] == 5:
                    return finish("clear", "withdrawn")
            return finish("clear", "cold")
    return finish("street-contact", "pursuit")
