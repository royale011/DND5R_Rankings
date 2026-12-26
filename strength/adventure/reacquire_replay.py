"""Follow a paid V12 release into the street without a fresh turn or a fresh chase budget."""

from . import night_grid as g
from . import watchhouse_street as old
from .chain_catalog import require
from .museum_floor import die
from .reacquire_sight import END, GROUND, RIM, SIDE, Trail, visible


def carry_in(x):
    # The hero has already declared the Dash which got them to the lip.
    # Wear for that last Dash belongs at the end of the whole move.
    steps = x["steps"]
    require(x["reached"] and x["idx"] == RIM, "no actual release")
    last = max(i for i, r in enumerate(steps) if r[1] == "move")
    move = steps[last]
    speed = [0, 0]
    spent = [0, 0]
    for e in steps[:last]:
        if e[1] == "wear":
            speed[e[2]] = e[4]
        if e[1] == "move":
            spent[0] += int(e[-1] == "dash")
        if e[1] == "follow":
            spent[1] += int(e[4] > e[5])
    require(
        move[3] == RIM and move[0] + 6 == x["end"] and move[5] <= move[4],
        "invalid handoff",
    )
    return speed, spent, move


def segment(x, extra, layout="blocks"):
    require(extra in (0, 1, 2), "unregistered city blocks")
    base = old.path(x)
    require(len(base) == END + 1, "route mismatch")
    require(layout in ("blocks", "open", "bend"), "unknown cover")
    if extra and layout != "blocks":
        a, b, h = base[-1]
        dist = extra * (END - GROUND)
        if layout == "open":
            return base + g.steps(base[-1], (a + dist, b, h))[1:], SIDE
        half = dist // 2
        return base + g.steps(
            base[-1], (a + half, b, h), (a + half, b + dist - half, h)
        )[1:], (*SIDE, END + half)
    span = END - GROUND
    line = base
    for _ in range(extra):
        offset = tuple(a - b for a, b in zip(line[-1], base[GROUND], strict=True))
        line += tuple(
            tuple(a + d for a, d in zip(c, offset, strict=True))
            for c in base[GROUND + 1 :]
        )
    side = tuple(c + j * span for j in range(extra + 1) for c in SIDE)
    return line, side


def chase(seed, n, alt, plan, x, hero, rule, *, extra=0, layout="blocks"):
    line, side = segment(x, extra, layout)
    limit = len(line) - 1
    fatigue, dashes, last = carry_in(x)
    gap = line.index(x["loc"]["tail"])
    release = x["end"]
    t = release
    stage = 0
    runner = RIM
    log = []
    ticks = []
    trail = Trail()
    hold = False
    escapes = 0
    ground = None
    earlier = x["spentV13"] or bool(x["spent"])
    available = 1 if plan == "grasp" and not earlier else 0
    grants = 0
    used = []

    def offer():
        nonlocal available, grants
        # Planned call with a free view from the base. One new
        # gift at most. The runner signals that the earlier die is gone.
        if not rule.extra or grants or available or runner > 72:
            return
        low = 54 if rule.allow == "line" else GROUND
        if low <= runner <= 72:
            available = 2
            grants = 1
            foot = line[GROUND]
            bard = (foot[0], foot[1] - 1, foot[2])
            dist = g.lane.span(bard, line[runner], alt)
            require(0 < dist <= 60, "out of reach")
            log.append([t, "give", runner, dist, rule.allow])

    def save(kind, label, face, bonus, dc):
        nonlocal available
        ok = face + bonus >= dc
        if ok or not available:
            return ok
        if kind != "grip" and rule.gift not in ("early", kind):
            return False
        if available == 1 and t >= 9006:
            return False
        target = "night/bardic/three" if available == 1 else "trail/street/three"
        d6 = die(seed, n, target, 6)
        ok = face + bonus + d6 >= dc
        spent = [t, "spend", available, kind, label, face, bonus, dc, d6, ok]
        log.append(spent)
        used.append(spent)
        available = 0
        return ok

    masked = False
    waiting = False

    def state():
        return [*dashes, *fatigue]

    def finish(reason):
        return {
            "stop": reason,
            "at": t,
            "release": release,
            "runner": runner,
            "guard": gap,
            "ground": ground,
            "wear": fatigue,
            "rush": dashes,
            "ticks": ticks,
            "actions": log,
            "help": used,
            "grants": grants,
            "trail": trail.mode,
            "losses": trail.breaks,
            "regained": trail.resumed,
            "holds": escapes,
        }

    def dash(w):
        dashes[w] += 1
        con = 1 if w else hero["con"]
        mod = 1 if w else hero["conSave"]
        face = None
        if dashes[w] > 3 + con:
            face = die(seed, n, f"aid/chase/{w}/con/{dashes[w]}")
            bonus = mod - 2 * fatigue[w]
            succeed = (
                face + bonus >= 10
                if w
                else save("save", f"aid/chase/0/con/{dashes[0]}", face, bonus, 10)
            )
            fatigue[w] += int(not succeed)
        log.append([t, "dash", w, face, state()])

    def defend(label, bonus):
        roll = die(seed, n, label)
        return roll, save("grip", label, roll, bonus - 2 * fatigue[0], 11)

    def observe(where, who):
        nonlocal masked
        # The geometry layer supplies observations, not directions
        # through an unobserved fork.
        if (
            trail.mode not in ("pursuit", "search")
            or masked
            or not visible(where, who, rule, side)
        ):
            return False
        if trail.observe(who):
            log.append([t, "found", where, who, state()])
            return True
        return False

    def lose(when, before, after, where):
        nonlocal masked
        # A contested grab and a turn fully in sight are not opportunities.
        if trail.mode != "pursuit" or where - after <= 1:
            return
        turns = [c for c in (40, RIM, *side) if before < c < where]
        if not turns:
            return
        rolls = [die(seed, n, f"watch/hide/{when}/{j}") for j in range(2)]
        value = min(rolls) + hero["stealth"] - 2 * fatigue[0]
        success = value > 12
        if not success and where > GROUND and any(c in side for c in turns):
            success = save(
                "corner",
                f"watch/hide/{when}",
                min(rolls),
                hero["stealth"] - 2 * fatigue[0],
                13,
            )
        if success:
            # The hidden runner is no longer assumed to remain on
            # the modeled street past a genuine fork.
            fork = next((c for c in turns if c in side and c >= rule.branch), None)
            masked = fork is not None
            if masked and after < rule.branch:
                fork = rule.branch
            trail.lost(after, rule, fork=fork)
        log.append(
            [
                when,
                "break",
                before,
                after,
                where,
                rolls,
                value,
                trail.mode,
                trail.goal,
                state(),
            ]
        )

    def cross(w, begin, end, paid, allowed, action):
        log.append([t, "walk", w, begin, end, paid, allowed, action, state()])
        for idx, room in (
            (35, "pane"),
            (41, "roof"),
            (42, "rim"),
            (48, "line"),
            (66, "street"),
            (67, "side"),
        ):
            if begin < idx <= end:
                ticks.append(
                    [t, "three" if w == 0 else "predators-guard", "move", room]
                )

    # A possibly lost turn ending just outside the skylight. This
    # observation precedes the final already-paid move from there.
    prev = next(e for e in reversed(x["steps"]) if e[1] == "follow")
    if last[2] > 40:
        require(prev[0] + 6 == last[0] and line[gap] == prev[3], "wrong prior guard")
        lose(prev[0], line.index(prev[2]), gap, last[2])
    if rule.watch_from_roof:
        trail.mode = "cold"
    while t < 21600:
        before = gap
        high = runner
        new_lock = False
        if stage == 0:
            for point in range(last[2], RIM + 1):
                new_lock = observe(gap, point) or new_lock
        else:
            new_lock = observe(gap, runner)
        if hold:
            escapes += 1
            face, saved = defend(f"watch/rope/free/{escapes}", hero["escape"])
            hold = not saved
            log.append([t, "escape", face, saved])
            if hold:
                return finish("contested")
            action = "escape"
        elif not stage:
            action = last[-1]
        elif masked:
            action = "away"
        else:
            # The quarry cannot see a successful secret check. Keep
            # moving until sheltered or a visible stop, not until the
            # simulation decides the guard is no longer tracking them.
            action = "dash" if fatigue[0] < rule.pace else "move"
        pace = 30 - 5 * fatigue[0]
        allowed = last[4] - last[5] if not stage else pace * (1 + (action == "dash"))
        if action == "away":
            allowed = 0
        paid = 0
        while runner < limit:
            cost = g.cost(line[runner : runner + 2], alt)
            if paid + cost > allowed:
                break
            runner += 1
            paid += cost
            new_lock = observe(gap, runner) or new_lock
        cross(0, high, runner, paid, allowed, action)
        if runner >= GROUND and ground is None:
            ground = t
        if action == "dash" and (not stage or paid > pace):
            if not stage or trail.mode not in ("withdrawn", "cold"):
                dash(0)
            else:
                log.append([t, "outside", 0, state()])
        if not stage:
            earlier_wear = next(
                (
                    e[4]
                    for e in x["steps"]
                    if e[1] == "wear" and e[0] == last[0] and e[2] == 0
                ),
                None,
            )
            require(
                earlier_wear is None or fatigue[0] == earlier_wear, "reset at release"
            )
        stopped = fatigue[0] >= 5
        if stopped:
            log.append([t, "withdraw", 0, state()])
            if not rule.admit:
                return finish("runner-stopped")
        if rule.allow != "late":
            offer()
        if trail.mode in ("cold", "withdrawn"):
            if ground is not None:
                return finish("clear")
        else:
            paid = 0
            pace = 30 - 5 * fatigue[1]
            scanning = rule.cautious and trail.mode == "search"
            budget = pace if scanning or fatigue[1] >= rule.patrol else pace * 2
            waiting = False
            while trail.mode in ("search", "pursuit"):
                if trail.mode == "search":
                    log.append([t, "seek", gap, trail.goal, trail.seen, paid, budget])
                    if gap == trail.goal:
                        trail.inspect(gap, rule)
                        if trail.mode == "cold":
                            break
                if trail.mode == "pursuit" and gap >= runner - 1:
                    break
                if (
                    not rule.shared
                    and gap == RIM
                    and visible(gap, runner, rule, side)
                    and not masked
                    and runner < GROUND
                ):
                    waiting = True
                    break
                cost = g.cost(line[gap : gap + 2], alt)
                if paid + cost > budget:
                    break
                gap += 1
                paid += cost
                new_lock = observe(gap, runner) or new_lock
                if trail.mode == "search":
                    trail.inspect(gap, rule)
            verb = (
                "scan"
                if scanning
                else "dash"
                if paid > pace
                else "wait"
                if waiting
                else "move"
            )
            cross(1, before, gap, paid, budget, verb)
            if paid > pace:
                dash(1)
            if fatigue[1] >= 5:
                trail.mode = "withdrawn"
                log.append([t, "withdraw", 1, state()])
            if (
                trail.mode == "pursuit"
                and gap + 1 == runner
                and paid <= pace
                and not scanning
                and not waiting
            ):
                if RIM <= gap < GROUND:
                    return finish("rope-contact")
                face, saved = defend(f"watch/rope/grab/{stage}", max(hero["saves"]))
                hold = not saved
                log.append([t, "grab", face, hold])
            if rule.allow == "late":
                offer()
            if stopped:
                if hold:
                    return finish("held-after-stop")
                if fatigue[1] >= 5:
                    return finish("both-stopped")
                if trail.mode != "cold":
                    return finish("runner-stopped")
            if not hold and not new_lock:
                lose(t, before, gap, runner)
            if trail.mode in ("cold", "withdrawn") and ground is not None:
                return finish("clear")
        if stopped and ground is None:
            return finish("rope-stopped")
        if runner == limit and not (trail.mode == "search" and masked):
            return finish("street-contact")
        stage += 1
        t += 6
    return finish("deadline")
