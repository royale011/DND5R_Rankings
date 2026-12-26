"""Decisions from perceived events, separated from the authority that applies combat rules."""

from dataclasses import dataclass

from .chain_catalog import require


@dataclass(frozen=True)
class Signs:
    # Only combatants in the attacker's field of awareness. A missing reaction
    # by itself is not evidence of a failed save.
    visible: int
    stopped: int
    fallen: int
    threatening: int

    def __post_init__(self):
        require(
            all(
                type(v) is int and 0 <= v < 16
                for v in (self.visible, self.stopped, self.fallen, self.threatening)
            ),
            "invalid observation",
        )
        require(
            not ((self.stopped | self.fallen | self.threatening) & ~self.visible)
            and not self.stopped & self.fallen,
            "impossible observation",
        )


def observe(*, sight, moving, freeze, down, threats):
    """Translate actual signs, not check totals, into the observer's information."""
    return Signs(sight, moving & freeze & sight & ~down, down & sight, threats & sight & ~down)


@dataclass(frozen=True)
class Assault:
    point: int
    multi: bool
    reason: str


def approach(board, *, prefer="rush", friendly="avoid", ready=True, visible=15, known_allies=3):
    """Choose a line before any saving throw. No slot, health, AC or save information."""
    require(prefer in ("rush", "look", "fixed") and friendly in ("avoid", "accept"), "unreviewed approach")
    require(type(ready) is bool and 0 <= visible < 16 and 0 <= known_allies < 4, "bad view")
    points = board["positions"]
    available = [
        i for i, p in enumerate(points) if any(visible >> j & 1 and d <= 10 for j, d in enumerate(p["reach"]))
    ]
    if not available:
        return None

    def unsafe(i):
        return ready and any(known_allies >> j & 1 and d <= 20 for j, d in enumerate(points[i]["other"][:2]))

    safe = [i for i in available if not unsafe(i)]
    multi = True
    if friendly == "avoid":
        if not safe:
            # The Multiattack text includes the available dance. Do not keep
            # all four claws while silently turning it off.
            multi = False
        else:
            available = safe

    def score(i):
        p = points[i]
        distance = [v for j, v in enumerate(p["reach"]) if visible >> j & 1]
        crowd = sum(d <= 20 for d in distance) if multi and ready else 0
        room = int(
            prefer == "look"
            and p["feet"] < 40
            and any(
                cost and min(points[k]["reach"][j] for j in range(4) if visible >> j & 1) <= 5
                for k, cost in enumerate(board["moves"][i])
            )
        )
        return (
            crowd,
            room,
            sum(v <= 5 for v in distance),
            sum(v <= 10 for v in distance),
            -abs(p["to"][1]),
            -p["feet"],
        )

    selected = max(available, key=score)
    return Assault(selected, multi, "single" if not multi else "clear" if not unsafe(selected) else "exposed")


def target(board, point, remaining, signs, *, focus=None, shift=True, press=True):
    """One claw at a time. An uncovered immobile opponent at 5 ft is a real opportunity."""
    require(isinstance(signs, Signs) and 0 <= remaining <= 40, "observations required")
    options = []
    standing = signs.visible & ~signs.fallen
    start = board["positions"][point]
    for i, cost in enumerate(board["moves"][point]):
        if cost is None or cost > remaining or cost and not press:
            continue
        end = board["positions"][i]
        # Don't leave an active foe's known five-foot reach for a speculative gain.
        if cost and any(
            standing >> j & 1 and not signs.stopped >> j & 1 and start["reach"][j] <= 5 < end["reach"][j]
            for j in range(4)
        ):
            continue
        for j, d in enumerate(end["reach"]):
            if not standing >> j & 1 or d > 10:
                continue
            still = bool(shift and signs.stopped >> j & 1)
            priority = (
                still and d <= 5,
                still,
                focus == j,
                d <= 5,
                not end["cover"][j],
                bool(signs.threatening >> j & 1),
                -d,
                -cost,
            )
            # Physical position, not class or list order, breaks an otherwise exact tie.
            x, y, _ = board["team"][j]
            options.append(((*priority, x, -abs(y), y), j, i, cost))
    if not options:
        return None
    _, person, end, cost = max(options)
    return person, end, cost
