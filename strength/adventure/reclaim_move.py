"""A witnessed round trip from L27 to the cave beyond L16, before taking the piece.
The single belay line is recovered. Cached remains are not living passengers.
"""

from dataclasses import dataclass
from functools import lru_cache
from itertools import pairwise, product
from math import ceil

from .burden_sheets import MASS, kit
from .chain_catalog import require
from .choice_battle import MOUTH, SITES
from .choice_climb import LUGGAGE
from .choice_giant import verify_geometry
from .fort_map import neighbours, travel
from .grid_policy import MODES, choose, consistent
from .ironrot_grid import gap
from .landro_return import Opening, Stream
from .reclaim_scene import dead, settle

LIP = (1, 42)
DEPTH = 70
ROPE = 1000
# Cave cells past the L16 rubble. Do not occupy the escape path.
CACHE = ((-35, 5, 0), (-40, 5, 0), (-45, 5, 0))


@lru_cache(None)
def walk(mode, a, b):
    if a == b:
        return (a,), 0
    choices = []
    import heapq

    queue = [(0, (a,), 0)]
    seen = set()
    while queue:
        cost, path, parity = heapq.heappop(queue)
        v = path[-1]
        if (v, parity) in seen:
            continue
        if v == b:
            choices.append((cost, path))
            break
        seen.add((v, parity))
        for u, _, _, _ in neighbours(v, 1, MOUTH):
            extra, n = travel(mode, (v, u), carry=parity, floor=MOUTH)
            heapq.heappush(queue, (cost + extra, (*path, u), n))
    require(choices, "unreachable shaft")
    cost, path = min(choices)
    return path, cost


def audit(mode, key, row):
    if key == "chute":
        cells, prices = row
        require(
            cells[0] == (0, 0, 70) and cells[14] == (0, 0, 0) and tuple(cells[21:]) == CACHE, "wrong landing"
        )
        consistent(prices == [5] * 23, "shaft or cave step")
        return
    (a, b) = key
    path, cost = row
    require(a == path[0] and b == path[-1] and set(path) <= MOUTH, "off map")
    diagonal = 0
    for (x, y), (u, v) in pairwise(path):
        require(max(abs(u - x), abs(v - y)) == 1 and {(x, v), (u, y)} <= MOUTH, "cuts a wall")
        diagonal += int(x != u and y != v)
    consistent(
        cost == 5 * (len(path) - 1 + (diagonal // 2 if mode == "alternating" else 0)),
        "changed price on the same walk",
    )


def boards():
    full, prior = verify_geometry()
    checks = {}
    for mode in MODES:
        cells = (
            [(0, 0, h) for h in range(DEPTH, -1, -5)] + [(x, 0, 0) for x in range(-5, -31, -5)] + list(CACHE)
        )
        checks[mode] = {(a, b): walk(mode, a, b) for a, b in product(sorted(MOUTH), repeat=2)}
        checks[mode]["chute"] = (cells, [gap(mode, a, b) for a, b in pairwise(cells)])
    result = choose(checks, audit)
    bad = {**prior["quarantined"], **result["quarantined"]}
    return {k: v for k, v in full.items() if k not in bad}, {
        "primary": "alternating" if bad else "square",
        "quarantined": bad,
    }


@lru_cache(None)
def loads(name):
    k = kit(name, 13)
    require(k["normal100"] == 1500 * k["strength"], "review size")
    armor = sum(w for item, _, w in k["items"] if item == k["armor"])
    require(k["load100"] >= armor + 400, "unpriced clothing")
    return k["normal100"], k["load100"], armor + 400


def location(game, p):
    return SITES["mouth"][1][p.i] if game.regrouped else p.pos


@dataclass(frozen=True)
class Policy:
    mass: tuple = MASS
    stage: bool = True
    spare: bool = True
    hands: int = 1
    line: bool = True

    def __post_init__(self):
        require(
            len(self.mass) == 4 and all(type(x) is int and x > 0 for x in self.mass) and self.hands in (1, 2),
            "unknown transport",
        )


def labor(p, body, rule):
    capacity, load, worn = loads(p.name)
    _, equipment, _ = loads(body.name)
    weight = 100 * rule.mass[body.i]
    # The key, food and water are kept at the cleared landing until we
    # return. Personal gear goes with its owner, even on a separate trip.
    options = []
    for own, loose in [(load, False), (worn, True)]:
        if loose and not rule.stage:
            continue
        for parts in [(weight + equipment,), (weight + 400, equipment - 400)]:
            split = len(parts) > 1
            if split and not rule.spare:
                continue
            totals = [own + k + ROPE for k in parts]
            if any(z > 2 * capacity for z in totals):
                continue
            # No mechanical advantage assumed. A possible split spends
            # five minutes removing armor, plus one minute of packing.
            prep = 20 * int(loose) + 60 * int(split)
            pace = tuple(5 if z > capacity else p.speed for z in totals)
            options.append((prep, pace, loose, split, tuple(totals), capacity))
    return options


def quote(game, p, q, index, rule):
    lip = location(game, q)
    face = walk(game.mode, location(game, p), lip)[1]
    floor = walk(game.mode, lip, LIP)[1]
    # Five rubble steps cost double. The passage bends at the exit.
    # Work from the far end toward the breach, leaving the path clear.
    outside = 5 * (3 - index)
    tunnel = 5 * 10 + 5 + outside
    up = DEPTH * (1 if p.h.climbing else 2)
    offers = []
    for prep, pace, loose, split, amount, cap in labor(p, q, rule):
        turns = prep + ceil(face / p.speed)
        for j, speed in enumerate(pace):
            if j:
                turns += ceil(floor / p.speed)
            # Lift and lower, climb down the anchored line, detach,
            # pull through the rubble, return to the top and reel in.
            turns += (
                ceil(floor / speed)
                + ceil(DEPTH / speed)
                + 2 * ceil(up / p.speed)
                + ceil(tunnel / p.speed)
                + ceil(DEPTH / p.speed)
                + 4
            )
            # At speed 5 the Dash action supplies a full ten-foot
            # allowance for one difficult square. Never bank half a step.
            turns += 5 + ceil((5 + outside) / 5) if speed == 5 else ceil(tunnel / speed)
        turns += ceil(walk(game.mode, LIP, location(game, p))[1] / p.speed)
        offers.append((turns, p.i, loose, split, amount, cap))
    return min(offers) if offers else None


def secure(game, rule):
    require(
        game.steps["mouth"] and not game.steps["engine"] and not getattr(game, "picked", False),
        "shutdown already begun",
    )
    if not dead(game) or not rule.line or not game.traps_over or any(t.life.dying for t in game.party):
        return []
    settle(game)
    team = [p for p in game.party if p.awake and p.can_move and p.speed >= 5]
    if len(team) < rule.hands:
        return []
    s = Opening()
    require(
        s.ropes == (50, 50)
        and sum(s.ropes) - s.knot_allowance >= DEPTH + 10
        and all(game.bags[j] in range(4) and LUGGAGE[j] == 500 for j in (1, 2)),
        "unfunded line",
    )
    stream = Stream(f"belay/{game.seed}")
    results = []
    # Secure the line at the lip and access the supplies before splitting.
    # The ascent tie is reused; if not tied, make both knots here.
    anchor = bool(game.steps["line"])
    for q in sorted((t for t in game.party if t.life.dead), key=lambda t: (-rule.mass[t.i], t.i)):
        offers = [item for p in team if (item := quote(game, p, q, len(results), rule))]
        if not offers:
            continue
        turns, i, staged, split, amount, capacity = min(offers)
        p = game.party[i]
        required = 2 * int(not anchor) + len(amount)
        check = p.h.entry.seat.actor["Sleight"]
        elapsed = 0
        for j in range(required):
            for trial in range(20):
                elapsed += 1
                if max(check.floor, stream.number(f"knot/{i}/{q.i}/{j}/{trial}", 20)) + check.modifier >= 10:
                    break
            else:
                raise ValueError("unresolved belay, extend the paid trace")
        anchor = True
        game.tick += turns + elapsed
        require(capacity * 2 >= max(amount) and q.life.dead and p.awake, "free load")
        results.append(
            (
                q.i,
                i,
                turns + elapsed,
                elapsed,
                int(staged),
                int(split),
                amount,
                capacity,
                CACHE[2 - len(results)],
            )
        )
    return results


def carry_home(game, secured, rule):
    """Certify a legal load for the already played walk. No free pace
    for dragging overland. No teleport sends the absent cache along.
    """
    if not secured or game.teleported or not game.steps["delivered"]:
        return []
    present = sorted(game.out)
    require(game.steps["hours"] > 0 and game.steps["lastExit"] <= 10, "unpriced journey")
    budget = {}
    for i in present:
        p = game.party[i]
        cap, own, _ = loads(p.name)
        # Keep every survivor's actual inventory, provisions and both pieces.
        cargo = sum(w for owner, w in zip(game.bags[1:], LUGGAGE[1:], strict=True) if owner == i)
        budget[i] = cap - own - cargo - 400 * int(i in (game.second, game.holding))
        require(budget[i] >= 0 and not p.life.dead, "unlawful walker")
    # One body per carrier. No transfer of bound equipment, lifting by
    # an absent party member or second passage through the same portal.
    home = []
    for j in sorted(
        (r[0] for r in secured), key=lambda j: (rule.mass[j] * 100 + loads(game.party[j].name)[1], j)
    ):
        required = rule.mass[j] * 100 + loads(game.party[j].name)[1]
        owner = min((i for i in budget if budget[i] >= required), key=lambda i: (budget[i], i), default=None)
        if owner is None:
            continue
        home.append((j, owner, required, budget.pop(owner)))
    if home:
        # Bring it to the exit and settle the load before walking. All
        # bodies are outside the danger area, no adjustment of combat order.
        game.tick += sum(
            4 + 2 * ceil((5 * (3 - k)) / game.party[i].speed)
            for j, i, *_ in home
            for k, row in enumerate(secured)
            if j == row[0]
        )
    return home
