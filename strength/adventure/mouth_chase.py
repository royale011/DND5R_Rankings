"""How much of a retreat assumes the two H8 goblins defend the summit?

Stop at the first possible change of contact. Never replace the outcome
with a free attack or the players' controller with an omniscient one.
"""

import gzip
import heapq
import itertools
import json
from collections import Counter, defaultdict
from functools import lru_cache

from . import grid_policy as grids
from . import mouth_proof as proof
from . import mouth_witness as witness
from . import niche_proof as room
from . import turn_tables as tab
from .branch_evidence import floor
from .chain_catalog import require
from .cordon_grants import roll
from .validation import digest


@lru_cache(512)
def approach(tiles, origin, grid):
    # Both neighbouring cells must be open on this short route. No
    # shortcut through a wall or a fire. Moving through an ally is legal.
    tiles = tiles - {room.FIRE}
    todo = [(0, 0, (origin,))]
    seen = set()
    while todo:
        spent, parity, path = heapq.heappop(todo)
        p = path[-1]
        if (p, parity) in seen:
            continue
        seen.add((p, parity))
        if p == room.MOUTH:
            return spent, path
        i, j = p
        for x, y in itertools.product((-1, 0, 1), repeat=2):
            if not (x or y) or not {(i + x, j + y), (i + x, j), (i, j + y)} <= tiles:
                continue
            diag = int(bool(x * y) and grid == "alternating")
            heapq.heappush(
                todo,
                (
                    spent + 5 * (1 + diag * parity),
                    parity ^ diag,
                    (*path, (i + x, j + y)),
                ),
            )
    return None


def audit(grid, _, data):
    if data is None:
        return
    start, cost, path, tiles, distance = data
    grids.consistent(
        path[0] == start
        and path[-1] == room.MOUTH
        and set(path) <= tiles
        and room.FIRE not in path,
        "false opening",
    )
    diagonals = 0
    for (a, b), (c, d) in itertools.pairwise(path):
        grids.consistent(
            max(abs(a - c), abs(b - d)) == 1
            and {(a, d), (c, b)} <= tiles - {room.FIRE},
            "corner",
        )
        diagonals += int(a != c and b != d)
    grids.consistent(
        cost == 5 * (len(path) - 1 + (diagonals // 2 if grid == "alternating" else 0))
        and cost >= room.length(grid, start, room.MOUTH)
        and distance in range(5, 26, 5),
        "wrong chase distance",
    )


def shift(h, seat, start):
    order = h["sequence"]["ids"]
    require(
        order.count(seat) == 1 and len(set(order)) == len(order),
        "pursuer outside initiative",
    )
    rd = h["rd"]
    n = h["ord"]
    origin = start + 6 * (rd - 1)
    require(
        h["sequence"]["r"] == rd - int(h["phase"] == "round")
        and h["clock"] == origin + 6 * max(n, 0) // len(order),
        "lost initiative",
    )
    idx = order.index(seat)
    return origin + 6 * (idx < n) + 6 * idx // len(order), idx


def earliest(shaft, trace, h, entry):
    """Optimistic bound only. No serial wait, enough space below to clear.
    An active climber may Dash on the next own turn. Preserve any 10 min
    obligation. Do not use this bound to replace the route or settle HP.
    """
    paying = {m["id"]: m for m in trace if m["type"] == "back-foot"}
    clocks = []
    for p in shaft["order"]:
        if p["reached"]:
            continue
        at, ordinal = shift(h, proof.PEOPLE.index(p["id"]), entry)
        reason = paying[p["id"]]["reason"]
        require(2 * (30 - p["depth"]) <= 60, "more movement needed")
        end = p["due"] if p["due"] is not None else at + 600 * int(reason == "slow")
        require(end >= h["clock"], "overdue progress")
        clocks.append((end, ordinal))
    return max(clocks, default=(h["clock"], -1))


def observe(x, h, tiles):
    q = x["q"]
    entry = room.entry(x)[0]
    shaft = x["chiefState"]["exit"]
    require(
        h["clock"] == shaft["at"] and all(v["dead"] for v in h["upper"]),
        "continued combat",
    )
    tail = min(shaft["order"], key=lambda v: v["depth"])
    event = next(
        (t for t in x["trace"] if t["type"] == "back-foot" and t["id"] == tail["id"]),
        None,
    )
    require(bool(event) != tail["reached"], "missing return")
    waits = [
        t
        for t in x["trace"]
        if t["type"] == "back-foot" and t["reason"] in ("slow", "ongoing")
    ]
    first = next(
        (t["time"] for t in x["trace"] if t["type"] == "cleared-side-passage"), None
    )
    fastEnd, _ = earliest(shaft, x["trace"], h, entry)
    settled = bool(x["cargo"] and x["cargo"] <= shaft["at"])
    row = {
        "exit": shaft["at"],
        "fastEnd": fastEnd,
        "front": tail["id"],
        "depth": tail["depth"],
        "reason": event["reason"] if event else "clear",
        "begin": event["begin"] if event else "",
        "end": event["time"] if event else "",
        "away": first or "",
        "slow": int(bool(waits)),
        "laterCargo": int(bool(x["cargo"]) and not settled),
        "prior": int(settled),
        "stamp": digest(h),
        "post": json.dumps(h, sort_keys=True, separators=(",", ":")),
    }
    candidates = []
    for g in h["guards"]:
        if g["kind"] != "Goblin":
            continue
        require(
            g["hp"] > 0 and g["speed"] == 30 and g["id"] in room.HOME, "changed guard"
        )
        pos = tuple(g["xy"])
        if not (g["seenAttack"] or room.sight(tiles, pos, room.MOUTH)):
            continue
        route = approach(tiles, pos, q["grid"])
        if not route:
            continue
        cost, path = route
        when, idx = shift(h, g["seat"], entry)
        # Choose a sentry without any knowledge of a target's height,
        # health, later skill rolls, or whether the wagon has arrived.
        candidates.append((cost, when, idx, g["id"], path))
    empty = {
        "actor": "",
        "steps": "",
        "walk": "",
        "climb": "",
        "turn": "",
        "climbDie": "",
        "swing": "",
        "solo": "",
        "asap": 0,
        "parallel": 0,
        "fast": 0,
        "below": "",
        "queue": 0,
        "late": 0,
        "reach": 0,
        "live": 0,
    }
    if not candidates or not event:
        return row | empty, None
    cost, when, idx, who, path = min(candidates)
    depth = tail["depth"] - 5
    # A dash can cross an ally at the rim but cannot end on that
    # square. If the full approach costs >60 ft, pay all horizontal
    # movement and stop at a free 5 ft rung before continuing.
    fee = cost + depth * 2
    require(depth >= 5 and cost <= 50 and fee <= 90, "pursuit outside short route")
    first_leg = min(depth // 5, (60 - cost) // 10)
    require(first_leg > 0, "no intermediate hold")
    swing = when + 6 * (int(fee > 30) + int(2 * depth - 10 * first_leg > 30))
    nextTurn, person = shift(h, proof.PEOPLE.index(tail["id"]), entry)
    immediate = (swing, idx) < (nextTurn, person)
    die = roll(q["seed"], 20, "crag-deal", "shaft", "down", who, 1)
    # The 10-minute check fixes elapsed time, not the climber's
    # intermediate square. Keep that separate from the stationary queue.
    delayed = swing + 6
    queue = delayed < event["begin"] and tail["due"] is None
    late = (
        delayed < event["time"] and not queue and event["reason"] in ("slow", "ongoing")
    )
    # Time to threaten a position 5 ft above the base in a vacant
    # shaft. This cannot establish where a struggling climber is.
    below = (
        when + 6 + 6 * int(cost + 50 > 30) + 6 * int(50 - 10 * ((60 - cost) // 10) > 30)
    )
    parallel = below < fastEnd
    return row | {
        "actor": who,
        "steps": json.dumps(path, separators=(",", ":")),
        "walk": cost,
        "climb": depth * 2,
        "turn": when,
        "climbDie": die,
        "swing": swing,
        "solo": nextTurn,
        "asap": int(immediate and not tail["due"]),
        "below": below,
        "parallel": int(parallel),
        "fast": int(parallel and die - 1 >= 10),
        "queue": int(queue),
        "late": int(late),
        "reach": int(queue or late),
        "live": int((queue or late) and die - 1 >= 10),
    }, (path[0], cost, path, tiles, depth)


def collect(home, root):
    rows = []
    maps = {}
    checks = defaultdict(dict)
    for c, folder, orig, path, arms in witness.cases(home, root):
        if folder.name not in maps:
            maps[folder.name] = frozenset(floor(root, folder.name))
        reference = json.loads(gzip.decompress(orig.read_bytes()))
        extra = json.loads(gzip.decompress(path.read_bytes()))
        require(set(extra) == set(arms), "missing witness")
        for mode in arms:
            x = extra[mode]
            h = x.pop("lastLook")
            require(x == reference[mode], "observer changed history")
            row, geo = observe(x, h, maps[folder.name])
            items = {
                k: c[k]
                for k in (
                    "study",
                    "group",
                    "leaf",
                    "seed",
                    "grid",
                    "level",
                    "side",
                    "face",
                )
            }
            rows.append(items | {"mode": mode, "observer": folder.name} | row)
            key = tuple(c[t] for t in ("study", "level", "seed", "side", "face")) + (
                mode,
            )
            require(key not in checks[c["grid"]], "duplicate pursuit")
            checks[c["grid"]][key] = geo
    keys = set().union(*(d.keys() for d in checks.values()))
    ruler = grids.choose(
        {g: {k: checks[g].get(k) for k in keys} for g in grids.MODES}, audit
    )
    return rows, ruler


def summarize(rows, records):
    registry = {
        (v["study"], v["leaf"], v["mode"]): v for v in records if int(v["returner"])
    }
    result = defaultdict(Counter)
    fields = (
        "n",
        "asap",
        "parallel",
        "fast",
        "queue",
        "late",
        "reach",
        "live",
        "slow",
        "laterCargo",
        "prior",
        "safe",
        "safeReach",
        "safeLive",
        "safeFast",
        "cargoReach",
        "cargoLive",
        "cargoFast",
    )
    for t in rows:
        v = registry.pop((t["study"], t["leaf"], t["mode"]))
        w = tab.dose(v["face"])
        require(
            t["face"] == v["face"]
            and int(v["slowHome"]) == int(t["slow"])
            and int(v["cargo"]) == int(t["prior"]) + int(t["laterCargo"]),
            "wrong return",
        )
        if v["study"] != "base":
            continue
        group = result[v["level"], v["grid"], v["side"], v["mode"]]
        group["n"] += w
        for k in fields[1 : fields.index("safe")]:
            group[k] += w * int(t[k])
        group["safe"] += w * int(v["safe"])
        for m in ("reach", "live", "fast"):
            group["safe" + m.title()] += w * int(t[m]) * int(v["safe"])
            group["cargo" + m.title()] += w * int(t[m]) * int(t["laterCargo"])
    require(not registry, "unchecked return")
    return [
        dict(level=l, grid=g, side=s, mode=m, **tab.counts(a, fields))
        for (l, g, s, m), a in sorted(result.items())
    ]
