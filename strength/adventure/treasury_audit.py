"""Independently verify each route and both clocks from the agreed point of departure."""

import heapq
import itertools
from functools import lru_cache

from . import cove_watch_audit as old
from . import grid_audit as geom
from . import grid_policy as grid
from . import treasury_lane as basin
from . import treasury_trials as trials
from .field_profiles import require

ROW = {
    46: (52, 63),
    47: (52, 60),
    48: (51, 57),
    49: (48, 56),
    50: (50, 55),
    51: (50, 55),
    52: (50, 55),
    53: (50, 55),
    54: (51, 55),
}
BLOCK = {(54, 48), (55, 48), (54, 49), (55, 49), (57, 48)}
DOOR = (61, 46)
WEST = (48, 49)
WALK = [(x // 5, y // 5) for x, y, _ in old.LANE]
START = {who: (x, y) for who, x, y, _ in old.OBSERVERS}
PP = {who: passive for who, _, _, passive in old.OBSERVERS}


def p(k):
    return [k[0] * 5, k[1] * 5, 0]


def cells(q):
    grid.consistent(
        len(q) == 3 and not q[2] and all(type(t) is int and t % 5 == 0 for t in q),
        "bad grid point",
    )
    return q[0] // 5, q[1] // 5


def in_room(cell, floor, guide):
    x, y = cell
    return (
        y in ROW
        and ROW[y][0] <= x <= ROW[y][1]
        and (not guide or y <= 49)
        and (floor != "around" or cell not in BLOCK)
    )


def leg(a, b, m, floor, odd, guide):
    if max(abs(a[i] - b[i]) for i in (0, 1)) != 1:
        return
    diag = a[0] != b[0] and a[1] != b[1]
    if diag and max(a[0], b[0]) >= 61:
        return
    if any(not in_room(q, floor, guide) for q in itertools.product(*zip(a, b))):
        return
    step = (
        5
        + (5 if diag and odd and m == "alternating" else 0)
        + (5 if b in BLOCK and floor == "climb" else 0)
    )
    return step, int(m == "alternating" and (odd != diag))


@lru_cache(maxsize=8192)
def path(m, origin, goal, floor, guide=False, obstacles=(), carry=0):
    """Shortest legal walk with a deterministic preference among ties."""
    serial = itertools.count()
    todo = [(0, 0, 0, origin, carry, next(serial), (origin,))]
    used = set()
    while todo:
        length, count, bends, pos, odd, _, trace = heapq.heappop(todo)
        if (pos, odd) in used:
            continue
        used.add((pos, odd))
        if pos == goal:
            return trace
        for dx, dy in itertools.product(range(-1, 2), repeat=2):
            q = pos[0] + dx, pos[1] + dy
            if q in obstacles:
                continue
            cost = leg(pos, q, m, floor, odd, guide)
            if not cost:
                continue
            change = count > 0 and (dx, dy) != (
                pos[0] - trace[-2][0],
                pos[1] - trace[-2][1],
            )
            heapq.heappush(
                todo,
                (
                    length + cost[0],
                    count + 1,
                    bends + int(change),
                    q,
                    cost[1],
                    next(serial),
                    trace + (q,),
                ),
            )
    return None


def advance(m, trace, limit, floor, friends):
    charge = debt = 0
    last = (trace[:1], 0)
    for j, (u, v) in enumerate(itertools.pairwise(trace), 1):
        price = leg(u, v, m, floor, debt, False)
        grid.consistent(price is not None, "wall or unmeasured step")
        charge += price[0]
        debt = price[1]
        if charge > limit:
            break
        if v not in friends:
            last = trace[: j + 1], charge
    return last


def guide_target(m, cell, people, odd, wait, walk=WALK):
    if cell[0] < 48 or cell == WEST:
        return walk[walk.index(cell) - 1], None, False
    index = walk.index(cell) if cell in walk else None
    ordinary = (
        path(m, cell, WEST, "around", True, (), odd)[1]
        if index is None
        else walk[index - 1]
    )
    inner = cell[0] > 61
    visible = tuple(
        q
        for q in people
        if (q[0] >= 60 and q[1] == 46 if inner else q != WEST or ordinary == WEST)
    )
    post = ordinary == WEST and WEST in visible
    candidate = ordinary
    if post or (inner and cell[0] == 62 and visible) or (wait and ordinary in visible):
        candidate = None
    elif not inner:
        avoid = tuple(
            q for q in visible if q[0] < 61 and q != cell and in_room(q, "around", True)
        )
        if index is None or any(q in avoid for q in walk[:index]):
            detour = path(m, cell, WEST, "around", True, avoid, odd)
            candidate = detour[1] if detour else None
    if candidate in visible:
        candidate = None
    decision = None
    if candidate != ordinary:
        decision = dict(
            ordinary=p(ordinary),
            next=p(candidate) if candidate else None,
            visible=list(map(p, visible)),
            **{"from": p(cell)}
        )
    return candidate, decision, post


def observe(m, who, at, seed, point, dc, magic, last):
    heard = (
        last["at"] == at - 6
        and last["key"] in ("step", "lift")
        and last["point"] == p(point)
        and geom.span(geom.diff(p(DOOR), p(point)), m) <= last["audible"]
        and next(v[3] for v in last["senses"] if v[0] == who)
    )
    sees = not magic and point[0] >= 61 and point[1] == 46
    dice = [
        old.die(seed, "inspect/vault/" + who, i, 20)
        for i in range(1, 2 if heard else 3 if sees else 1)
    ]
    return {
        "hears": heard,
        "sees": sees,
        "dice": dice,
        "dc": dc,
        "found": bool(dice) and min(dice) + PP[who] - 10 >= dc,
    }


def guard_turn(m, order, t, job, crew, hero, last, r, expected):
    who = job["id"]
    where = crew[who]
    back = job["state"] == "back"
    goal = START[who] if back else DOOR if job["role"] == "inspect" else WEST
    friends = {pos for w, pos in crew.items() if w != who}
    terrain = order["floor"]
    trail = path(m, where, goal, terrain)
    grid.consistent(trail is not None, "unreachable investigation site")
    route, feet = advance(m, trail, 30, terrain, friends)
    dash = not back and order["speed"] == "rush" and route[-1] != goal
    if dash:
        route, feet = advance(m, trail, 60, terrain, friends)
    collision = hero in route
    if collision:
        route, feet = advance(
            m, route[: route.index(hero)], 60 if dash else 30, terrain, friends
        )
    entry = dict(
        at=t,
        id=who,
        to=p(goal),
        phase=job["state"],
        cells=list(map(p, route)),
        feet=feet,
        hero=p(hero),
        action="dash" if dash else None,
        **{"from": p(where)}
    )
    crew[who] = route[-1]
    if not collision:
        job["due"] += 6
        if route[-1] == goal:
            if back:
                job["state"] = "home"
            elif job["role"] == "exit":
                job["state"] = "post"
            elif not dash:
                entry["action"] = "search"
                entry["check"] = observe(
                    m, who, t, r["seed"], hero, last["dc"], bool(r["paid"]), last
                )
                if not entry["check"]["found"]:
                    job["state"] = "back"
    grid.consistent(
        entry["cells"] == expected["cells"]
        and entry["feet"] == expected["feet"]
        and crew[who] not in friends,
        "unverified movement or end square",
    )
    require(expected == entry, "invalid action or response timing")
    if collision:
        return "occupied", {"at": t, "who": who, "point": p(hero)}
    if entry.get("check", {}).get("found"):
        return "B6", {"at": t, "who": who, "point": p(hero)}
    return None, None


def acoustic(m, r, event, now, point, crew, prev, kind):
    key = "lift" if kind == "take" else "step"
    dice = [old.die(r["seed"], key if key == "lift" else "leave", i, 6) for i in (1, 2)]
    audience = []
    alarm = None
    name = WALK.index(point) if point in WALK else -1
    area = old.state(name, "working") if name >= 0 else "cross"
    for who, loc in crew.items():
        d = geom.span(geom.diff(p(point), p(loc)), m)
        hears = d <= sum(dice) * 5
        view = area != "inside" or loc == DOOR
        cause = None
        if view and not r["paid"] and PP[who] - 5 >= prev["dc"]:
            cause = "passive-sight"
        elif hears and PP[who] >= prev["dc"]:
            cause = "passive-hearing"
        if cause and alarm is None:
            alarm = {
                "who": who,
                "at": now,
                "point": p(point),
                "method": cause,
                "event": key,
                "area": area,
            }
        audience.append([who, d, view, hears, False, cause])
    expected = {
        "area": area,
        "point": p(point),
        "origin": p(point),
        "audible": sum(dice) * 5,
        "dice": dice,
        "at": now,
        "key": key,
        "noise": "lift" if key == "lift" else "leave",
        "senses": audience,
        "magic": bool(r["paid"]),
        "dc": prev["dc"],
    }
    grid.consistent(
        [u[1] for u in audience] == [u[1] for u in event["senses"]],
        "hearing from a stale square",
    )
    require(event == expected, "seen through wall or changed noise")
    return alarm


def position_name(point, walk=WALK, names=old.NAMES):
    if point in walk:
        return names[walk.index(point)]
    return "floor-" + str(point[0] * 5000 + point[1] * 5)


def suffix(mode, ref, case, q, r, base, corrected=False):
    walk, names, bank = (
        (basin.SITES, basin.NAMES, basin.BANK)
        if corrected
        else (WALK, old.NAMES, old.BANK)
    )
    stopped_below = basin.approach(mode, r) if corrected and case != "stay" else None
    order, wait = trials.settings(case)
    require(
        q["policy"]["wait"] == wait
        and q["world"]["situation"]["west"]["response"] == order,
        "sample changed",
    )
    cue = trials.eligible(base)
    report = r["visit"]
    require(report["cue"] == cue, "unqualified second listener")
    empty = {
        "cue": cue,
        "assignments": [],
        "turns": [],
        "decisions": [],
        "alarm": None,
        "contact": None,
    }
    if case == "stay":
        if corrected:
            basin.inspect(q, r, mode, ref)
        else:
            old.replay(mode, ref, q, r)
        require(base == r and report == empty, "active control")
        return
    if cue is None:
        require(base == r, "response without independent cue")
        return
    at = cue["when"]
    due = at + 6 + order["delay"]
    log = r["log"]
    previous = base["log"]
    require(
        all(
            r[k] == base[k]
            for k in (
                "initial",
                "rankEligible",
                "faults",
                "gift",
                "debits",
                "after",
                "paid",
                "con",
                "seed",
                "label",
                "night",
            )
        )
        and at < r["night"]
        and not r["faults"],
        "changed fire, payment or actor",
    )
    require(
        all(
            log[k] == previous[k]
            for k in ("signals", "looks", "west", "opened", "veil", "pending")
        ),
        "different attempt",
    )
    for x, y in [
        (r["receipts"], base["receipts"]),
        (r["stats"], base["stats"]),
        (log["mapLog"], previous["mapLog"]),
    ]:
        require(
            [u for u in x if u[0] <= at] == [u for u in y if u[0] <= at],
            "different prefix",
        )
    require(
        [v for v in log["contacts"] if v["at"] <= at]
        == [v for v in previous["contacts"] if v["at"] <= at],
        "earlier guard reaction",
    )
    if r["end"] == at:
        require(r == base, "changed before first response")
        return
    old.road(r)
    steps = [v for v in r["receipts"] if v[0] > at]
    records = [v for v in log["mapLog"] if v[0] > at]
    signals = [z for z in log["contacts"] if z["at"] > at]
    last = next(v for v in reversed(log["contacts"]) if v["at"] == at)
    require(
        last["point"] == p(walk[-1])
        and last["key"] == "step"
        and last["area"] == "inside",
        "no chamber entry",
    )
    crew = dict(START)
    chosen = cue["eligible"][: 2 if order["staff"] == "pair" else 1]
    jobs = [
        {
            "id": name,
            "role": "exit" if i else "inspect",
            "state": "out",
            "due": due,
            "origin": p(crew[name]),
        }
        for i, name in enumerate(chosen)
    ]
    turns = list(report["turns"])
    decisions = []
    point = walk[-1]
    taken = False
    stop = None
    blocked = seen = alarm = None
    times = [v for v in r["stats"] if v[0] > at]
    require(
        times
        and [v[0] for v in times] == list(range(at + 6, r["end"] + 1, 6))
        and times[-1][0] == r["end"] < r["night"],
        "unexplained time",
    )
    for t, ft, maximum in times:
        require(stop is None and maximum == 30, "extra action after stopping")
        if point[0] >= 47 and (point not in walk or walk.index(point) >= bank):
            for job in jobs:
                if job["state"] in ("post", "home") or job["due"] > t:
                    continue
                require(t == job["due"] and turns, "skipped response turn")
                stop, event = guard_turn(
                    mode, order, t, job, crew, point, last, r, turns.pop(0)
                )
                if stop:
                    if stop == "B6":
                        seen = event
                    else:
                        blocked = event
                    break
        feet = debt = 0
        item = False
        for _ in range(13):
            if stop:
                break
            if taken and point == walk[0]:
                stop = "returned"
                break
            before = position_name(point, walk, names)
            changes = []
            arg = None
            if not taken:
                if not item:
                    action, channel, arg = "stow", "free", "rogue-tools"
                    item = True
                else:
                    action, channel, arg = "take", "main", "B6-gem"
                    taken = True
                    changes = [[arg, before, before, None, old.G]]
            else:
                target, d, post = guide_target(
                    mode, point, tuple(crew.values()), debt, wait, walk
                )
                if d:
                    decisions.append(dict(d, at=t))
                if target is None:
                    if post:
                        stop = "exit-posted"
                    break
                if (
                    point[0] >= 48
                    and point[1] <= 49
                    and target[0] >= 48
                    and target[1] <= 49
                ):
                    cost = leg(point, target, mode, "around", debt, True)
                    grid.consistent(cost is not None, "guide crossed a wall")
                    fee, odd = cost
                else:
                    dx = geom.diff(p(point), p(target))
                    grid.consistent(max(map(abs, dx)) == 5, "nonadjacent retreat")
                    diagonal = mode == "alternating" and sum(n != 0 for n in dx) > 1
                    fee, odd = 5 + 5 * int(debt and diagonal), debt ^ int(diagonal)
                if feet + fee > maximum:
                    break
                grid.consistent(
                    target not in crew.values(), "guide entered an occupied space"
                )
                feet += fee
                debt = odd
                point = target
                action, channel, arg = (
                    "move",
                    "movement",
                    position_name(point, walk, names),
                )
                changes = [
                    [old.G, before, arg, None, None],
                    ["B6-gem", before, arg, old.G, old.G],
                ]
            require(steps and records, "missing time or action")
            act = steps.pop(0)
            token = act[2]
            require(
                act == [t, old.G, token, action, channel, arg, None, changes]
                and records.pop(0)
                == [
                    t,
                    walk.index(point) if point in walk else -1,
                    action,
                    token,
                    channel,
                ],
                "different guide decision",
            )
            if (
                stopped_below
                and point in walk
                and (t, walk.index(point)) == stopped_below[:2]
            ):
                stop = stopped_below[2]
            if action != "stow" and (point not in walk or walk.index(point) >= bank):
                require(signals, "omitted sensing")
                event = signals.pop(0)
                alarm = acoustic(mode, r, event, t, point, crew, last, action)
                last = event
                if alarm:
                    stop = "B6"
        else:
            raise ValueError("unbounded turn")
        grid.consistent(feet == ft, "changed movement cost")
    require(
        not turns
        and report["assignments"] == jobs
        and report["alarm"] == seen
        and report["contact"] == blocked,
        "changed investigation result",
    )
    require(
        report["decisions"] == decisions and not steps and not records and not signals,
        "unearned detour or extra receipt",
    )
    require(
        r["stop"] == stop
        and log["contact"] == (stop if stop in ("B1", "B2", "B6", "occupied") else None)
        and log["alarm"] == alarm
        and r["guide"] == position_name(point, walk, names),
        "wrong stopping point",
    )
    require(
        len({v[2] for v in r["receipts"]}) == len(r["receipts"]), "reused action id"
    )
    require(
        r["gem"]
        == {
            "id": "B6-gem",
            "kind": "item",
            "at": position_name(point, walk, names) if taken else "B6-room",
            "holder": old.G if taken else None,
            "zone": None if taken else "B6-room",
        },
        "invented custody",
    )
