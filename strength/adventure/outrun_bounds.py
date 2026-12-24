"""Deterministic pursuit bounds. The runner moves next, in a corridor with equal movement cost."""

from dataclasses import dataclass

from .chain_catalog import require
from .grid_policy import consistent


@dataclass(frozen=True)
class Lead:
    gap: int
    speed: int
    pursuer: int
    reach: int = 5
    # Number of additional pursuer Dashes that require no save.
    allowance: int = 0

    def __post_init__(self):
        require(
            all(
                isinstance(v, int) and v > 0 and v % 5 == 0
                for v in (self.gap, self.speed, self.pursuer, self.reach)
            )
            and self.allowance >= 0,
            "invalid measured gap",
        )


def arrival(lead, *, moves_first=True):
    """Best possible times *for the pursuer*. A Dash pays for movement, never for a grab.

    No turns are rolled here. We even allow every endurance save to pass.
    The fleeing actor walks at full Speed, without needing a future roll.
    """
    d = lead.gap
    h = lead.pursuer
    r = lead.speed
    limit = lead.reach
    gain = 2 * h - r
    offset = 0 if moves_first else r

    def earliest(extra):
        # On the last turn, reserve h feet's worth of movement if the
        # action must still be available. Never cross the other token.
        if d + r - offset <= limit + 2 * h - extra:
            return 1
        if gain <= 0 or limit + 2 * h - extra - r < 5:
            return None
        missing = d - limit + extra - offset
        return max(1, (missing + gain - 1) // gain)

    touch = earliest(0)
    action = earliest(h)
    return touch, action


def witness(lead, *, moves_first=True):
    # Independent finite recurrence. A repeated or increasing distance
    # means no later turn can improve the unachieved bound.
    gap = lead.gap
    touch = None
    action = None
    turn = 0
    while True:
        turn += 1
        begin = gap
        if moves_first or turn != 1:
            gap += lead.speed
        if gap <= lead.reach + lead.pursuer:
            return touch or turn, turn
        gap = max(5, gap - 2 * lead.pursuer)
        if gap <= lead.reach and touch is None:
            touch = turn
        if gap >= begin:
            return touch, action


def test(lead):
    reach, attempt = arrival(lead)
    consistent(
        (reach, attempt) == witness(lead),
        "time bound differs from step-by-step movement",
    )
    if lead.gap <= lead.reach:
        kind = "adjacent"
    elif reach is None:
        kind = "separated"
    elif attempt is None:
        kind = "dash-only"
    else:
        kind = "attempt"
    necessary = (
        0
        if attempt is None
        else max(
            0,
            (
                lead.gap
                - lead.reach
                + attempt * (lead.speed - lead.pursuer)
                + lead.pursuer
                - 1
            )
            // lead.pursuer,
        )
    )
    return {
        "pace": lead.speed,
        "maximum": 2 * lead.pursuer,
        "margin": lead.speed - 2 * lead.pursuer,
        "reach": reach,
        "attempt": attempt,
        "minimumSaves": max(0, necessary - lead.allowance) if attempt else None,
        "ability": kind,
    }


def speed(level):
    require(type(level) is int and 0 <= level <= 5, "unsupported stamina")
    return 30 - 5 * level


def assess(route, forward, wear, rush, *, held=False, active=True):
    # Facing across a straight street. An unknown shortcut can never
    # improve upon 2*Speed in the direction of the runner's travel.
    free = max(0, 4 - rush[1])
    info = test(Lead(route, speed(wear[0]), speed(wear[1]), allowance=free))
    consistent(0 <= forward <= route, "bad projection")
    if not active or held or max(wear) >= 5:
        for key in ("attempt", "reach", "minimumSaves"):
            info[key] = None
        info["ability"] = "held" if held else "inactive"
    return info | {
        "forward": forward,
        "gap": route,
        "secure": int(info["ability"] == "separated" and forward > 5),
    }
