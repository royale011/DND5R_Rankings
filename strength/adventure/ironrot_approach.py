"""VEoR, the journey and the broken rod. No extra encounter per route or rest."""

from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from itertools import pairwise, product
from math import ceil

from .chain_catalog import require
from .landro import navigation
from .social_actions import chance, flags

MEETINGS = ("Mercy", "Kalyth", "blade-scouts")


@lru_cache(None)
def legs(p, count, search=0):
    """Minimum travel-only time on a declared itinerary. Forced marching is NOT free."""
    require(type(p) is F and 0 <= p <= 1 and count in (1, 2, 3, 4) and search in (0, 1, 2, 3), "leg")
    hours = Counter({0: F(1)})
    single = Counter()
    for a, b in product(range(1, 5), repeat=2):
        single[a + b] += p / 16
        single[(a + b) * 2] += (1 - p) / 16
    for stage in range(count + search):
        upcoming = Counter()
        cost = single if stage < count else {i: F(1, 4) for i in range(1, 5)}
        for travel, w in hours.items():
            for n, q in cost.items():
                upcoming[travel + n] += w * q
        hours = upcoming
    require(sum(hours.values()) == 1, "bad journey distribution")
    return tuple(sorted(hours.items()))


def itinerary(stops):
    """Advance at most one new printed wilderness meeting per change of location."""
    require(
        stops
        and stops[0] == "portal"
        and stops[-1] == "Landro"
        and all(t in ("portal", "camp", "wreck", "Ialos", "Landro") for t in stops),
        "route",
    )
    require(all(a != b for a, b in pairwise(stops)) and "Landro" not in stops[:-1], "repeated location")
    events = tuple((i, k) for i, k in enumerate(MEETINGS, 1) if i < len(stops))
    village = stops.index("Ialos") if "Ialos" in stops else 0
    return {
        "legs": len(stops) - 1,
        "events": events,
        "metBothBeforeIalos": village >= 2,
        "allTravelContacts": len(events) == len(MEETINGS),
    }


def rest(*, since_previous, hours, interruptions, inside, glaive):
    """The patrol forbids an uninterrupted rest, not every completed recovery.

    Hours count actual time resting, excluding combat. Longer gaps or unavailable
    safe intervals must be resolved by the caller, not assumed from a duration.
    """
    flags(inside, glaive)
    require(all(type(x) is int and x >= 0 for x in (since_previous, hours, interruptions)), "rest ledger")
    if since_previous < 16:
        return "too-early"
    if inside and glaive and interruptions == 0:
        return "needs-interruption"
    if hours < 8 + interruptions:
        return "unfinished"
    return "completed"


@dataclass(frozen=True)
class Bargain:
    heard_need: bool
    sacred: bool
    assured: bool
    asks_for_rod: bool
    accepts_art: bool
    disclosed_treasure: bool

    def settle(self, *, ring_offered, keep):
        flags(
            self.heard_need,
            self.sacred,
            self.assured,
            self.asks_for_rod,
            self.accepts_art,
            self.disclosed_treasure,
            ring_offered,
        )
        require(keep in ("art", "ring", "neither"), "choose one reward")
        art = self.heard_need and self.sacred and self.assured
        peace = art and self.disclosed_treasure and self.accepts_art
        require(not ring_offered or art, "no offer")
        return {
            "peace": peace,
            "barrierWarning": peace and self.asks_for_rod,
            "shutdownWarning": peace,
            "ring": peace and ring_offered and keep == "ring",
            "art": peace and ring_offered and keep == "art",
        }


def tune(*, piece, permission, working, contact):
    flags(piece, permission, working, contact)
    return piece and permission and working and contact


def equip_ring(*, received, free_slot, identified, quiet_hours):
    flags(received, free_slot, identified)
    require(type(quiet_hours) is int and quiet_hours >= 0, "rest")
    return received and free_slot and quiet_hours >= (1 if identified else 2)


def calibrate(team):
    """Portal to camp, Ialos and Landro. No claim about surviving the travel encounters."""
    people = tuple(x.entry for x in team)
    p = navigation(people)[0]
    base = legs(p, 3)
    helped = legs(navigation(people, True)[0], 3)

    def mass(dist, limit):
        return sum((w for h, w in dist if h <= limit), F(0))

    def avg(dist):
        return sum(h * w for h, w in dist)

    return {
        "hours": avg(base),
        "oneDay": mass(base, 8),
        "twoDays": mass(base, 16),
        "threeDays": mass(base, 24),
        "days": sum(ceil(h / 8) * w for h, w in base),
        "helpHours": avg(helped),
        "helpTwoDays": mass(helped, 16),
        "workshopHours": avg(legs(p, 3, 2)),
        "ruinsHours": avg(legs(p, 3, 3)),
        "extraLegHours": avg(legs(p, 4, 1)),
        "ringOffer": chance(tuple(x.seat.actor for x in people), "Persuasion", 14),
    }


def gates(*, origin, occupied, dais=True):
    """Local 5 ft square anchors, north-west 0,0. Test footprint only, not line of sight."""
    flags(dais)
    shaft = {(1, 0), (1, 1), (2, 0), (2, 1)}
    engine = {(1, 3), (1, 4), (2, 3), (2, 4)} if dais else {(1, 4)}
    unavailable = shaft | engine | set(occupied) | {origin}

    def anchors():
        for x in range(3):
            for y in range(5):
                square = {(x + i, y + j) for i, j in product((0, 1), repeat=2)}
                if square.isdisjoint(unavailable) and any(
                    max(abs(origin[0] - i), abs(origin[1] - j)) <= 2 for i, j in square
                ):
                    yield x, y

    return tuple(anchors())


@dataclass(frozen=True)
class Rod:
    """Separate held fragment, no attunement to the broken rod."""

    piece: int
    held: bool
    spent: bool

    def __post_init__(self):
        require(self.piece in (1, 2, 3) and type(self.piece) is int, "wrong fragment")
        flags(self.held, self.spent)

    def gate(self, *, near, far, visible, clear, ground, action):
        flags(visible, clear, ground, action)
        require(type(near) is int and type(far) is int and near >= 0 and far >= 0, "unknown distances")
        require(self.piece == 2 and self.held and not self.spent and action, "cannot cast")
        require(near <= 10 and far <= 500 and visible and clear and ground, "unverified portal")
        return Rod(2, True, True)

    def new_dawn(self):
        return Rod(self.piece, self.held, False)
