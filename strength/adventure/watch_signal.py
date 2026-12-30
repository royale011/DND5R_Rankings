"""Disentangle the reported keep, an audible battle, a visible target and joining it."""

import json
import subprocess
from dataclasses import dataclass
from functools import lru_cache
from itertools import product
from pathlib import Path

from . import fort_map as ground
from .chain_catalog import require
from .fort_aid import footprint
from .fort_units import G, M
from .grid_policy import choose, consistent
from .landro_return import Stream

# Map 4.1 is not contiguous with 4.2. On the final approach only, take
# the south road and allow 40 ft behind the most distant possible lead.
ROAD = ground.FLOOR | frozenset(product(range(-7, 5), range(-91, -29)))
TERRAIN = {"hill": (2, 30), "mountain": (4, 20), "bend": (2, 30)}
FOES = (M, *G)
SPELLS = (
    ("Fireball", 3, 150, 20),
    ("Vitriolic Sphere", 4, 150, 20),
    ("Synaptic Static", 5, 120, 20),
    ("Magic Missile", 1, 120, 0),
    ("Shatter", 2, 60, 10),
    ("Disintegrate", 6, 60, 0),
)


@dataclass(frozen=True)
class Route:
    terrain: str
    seen: int
    heard: int
    footsteps: int
    pace: int
    progress: int
    trail_turns: int

    def __post_init__(self):
        require(
            self.terrain in TERRAIN
            and all(
                type(x) is int
                for x in (self.seen, self.heard, self.footsteps, self.pace, self.progress, self.trail_turns)
            )
            and 20 <= self.seen <= 400
            and self.seen % 5 == 0
            and 0 < self.heard <= 600
            and 0 < self.footsteps <= 120
            and 0 <= self.progress <= 200
            and self.progress % 5 == 0
            and self.trail_turns >= 0
            and self.pace in (20, 30, 40),
            "invalid progress",
        )

    def at(self, range_ft):
        # Distances are measured to the demons' near edges, two cells
        # south of the gate. Progress is actual distance already gained.
        left = 2640 - self.progress - 10 - range_ft
        require(left >= 0 and range_ft >= 0, "not on this approach")
        return self.trail_turns + (left + self.pace - 1) // self.pace

    @property
    def noise_first(self):
        return max(0, self.at(self.seen) - self.at(self.heard))

    @property
    def alarm(self):
        return self.at(max(self.seen, self.footsteps))


def observe(seed, terrain, *, turns=0, progress=0, loud=True, good_road=False, halved=False):
    require(
        terrain in TERRAIN and all(type(v) is bool for v in (loud, good_road, halved)), "unreviewed route"
    )
    d = Stream(seed)
    count, pace = TERRAIN[terrain]
    seen = d.dice("trail/horizon", count, 10) * 10
    if terrain == "bend":
        seen = min(seen, 20)
    return Route(
        terrain,
        seen,
        d.dice("trail/clamour", 2, 6) * (50 if loud else 10),
        d.dice("trail/footsteps", 2, 6) * 10,
        20 if halved else pace + 10 * good_road,
        progress,
        turns,
    )


@lru_cache(None)
def formation(distance):
    require(15 <= distance <= 400 and distance % 5 == 0, "invalid contact")
    offset = distance // 5 - 3
    return tuple((x, y - offset) for x, y in ground.PARTY)


def reach(p):
    if not p.awake:
        return ()
    tools = [("melee", 5, 0)]
    if p.card.far and p.stock.get("ammo"):
        tools.append((p.card.far.name, p.card.far.limit, 0))
    trick = p.card.trick
    if not p.rage:
        if trick and trick in p.available:
            tools.append((trick, 120 if trick in ("Fire Bolt", "Eldritch Blast") else 60, 0))
        for key, cost, limit, radius in SPELLS:
            if key in p.available and p.slot(cost):
                tools.append((key, limit, radius))
    return tuple(sorted(tools, key=lambda t: t[1] + t[2], reverse=True))


@lru_cache(8192)
def clear_centres(mode, radius):
    # No floor behind the veterans can be used to throw a blast
    # through a wall. Exclude the veterans even before they move.
    zone = set().union(*(footprint(mode, ground.cells(t, 2), radius, "ball", ROAD) for t in ground.DEMONS))
    for cell in ground.VETERANS:
        zone.difference_update(footprint(mode, (cell,), radius, "ball", ROAD))
    return tuple(sorted(zone))


@lru_cache(32768)
def legal(mode, origin, party, limit, radius):
    if not radius:
        return any(
            ground.gap(mode, origin, t) <= limit and ground.ray(origin, t, ROAD) is not None
            for pt in ground.DEMONS
            for t in ground.cells(pt, 2)
        )
    if min(ground.between(mode, origin, 1, t, 2) for t in ground.DEMONS) > limit + radius + 5:
        return False
    for centre in clear_centres(mode, radius):
        if ground.gap(mode, origin, centre) > limit or ground.ray(origin, centre, ROAD) is None:
            continue
        if all(ground.gap(mode, a, centre) > radius or ground.ray(a, centre, ROAD) is None for a in party):
            return True
    return False


@lru_cache(50000)
def possible(mode, formation_at, index, speed, tools):
    if not tools:
        return None
    origin = formation_at[index]
    enemies = {u for q in ground.DEMONS for u in ground.cells(q, 2)}
    road = tuple((origin[0], origin[1] + n) for n in range(speed // 5 + 1))
    for j, p in enumerate(road):
        if p not in ROAD or p in enemies:
            break
        if j and (p in formation_at or p in ground.VETERANS):
            continue
        cost = ground.travel(mode, road[: j + 1], floor=ROAD)[0]
        if cost > speed:
            break
        friends = (*formation_at[:index], p, *formation_at[index + 1 :])
        for name, limit, radius in tools:
            if legal(mode, p, friends, limit, radius):
                return name, cost, p
    return None


@dataclass(frozen=True)
class Commitment:
    range_ft: int
    trigger: str
    actor: int | None
    option: str
    cost: int
    destination: tuple | None
    elapsed: int
    wait: int


def declare(route, party, mode, policy):
    require(
        policy in ("rush", "reach", "stand") and len(party) == 4 and mode in ("square", "alternating"),
        "unknown approach",
    )
    choices = [reach(p) for p in party]
    for distance in range(route.seen, 14, -5):
        places = formation(distance)
        opening = route.at(distance)
        for i, p in enumerate(party):
            speed = p.speed if policy == "reach" and p.can_move else 0
            option = possible(mode, places, i, speed, choices[i])
            if option:
                name, cost, pos = option
                return Commitment(
                    distance, "threat", i, name, cost, pos, opening, opening - route.at(route.seen)
                )
        if policy == "rush" and any(p.can_move for p in party):
            return Commitment(distance, "public charge", None, "", 0, None, opening, 0)
    return None


def survey():
    leads = list(range(15, 401, 5))
    return {
        "origins": [formation(k) for k in leads],
        "ranges": leads,
        "foes": ground.DEMONS,
        "siege": ground.SIEGE,
    }


def valid(mode, idx, row):
    placements = formation(idx)
    for p, record in zip(placements, row, strict=True):
        d = tuple(ground.between(mode, p, 1, t, 2) for t in (*ground.DEMONS, ground.SIEGE))
        consistent(tuple(record[0]) == d, "range to large enemy")
        consistent(
            sorted(record[1])
            == [[*q, ground.ray(p, q, ROAD) is not None] for q in ground.cells(ground.SIEGE, 2)],
            "door sight",
        )
        continuous = tuple((p[0], y) for y in range(p[1], -5))
        if not continuous:
            continuous = (p,)
        consistent(record[2] == ground.travel(mode, continuous, floor=ROAD)[0], "approach price")
        consistent(all(t in ROAD for t in continuous), "missing lane")
    consistent(
        min(ground.between(mode, p, 1, t, 2) for p in placements for t in ground.DEMONS) == idx,
        "contact label",
    )


def verify():
    src = survey()
    rows = json.loads(
        subprocess.check_output(
            ["node", str(Path(__file__).with_suffix(".mjs"))], input=json.dumps(src).encode(), timeout=45
        )
    )
    batch = {m: dict(zip(src["ranges"], table, strict=True)) for m, table in rows.items()}
    return batch, choose(batch, valid)
