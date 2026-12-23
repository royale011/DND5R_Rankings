"""Evidence at the V13 threshold, never the referee's global pursuit flag."""

from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations, product

from .chain_catalog import read, require
from .validation import digest
from .wing_turn import BASE, CARD

GLASS = (1, 10)
JUNCTION = (2, 10)
SOUTH = (2, 9)
NORTH = (2, 8)
LIP = (2, 7)
WEST = (1, 4)
EAST = (6, 5)
JADE = (0, 10)


def source():
    ptr = "/bookData/0/data/1/entries/"
    locations = {
        CARD: [
            BASE + s
            for s in (
                "5/entries/5/entries/5",
                "6/entries/4/entries/5",
                "6/entries/4/entries/8",
                "7/entries/1",
                "7/entries/2/entries/1",
                "7/entries/2/entries/10",
                "7/entries/2/entries/11",
                "7/entries/2/entries/14",
                "7/entries/2/entries/18",
                "8",
            )
        ],
        "book/book-xphb.json": [
            ptr + "16/entries/" + s for s in ("2", "3", "7/entries/2")
        ],
        "book/book-xdmg.json": [
            ptr + "8/entries/5/entries/4",
            ptr + "9/entries/5/entries/7",
        ],
        "actions.json": ["/action/" + str(k) for k in (2, 6, 9, 23, 35, 46)],
        "variantrules.json": ["/variantrule/" + str(k) for k in (117, 199, 225)],
        "conditionsdiseases.json": ["/condition/11"],
        "bestiary/bestiary-mm.json": ["/monster/211"],
    }
    d = read("book/book-xdmg.json", ptr + "8/entries/5/entries/4")["entries"][1]
    require(
        d["caption"] == "Audible Distance"
        and [r[1] for r in d["rows"]]
        == ["{@dice 2d6 × " + str(n) + "} feet" for n in (5, 10, 50)],
        "noise table",
    )
    return {
        path + "#" + p: digest(read(path, p))
        for path, pointers in locations.items()
        for p in pointers
    }


def cross(a, b, axis, wall):
    # Coordinate on the other axis where a ray meets the given wall.
    return a[1 - axis] + (b[1 - axis] - a[1 - axis]) * Fraction(
        wall - a[axis], b[axis] - a[axis]
    )


def from_10(post, point, edges=False):
    # The neck linking V9 and V10 is one square wide. Test both edges
    # when necessary. An exact brush against a wall is a separate ruling.
    require(
        3 <= post[0] <= 6 and 9 <= post[1] <= 11 and point in (JUNCTION, GLASS, JADE),
        "bad ray",
    )
    for x in (Fraction(5, 2), Fraction(3, 2)):
        if point[0] > x:
            continue
        y = cross(post, point, 0, x)
        if abs(y - 10) > Fraction(1, 2) or (
            not edges and abs(y - 10) == Fraction(1, 2)
        ):
            return False
    return True


def aperture(post, point, upper, lower):
    if point[1] <= 7:
        return True
    if not upper or point[1] >= 10 and not lower:
        return False
    # Test both ends of the one-square passage and any intervening door.
    for y in (Fraction(15, 2), Fraction(19, 2)):
        if point[1] >= y and abs(cross(post, point, 1, y) - 2) >= Fraction(1, 2):
            return False
    return True


def sightlines():
    posts = list(product(range(3, 7), range(9, 12)))
    for edges in (False, True):
        for p in posts:
            yield dict(
                x=p[0],
                y=p[1],
                edge=int(edges),
                junction=int(from_10(p, JUNCTION, edges)),
                opener=int(from_10(p, GLASS, edges)),
                cabinet=int(from_10(p, JADE, edges)),
            )


def southern_sight(post):
    px, py = post
    # Both the vertical side of the hall and the doorway must clear.
    at_wall = cross(post, SOUTH, 0, Fraction(5, 2))
    return (
        py > 9
        and abs(at_wall - 10) < Fraction(1, 2)
        and abs(cross(post, SOUTH, 1, Fraction(19, 2)) - 2) < Fraction(1, 2)
    )


def layouts():
    for edges in (False, True):
        for a, b in combinations(product(range(3, 7), range(9, 12)), 2):
            ids = [p for p in (a, b) if from_10(p, JUNCTION, edges)]
            seen = [p for p in (a, b) if from_10(p, GLASS, edges)]
            cabinet = [p for p in seen if from_10(p, JADE, edges)]
            yield dict(
                x1=a[0],
                y1=a[1],
                x2=b[0],
                y2=b[1],
                edge=int(edges),
                junction=len(ids),
                opener=len(seen),
                caseAndOpener=len(cabinet),
            )


def audible(distance, volume):
    require(distance >= 0 and volume in (5, 10, 50), "hearing range")
    return Fraction(
        sum((a + b) * volume >= distance for a, b in product(range(1, 7), repeat=2)), 36
    )


@dataclass(frozen=True)
class Witness:
    # Time and public description, never the target's backend identifier.
    at: int
    origin: tuple[int, int]
    alert: bool = False
    detail: str = ""
    orders: bool = False
    capable: bool = True
    own_turn: bool = True
    understood: bool = True
    screened_exit: bool = False

    def __post_init__(self):
        require(
            self.at >= 0
            and (not self.detail or self.alert)
            and (not self.orders or self.alert)
            and (not self.screened_exit or self.alert and self.orders),
            "unearned description",
        )


@dataclass(frozen=True)
class Observation:
    at: int
    marker: str
    visible: bool
    # To infer a chase the observer must actually see the moving pair.
    trail: tuple = ()
    doorway_seen: bool = False
    contact: tuple = ()

    def sees_chase(self):
        if self.contact:
            t, mark, who, guard, runner, post, upper, lower, act = self.contact
            if (
                t == self.at
                and mark == self.marker
                and who == "V9"
                and act == "pursuit-grab"
                and guard != runner
                and max(abs(a - b) for a, b in zip(guard, runner)) == 1
                and aperture(post, guard, upper, lower)
                and aperture(post, runner, upper, lower)
            ):
                return True
        if len(self.trail) < 2:
            return False
        a, b = self.trail[-2:]
        if not (0 < b[0] - a[0] <= 6 and b[0] == self.at):
            return False
        if not all(max(abs(x - y) for x, y in zip(a[k], b[k])) == 1 for k in (3, 4)):
            return False
        if any(
            row[1] != self.marker
            or not row[2]
            or row[2] != a[2]
            or not all(aperture(row[5], point, *row[6:8]) for point in row[3:5])
            for row in (a, b)
        ):
            return False
        return (
            a[5] == b[5]
            and a[4] != b[4]
            and a[3] != b[3]
            and b[4] == a[3]
            and b[3] != a[4]
        )


def decision(obs, sources, channel, *, exit_known=False):
    require(channel in ("blocked", "muffled", "clear"), "unknown speech path")
    # The calling guard owns the observation. No retroactive identification.
    facts = []
    warning_at = []
    for e in sources:
        if e.at > obs.at or channel == "blocked":
            continue
        # Through the neck and up the service passage. At these local
        # distances all very loud faces suffice in an unblocked path.
        x, y = e.origin
        route = 5 * (abs(x - 2) + abs(y - 10) + 3 + 4)
        if route > 100:
            raise ValueError("unbound acoustic distance")
        if not e.alert:
            facts.append((e.at, "noise"))
        elif e.capable and e.own_turn:
            if (
                e.understood
                and channel == "clear"
                and e.orders
                and (e.detail or e.screened_exit)
            ):
                warning_at.append(e.at)
            if not e.understood or channel != "clear":
                facts.append((e.at, "voice"))
            elif e.screened_exit and obs.doorway_seen:
                facts.append((e.at, "hold-exit"))
            elif e.orders and e.detail and e.detail == obs.marker:
                facts.append((e.at, "identified"))
            else:
                facts.append((e.at, "warning"))
    if obs.visible and obs.sees_chase():
        facts.append((obs.at, "chase"))
    triggers = [t for t, what in facts if what in ("identified", "chase", "hold-exit")]
    return dict(
        facts=tuple(facts),
        first=min(triggers, default=None),
        early=bool(triggers) and obs.visible,
        # A prepared response needs a full interval before arrival.
        staged=bool(exit_known and warning_at and min(warning_at) + 6 <= obs.at),
        ready=bool(
            exit_known
            and warning_at
            and min(warning_at) + 6 <= obs.at
            and triggers
            and obs.visible
        ),
        response="intercept"
        if triggers and obs.visible
        else "question"
        if obs.visible
        else "watch",
    )


def history(v):
    q = v["q"]
    r = v["route"]
    who = r["opener"]
    step = next(k[0] for k in v["sight"] if k[1] == "entry")
    arrive = []
    spoken = None
    chased = None
    bay = None
    glass = next((k[0] for k in v["timeline"] if k[2] == "break-case"), None)
    left = next(
        t
        for t, i, op, k in v["timeline"]
        if i == who and op == "walk" and k == "completion" and t > 7512
    )
    for when, op, payload in v["motions"]:
        for e in payload:
            if (
                op == "guard-step"
                and e.get("phase") == "investigating"
                and e["to"] == "ore"
            ):
                arrive.append(e["guard"])
                if e.get("target") == who:
                    spoken = when
            if (
                op == "watch-intercept"
                and e.get("mode") == "follow"
                and e.get("target") == who
            ):
                chased = when
            if (
                op == "guard-step"
                and e.get("phase") == "pursuing"
                and e.get("to") == "bay"
            ):
                bay = when
    if glass is not None:
        require(
            set(arrive) == {"ore-guard", "ore-partner"}
            and spoken == left == glass + 12
            and step == left + 6
            and chased == left + 12
            and (bay is None or bay == chased + 6),
            "different pursuit",
        )
    else:
        require(
            not arrive and spoken is None and chased is None,
            "no automatic identification",
        )
    return dict(
        subject=q["subject"],
        team=q["team"],
        seed=q["seed"],
        opener=who,
        carrier=r["carrier"],
        glass=glass,
        left=left,
        firstPossibleCall=spoken,
        entered=step,
        pursuit=chased,
        actualArrival=bay,
        visiblePursuit=int(bay is not None and bay <= step),
    )
