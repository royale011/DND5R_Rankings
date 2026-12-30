"""1C clearance tests. Bind the task to the obstacle actually in use."""

from dataclasses import dataclass
from functools import lru_cache

from . import grid_policy as grid
from . import museum_lane as lane
from .chain_catalog import require


@dataclass(frozen=True)
class Obstacle:
    # A general consequence (including a test the text assigns to everyone)
    # is distinct from a test for one way of overcoming an obstacle.
    feature: str
    checks: tuple[tuple[str, int], ...] = ()
    always: tuple[str, ...] = ()
    explicit: tuple[tuple[str, str], ...] = ()
    universal: int | None = None

    def resolve(self, how):
        require(
            how in ("walk", "fly", "climb", "touch", "use", "cross"), "unknown approach"
        )
        return (
            self.universal
            if self.universal is not None
            else dict(self.checks).get(how),
            self.always
            + tuple(effect for mode, effect in self.explicit if mode == how),
        )


VENT = Obstacle("V13 vent", (("climb", 10),))
LITERAL = Obstacle("V13 all entries", universal=10)
SKY = Obstacle("V17 skylight", (("use", 14),), ("lift-12",))
WARD = Obstacle("V12 threshold", explicit=(("touch", "ring"),))
CAVE = Obstacle("KftGV p139", (("climb", 15),))
MAZE = Obstacle("ToA p166", (("climb", 20),), ("expelled-after-crossing",))
TILES = Obstacle("ToA p150", (("climb", 20),), explicit=(("walk", "step-on-tiles"),))
REFERENCE = {
    "1C/vent": VENT,
    "1C/strict": LITERAL,
    "1C/alarm": WARD,
    "KftGV/cave": CAVE,
    "ToA/maze": MAZE,
    "ToA/tiles": TILES,
}


def rules():
    for key, entry in REFERENCE.items():
        for how in (
            ("climb", "fly")
            if entry not in (WARD, TILES)
            else ("touch", "fly")
            if entry == WARD
            else ("walk", "climb", "fly")
        ):
            check, consequences = entry.resolve(how)
            yield dict(
                case=key,
                method=how,
                athletics=check,
                consequence=" ".join(consequences),
            )


# Project map layers. Stair movement is kept on the same six 5-foot rises
# as the previous measured route. Use a separate floor for ground posts.
PANE = lane.PANE
EDGE = (10, 1, 13)
GROUND = lane.GARDEN
WC = (5, 0, 0)
STAIR = (6, 0, 0)
TURN = (-1, -1, 0)
RIM = (4, 1, 13)
LANDING = (-3, 0, 0)
BASE = (-3, 0, -6)
STAND = lane.INSIDE
MOUTH = (2, 10, 0)
BACK = (2, 8, 0)
V8 = (-10, 10, 0)
ANCHOR = (4, 1, 6)
POST = (-1, 3, 0)


def steps(start, *ends):
    route = [start]
    for end in ends:
        if route[-1] != end:
            route.extend(lane.segment(route[-1], end))
    return tuple(route)


# A retreat via the north stairs uses no alarmed door. These are also
# ledgers of the physical rope spans that must be ready before descent.
UP = steps(WC, STAIR, lane.TOP, (4, 0, 6), ANCHOR, PANE, RIM, EDGE, GROUND)
DESCEND = steps(EDGE, GROUND)
OUTSIDE = steps(PANE, RIM, EDGE, GROUND)
BAY = (BACK, (2, 9, 0), MOUTH)
PUB = steps(MOUTH, (-16, 10, 0), (-16, -1, 0), (6, -1, 0), STAIR)
# Visible public passage from the corner, avoiding the statue.
HALL = steps(TURN, (6, -1, 0), STAIR)
AISLE = steps((-1, 6, 0), TURN) + HALL[1:]
GROUND_HALL = steps(BASE, LANDING, (-3, -1, 0), TURN)


def rise(a, b):
    return (
        2
        if a[2] != b[2]
        and (
            (a[0], a[1]) in ((6, 0), (-3, 0), (10, 1))
            or a[0:2] == (4, 1)
            and min(a[2], b[2]) >= 6
            and max(a[2], b[2]) <= 12
        )
        else 1
    )


@lru_cache(None)
def cost(route, alt, walk=True):
    total = 0
    odd = False
    for a, b in zip(route, route[1:]):
        v, odd = lane.next_cost(a, b, odd, alt)
        total += v * (rise(a, b) if walk else 1)
    return total


def grid_audit(mode, tag, route):
    alt = mode == "alternating"
    diag = 0
    total = 0
    for a, b in zip(route, route[1:]):
        diffs = [abs(x - y) for x, y in zip(a, b, strict=True)]
        grid.consistent(max(diffs) == 1, "nonadjacent cells")
        slanted = sum(diffs) > 1
        diag += slanted
        total += 5 * rise(a, b) * (1 + int(slanted and alt and not diag % 2))
    grid.consistent(cost(route, alt) == total, "step/route disagreement")
    if tag == "ramp":
        grid.consistent(
            cost(route, alt, False) == 130 and route[0] == PANE and route[-1] == GROUND,
            "rope gap",
        )
    if tag in ("public", "pass", "ground"):
        grid.consistent(all(lane.span(p, lane.GRAND, alt) > 5 for p in route), "statue")
    if tag == "return":
        grid.consistent(lane.span(WC, STAND, alt) == 20, "V15 range")
    if tag == "stairs":
        grid.consistent(cost(route, alt) == 60, "stairs")


def paths():
    return dict(
        ramp=OUTSIDE,
        stairs=steps(STAIR, lane.TOP),
        passage=BAY,
        upper=UP,
        ground=GROUND_HALL,
        public=PUB,
        **{"pass": AISLE, "return": (WC,)},
    )


def qualification():
    return grid.choose({mode: paths() for mode in grid.MODES}, grid_audit)
