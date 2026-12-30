"""1C custody after actual incapacitation or voluntary surrender. No yardage grants a delivery."""

from . import grid_policy as grid
from . import museum_lane as lane
from . import night_grid as g
from .chain_catalog import require
from .watchhouse_board import NORTH
from .watchhouse_rules import Contact

DESK = (-4, 7, -6)
PLATE = (-3, 9, -6)
DOOR = (-3, 10, -6)
STREET = (-3, 11, -6)
ROAD = g.steps(
    g.BASE,
    (-5, 0, -6),
    (-5, 5, -6),
    (-4, 5, -6),
    DESK,
    (-4, 8, -6),
    (-3, 8, -6),
    PLATE,
    DOOR,
    STREET,
)
# Staff member stays out of the two moving squares. Switch and lock
# are paid separately, before ordered passage over the pressure plate.
KEY = g.steps(
    g.BASE,
    (-5, 0, -6),
    (-5, 5, -6),
    (-4, 5, -6),
    DESK,
    (-4, 8, -6),
    (-3, 8, -6),
    PLATE,
    (-2, 9, -6),
    (-2, 8, -6),
)
SIDE = (-2, 8, -6)


# The final position must leave the doors and the route clear.
def zone(p):
    x, y, z = p
    if z > 0 and x == 6:
        return "stair"
    if z == -6:
        return "street" if y >= 11 else "foyer"
    if z < 0:
        return "grand-stair"
    if x == 6 and y == 0:
        return "stair"
    if x >= 0 and y == -1:
        return "upper-hall"
    return "east-aisle"


def return_leg(tail, start, post):
    # The escort leads, the prisoner follows one square behind. Start
    # in the two occupied squares, not on a fictitious common tile.
    x, y, _z = tail
    if x == 6 and y == 0:
        line = g.steps(tail, g.STAIR, (6, -1, 0), g.TURN)
    elif y == -1:
        line = g.steps(tail, g.TURN)
    elif x == -2:
        line = g.steps(tail, (-2, 0, 0))
    elif y in (0, 3):
        line = g.steps(tail, (-2, y, 0), (-2, 0, 0))
    else:
        # Make room at the throat of the southern vent.
        line = g.steps(tail, (-2, 5, 0), (-2, 0, 0))
    if line[-1] == g.TURN:
        line += ((-1, 0, 0), (-2, 0, 0))
    require(start not in line, "escort crossed captive")
    require(not post or g.POST not in line, "active guard blocks return")
    return (
        line + g.steps((-2, 0, 0), g.LANDING, g.BASE)[1:] + ROAD[1:] + ((-3, 12, -6),)
    )


def check(mode, k, walk):
    alt = mode == "alternating"
    g.grid_audit(mode, k, walk)
    for a in walk:
        if a[2] == -6:
            grid.consistent(
                all(lane.span(a, b, alt) > 5 for b in ((-6, 7, -6), (0, 7, -6))),
                "statue",
            )
        grid.consistent(lane.span(a, lane.GRAND, alt) > 5, "V12 statue")
    grid.consistent(len(set(walk)) == len(walk), "escort loop")


def carry(v, alt, *, station=120, leave=True):
    require(station >= 0 and station % 15 == 0, "undeclared street")
    down = v["stop"] == "knocked-out"
    yielded = v["stop"] == "yielded"
    if not (down or yielded):
        return None
    src = v["at"]
    tail = v["loc"]["tail"]
    require(
        v["holders"]
        and Contact(
            lane.span(src, tail, alt) == 5,
            True,
            "tail" in v["holders"],
            False,
            True,
            down,
            yielded,
        ).decide()
        == "secure",
        "no custody",
    )
    # Falling less than ten feet deals no damage. An unconscious runner
    # drops the egg. A surrendering runner hands it over willingly.
    floor = (-1, 6, 0) if src == (-1, 6, 1) else src
    lo = v["end"]
    t = lo + 6
    # Lantern down, or spear sheathed. Take over a restrained hand only
    # after the new custodian gets their own turn. No extra attack.
    paid = [(t, "free-hand", "tail"), (t, "secure", "tail")]
    t += 6
    keeper = "tail"
    if leave:
        for w in ("post", "corner"):
            if w in v["loc"] and lane.span(v["loc"][w], floor, alt) == 5:
                keeper = w
                break
    paid.append((t, "pick" if down else "accept", keeper))
    require(lane.span(v["loc"][keeper], floor, alt) == 5, "object out of reach")
    t += 6
    path = return_leg(tail, floor, v["spot"])
    require(floor not in path and NORTH not in path, "crossed person")
    # V1-1 takes the lower landing on its reinforcement shift. Allow the
    # order to travel from the foot of the stairs before the convoy moves on.
    key = max(t, v["shifts"]["V1-1"]["arrive"] + 6)
    parts = []
    i = 0
    while path[i] != g.LANDING:
        j = i
        fee = 0
        while path[j] != g.LANDING:
            d = 5 * (g.rise(path[j], path[j + 1]) + 1)
            if fee + d > 30:
                break
            fee += d
            j += 1
        parts.append((t, i, j, fee))
        t += 6
        i = j
    key = max(key, t)
    desk = KEY.index(DESK)
    # Route to the desk and door. One paid interaction each. No
    # assumption that a pass card deactivates a physical trap.
    toggle = key + 6 * ((desk - 1) // 6)
    unlock = toggle + 6
    clear = unlock + 6
    t = clear
    while i < len(path) - 1:
        j = i
        fee = 0
        while j < len(path) - 1:
            d = 5 * (g.rise(path[j], path[j + 1]) + 1)
            if fee + d > 30:
                break
            fee += d
            j += 1
        parts.append((t, i, j, fee))
        t += 6
        i = j
    front = t - 6
    # Distance to the watch is unspecified. Report separate travel
    # conditions. The watch-door and intake each cost a further turn.
    door = front + 6 * (station // 15 + 1)
    return {
        "take": paid,
        "ground": floor,
        "drop": lo if down else None,
        "keeper": keeper,
        "start": lo,
        "escort": path,
        "legs": parts,
        "key": key,
        "toggle": toggle,
        "unlock": unlock,
        "street": front,
        "door": door,
        "station": station,
        "arrival": door + 6,
        "intake": door + 12,
    }
