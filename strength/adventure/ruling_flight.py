"""1C. A planned carry and the first legal response at each post, without hindsight."""

from dataclasses import dataclass
from functools import lru_cache

from . import grid_policy as policy
from . import museum_evidence as face
from . import museum_flight as flight
from . import museum_lane as grid
from .chain_catalog import require
from .museum_floor import die
from .wing_turn import SOUTH, movement


@dataclass(frozen=True)
class Flight:
    # These are separate preparations, not a menu after seeing any die.
    grab: str = "secure"
    armor: str = "self"
    climb: bool = False
    post: str = "one"
    entry: str = "stand"

    def __post_init__(self):
        require(
            self.grab in ("secure", "free", "blocked")
            and self.armor in ("self", "both", "owl", "expired")
            and self.post in ("one", "two", "warning", "hands")
            and self.entry in ("stand", "door"),
            "unknown plan",
        )

    @property
    def protection(self):
        return self.armor in ("both", "owl")

    @property
    def targets(self):
        return {
            "self": ["wizard"],
            "both": ["wizard", "owl"],
            "owl": ["owl"],
            "expired": ["wizard", "owl"],
        }[self.armor]


PLANS = {
    "care": Flight(),
    "ward": Flight(armor="both"),
    "reserve": Flight(armor="owl"),
    "lost-ward": Flight(armor="expired"),
    "free": Flight(grab="free"),
    "blocked": Flight(grab="blocked"),
    "high": Flight(climb=True),
    "high-ward": Flight(climb=True, armor="both"),
    "double": Flight(post="two"),
    "double-ward": Flight(post="two", armor="both"),
    "high-double": Flight(post="two", climb=True),
    "high-double-ward": Flight(post="two", climb=True, armor="both"),
    "warn": Flight(post="warning"),
    "warn-ward": Flight(post="warning", armor="both"),
    "warn-high": Flight(post="warning", climb=True),
    "warn-both": Flight(post="warning", climb=True, armor="both"),
    "lantern": Flight(post="hands"),
    "door": Flight(entry="door"),
    "door-ward": Flight(entry="door", armor="both"),
}


@lru_cache(maxsize=2)
def path(high):
    # Only the open east aisle has the confirmed thirty-foot ceiling.
    # Return to the original height BEFORE entering the next hall.
    out = []
    for e in flight.path(True, False):
        if high and e.part == "east aisle":
            x, y, _ = e.to
            if 0 <= y <= 5:
                e = grid.Edge((x, y, {5: 3, 4: 4, 3: 5, 2: 5, 1: 5, 0: 5}[y]), e.part)
                if y == 0:
                    out.append(e)
                    out.extend(grid.Edge((x, y, h), e.part) for h in (4, 3, 2))
                    continue
        out.append(e)
    for alt in (False, True):
        grid.verify(out, alt, True)
    return tuple(out)


def contest(seed, n, plan, alt):
    order = flight.initiative(seed, n)
    if plan.grab == "blocked":
        return {
            "stop": "need-another-carrier",
            "events": [],
            "order": order,
            "at": None,
            "feet": None,
            "moves": 0,
            "location": None,
        }
    start = 7506
    t = start + 6 * int(order.index("owl") < order.index("wizard"))
    relative = order[order.index("wizard") + 1 :] + order[: order.index("wizard")]
    on_watch = plan.entry == "stand" and relative.index("west") < relative.index("owl")
    ac = 14 if plan.protection else 11
    fired = set()
    log = []
    pos = grid.INSIDE
    walked = 0
    index = 0
    turns = 0
    route = path(plan.climb)

    def result(stop):
        return dict(
            stop=stop,
            order=order,
            events=log,
            at=t,
            feet=walked,
            moves=turns,
            location=pos,
        )

    def shoot(name, origin, timing):
        require(name not in fired, "a single spear per guard")
        dist = grid.span(origin, pos, alt)
        require(0 < dist <= 60, "spear out of reach")
        fired.add(name)
        faces = [
            die(seed, n, "spear/" + name + "/" + str(i))
            for i in range(1 + int(dist > 20))
        ]
        hit = min(faces) + 3 >= ac
        log.append([t, "spear", name, origin, pos, timing, dist, faces, hit, ac])
        if hit:
            log.append([t, "drop", pos])
        return hit

    if plan.entry == "stand":
        require(
            face.aperture((5, 4), face.NORTH, True, False)
            and grid.span((*face.NORTH, 0), pos, alt) <= 30,
            "blocked return",
        )
        log.extend([[start, "open-door"], [start, "magic-return", pos]])
    else:
        # The visible cue is the owl approaching the door. The caster
        # readied an opening, not an extra turn for either participant.
        walked = movement(SOUTH, alt)
        log.extend(
            [
                [start - 6, "return-in-passage", (*face.NORTH, 0)],
                [start, "ready-door"],
                [t, "door-reaction"],
                [t, "fly-in", walked],
            ]
        )
    if on_watch:
        log.append(
            [
                start + 6 * int(order.index("west") < order.index("wizard")),
                "watch-stand",
            ]
        )
    log.append([t, "take", plan.grab])
    if on_watch:
        trapped = die(seed, n, "owl/hold") + 1 < 11
        log.append([t, "ready-grab", trapped])
        if shoot("west", (*face.WEST, 0), "ready"):
            return result("dropped-in-V13")
        if trapped:
            return result("held-in-V13")

    # The incoming south path has two diagonal steps. Reset parity on each
    # later turn. No second action after an exceptional interaction.
    while index < len(route):
        turns += 1
        budget = (60 if plan.grab == "secure" else 120) - walked if turns == 1 else 120
        begin = index
        spent = 0
        odd = False
        while index < len(route):
            edge = route[index]
            cost, parity = edge.debit(pos, odd, alt)
            if spent + cost > budget:
                break
            index += 1
            pos = edge.to
            odd = parity
            spent += cost
            walked += cost
            if edge.part == "emerge" and plan.post == "warning":
                # Both on watch before entry, at the same posts as the
                # prior two-sentries control. This is NOT a silent alarm.
                if shoot("aisle", (-1, 3, 0), "ready") or shoot(
                    "partner", (-2, 6, 0), "ready"
                ):
                    log.append([t, "move", begin, index, budget, spent, pos])
                    return result("dropped-in-V12")
        policy.consistent(begin < index and spent <= budget, "flight budget")
        log.append([t, "move", begin, index, budget, spent, pos])
        if pos == grid.GARDEN:
            t += 6
            return result("street")
        zone = route[index - 1].part
        if zone in ("emerge", "east aisle") and plan.post not in ("hands", "warning"):
            # Lantern in one hand, spear in the other. A shield is not
            # simultaneously equipped. A second patrol line is a control.
            for who, home in [("aisle", (-2, 2, 0)), ("partner", (-2, 6, 0))]:
                if who == "partner" and plan.post != "two":
                    break
                if who in fired:
                    continue
                if shoot(who, home, "turn"):
                    return result("dropped-in-hall")
        elif zone == "duct":
            # The bird cannot count on concealment inside a 3 ft aperture.
            # No new roll without verifying the two end sight lines.
            return result("sight-pending")
        else:
            require(
                zone
                in (
                    "V15",
                    "stairs",
                    "attic",
                    "skylight",
                    "outside",
                    "edge",
                    "descent",
                    "emerge",
                    "east aisle",
                ),
                "unresolved line",
            )
        t += 6
    raise ValueError("route truncated")
