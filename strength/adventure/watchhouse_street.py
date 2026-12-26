"""Chase after release. Preserve actual movement, hidden corners and both fatigue accounts."""

import itertools

from . import night_grid as g
from . import night_rope as rope
from . import support_aisle as aisle
from .chain_catalog import require
from .museum_floor import die
from .validation import digest

MODES = ("turn", "end", "lane", "seen", "pace", "post")
RIM = 47
GROUND = 66
CORNERS = (17, 25, 31, 34, 40, 47, 72, 80, 90, 98)


def path(v):
    cells = tuple(e.to for e in aisle.course(bool(v["spot"])))
    x, y, z = g.GROUND
    require(cells[RIM - 1] == g.EDGE and cells[GROUND - 1] == g.GROUND, "drop")
    return (
        (None,)
        + cells
        + g.steps(
            g.GROUND,
            (x + 6, y, z),
            (x + 6, y + 8, z),
            (x + 16, y + 8, z),
            (x + 16, y + 16, z),
            (x + 28, y + 16, z),
        )[1:]
    )


def screen(start, finish, target, policy):
    # Include cells one passed while moving. Being grabbed is not
    # escape. Compare to only looking at the two end positions.
    brief = any(start < c < target for c in CORNERS)
    ends = any(finish < c < target for c in CORNERS)
    if policy in ("lane", "pace"):
        return any(start < c < target for c in CORNERS if c > GROUND)
    if policy == "end":
        return ends
    if policy in ("seen", "post"):
        return False
    return brief


def play(seed, n, alt, v, hero, policy):
    require(v["reached"] and policy in MODES, "no release")
    line = path(v)
    release = v["end"]
    gap = line.index(v["loc"]["tail"])
    ticks = []
    log = []
    wear = [0, 0]
    rush = [0, 0]
    chasing = True
    runner = RIM
    target = 0
    first = None

    # Approach up to and including the actual move to the edge.
    # Reuse each turn's exposure in every policy.
    def lost(t, before, after, at):
        nonlocal chasing
        if not chasing or at - after <= 1 or not screen(before, after, at, policy):
            return
        faces = [die(seed, n, f"watch/hide/{t}/{j}") for j in range(2)]
        check = min(faces) + hero["stealth"] - 2 * wear[0]
        chasing = check <= 12
        log.append([t, "break", before, after, at, faces, check, not chasing])

    for e in v["steps"]:
        t, k, *a = e
        if k == "wear":
            wear[a[0]] = a[2]
        if k == "move":
            target = a[1]
            rush[0] += int(e[-1] == "dash")
            if target == RIM:
                first = a[2] - a[3]
        if k == "follow":
            rush[1] += int(a[2] > a[3])
            if target > 17 and a[0] in line:
                # Only the open route that cleared all fixed posts
                # is in scope. Contact and control end this escape test.
                before, after = line.index(a[0]), line.index(a[1])
                if target >= 41 and after < target - 1:
                    lost(t, before, after, target)
    require(
        first is not None and 0 <= first <= 60 and 31 <= gap < RIM, "last paid turn"
    )
    if not chasing:
        # Rewind no position, including the sentry's. The recorded turn
        # already ended. The sentry will not receive a new pursuit action.
        require(v["steps"][-1][1] in ("move", "wear"), "bad stop")
    hold = False
    t = release
    ground = None
    tries = 0
    stage = 0

    def finish(reason):
        return {
            "stop": reason,
            "at": t,
            "ticks": ticks,
            "actions": log,
            "wear": wear,
            "rush": rush,
            "ground": ground,
            "runner": runner,
            "guard": gap,
            "release": release,
            "policy": policy,
        }

    def advance(w, a, limit, budget):
        who = "three" if w == 0 else "predators-guard"
        dest, paid = rope.advance(line[: limit + 1], a, budget, alt)
        log.append([t, "advance", w, a, dest, paid, budget])
        for i, name in (
            (35, "pane"),
            (41, "roof"),
            (42, "rim"),
            (48, "line"),
            (66, "street"),
            (67, "side"),
        ):
            if a < i <= dest:
                ticks.append([t, who, "move", name])
        return dest, paid

    def exert(w, con, save):
        rush[w] += 1
        if rush[w] > 3 + con:
            check = die(seed, n, f"aid/chase/{w}/con/{rush[w]}")
            wear[w] += int(check + save - 2 * wear[w] < 10)
            log.append([t, "wear", w, check, wear[w]])

    if policy == "post":
        chasing = False
    while t < 21600:
        action = "dash" if chasing else "walk"
        if hold:
            tries += 1
            face = die(seed, n, f"watch/rope/free/{tries}")
            hold = face + hero["escape"] - 2 * wear[0] < 11
            log.append([t, "escape", face, not hold])
            if hold:
                return finish("contested")
            action = "escape"
        if policy == "pace" and wear[0] >= 3 and action == "dash":
            action = "walk"
        pace = 30 - 5 * wear[0]
        budget = first if not stage else pace * (2 if action == "dash" else 1)
        runner, cost = advance(0, runner, len(line) - 1, budget)
        if ground is None and runner >= GROUND:
            ground = t
        if stage and action == "dash" and cost > pace:
            exert(0, hero["con"], hero["conSave"])
        if wear[0] >= 5:
            return finish("runner-stopped")
        if chasing:
            before = gap
            pace = 30 - 5 * wear[1]
            gap, paid = advance(1, gap, runner - 1, pace * 2)
            if paid <= pace and gap + 1 == runner:
                # A guard must be able to keep a grip while controlling
                # another climber. Do not silently grant or deny one.
                if RIM < gap < GROUND:
                    return finish("rope-contact")
                face = die(seed, n, f"watch/rope/grab/{stage}")
                hold = face + max(hero["saves"]) - 2 * wear[0] < 11
                log.append([t, "grab", face, hold])
            if paid > pace:
                exert(1, 1, 1)
            if wear[1] >= 5:
                chasing = False
            if not hold:
                lost(t, before, gap, runner)
        if not chasing and ground is not None:
            return finish("clear")
        if runner == len(line) - 1:
            return finish("street-contact")
        t += 6
        stage += 1
    return finish("deadline")


def extend(request, r):
    e = request["expedition"]
    old = e["night"]
    steps = old["steps"] + r["ticks"]
    require(
        e["cut"] == r["release"]
        and all(a[0] <= b[0] for a, b in itertools.pairwise(steps)),
        "wrong schedule",
    )
    return request | {
        "expedition": e
        | {
            "night": old
            | {
                "steps": steps,
                "response": r["stop"],
                "until": r["at"],
                "trace": digest([old["trace"], steps, r["at"], r["stop"]]),
            }
        }
    }
