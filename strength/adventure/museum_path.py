"""V13 counterfactuals on the same map. Projected furniture is not printed terrain."""

from functools import lru_cache
from heapq import heappop, heappush

from . import grid_policy as g
from .chain_catalog import require
from .wing_grip import STONE, distance
from .wing_turn import SOUTH, movement

# West/east split. The first guard can reach the southern door. Put the
# second beside, not on, the long case near the east wall.
EAST = (5, 5)
SILL = (6, 3)
TABLES = frozenset(
    [(2, 2), (4, 3), (6, 2), (2, 5), (4, 5), (6, 5), (4, 7), (6, 7), STONE]
)
ROOM = frozenset((x, y) for x in range(1, 7) for y in range(1, 8)) | {(2, 8)}


def allowed(a, b, solid):
    if b not in ROOM or b in TABLES or distance(a, b) != 5:
        return False
    dx = a[0] != b[0]
    dy = a[1] != b[1]
    if dx and dy:
        corners = ((a[0], b[1]), (b[0], a[1]))
        if any(c not in ROOM or solid and c in TABLES for c in corners):
            return False
    return True


@lru_cache(None)
def shortest(start, alternate, solid=False):
    # The state includes both diagonal parity and a visit to an adjacent
    # action square. The pedestal is only a target, never a shortcut.
    q = [(0, (start,), False, False)]
    seen = set()
    while q:
        cost, path, odd, seenStone = heappop(q)
        pos = path[-1]
        key = (pos, odd, seenStone)
        if key in seen:
            continue
        seen.add(key)
        if pos == SILL and seenStone:
            return cost, path
        for b in sorted(ROOM):
            if not allowed(pos, b, solid):
                continue
            diagonal = b[0] != pos[0] and b[1] != pos[1]
            charge = 10 if alternate and diagonal and odd else 5
            heappush(
                q,
                (
                    cost + charge,
                    path + (b,),
                    diagonal != odd,
                    seenStone or distance(b, STONE) == 5,
                ),
            )
    raise ValueError("missing route")


def check(path, alt, limit, solid=False):
    require(all(allowed(a, b, solid) for a, b in zip(path, path[1:])), "blocked path")
    cost = movement(path, alt)
    g.consistent(cost <= limit, "movement overspend")
    return cost


def routes():
    for mode in g.MODES:
        alt = mode == "alternating"
        for hold in (False, True):
            base = SOUTH[int(hold) :]
            for solid in (False, True):
                best, path = shortest(base[0], alt, solid)
                check(path, alt, best, solid)
                legal = all(
                    allowed(a, b, solid) for a, b in zip(base, (*base[1:], SILL))
                )
                yield dict(
                    mode=mode,
                    pause=int(hold),
                    solid=int(solid),
                    toStone=movement(base, alt) if legal else None,
                    toPane=movement((*base, SILL), alt) if legal else None,
                    shortest=best,
                    path=" ".join(f"{x},{y}" for x, y in path),
                )


def debit(alt, held):
    out = SOUTH[int(held) :]
    cost = check(out, alt, 30)
    length = movement((*out, SILL), alt)
    # The next step is diagonal. Never reset parity at the action.
    return cost, length - cost
