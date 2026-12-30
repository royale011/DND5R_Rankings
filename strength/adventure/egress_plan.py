"""Visible action and exit budget. The caller never passes a monster, a
future roll, the private initiative array, or an evaluation of a replay.
"""

from dataclasses import dataclass
from itertools import product

from .chain_catalog import require
from .rally_knowledge import describe


@dataclass(frozen=True)
class Kit:
    speed: int
    climb: bool
    swift: bool
    prone: bool
    quick: bool
    action: bool
    healthy: bool
    feather: bool
    spell_slots: int
    free_quick: bool

    def __post_init__(self):
        require(self.speed >= 0 and self.spell_slots >= 0, "unpaid kit")


def kit(p):
    a = describe(p)
    return Kit(
        a.speed,
        a.climb,
        a.swift,
        bool(p.life.prone),
        bool(a.word or a.lay),
        a.touch,
        a.tough,
        "Feather Fall" in p.available and not p.silenced and not p.rage,
        sum(p.slots),
        bool(a.lay or (a.word and p.stock["slotless"])),
    )


def rise_price(actor, z):
    require(z in (70, 75, 80), "bad lookout")
    return (
        ((actor.speed // 2) if actor.prone else 0)
        + (5 if z == 70 else 0)
        + (85 - z) * (1 if actor.climb else 2)
        + 5
    )


def down_prices(actor, x, *, upper=True):
    """From the floor (including the step to the well) through L16."""
    require(x in (0, 5), "bad lane")
    return (5,) + (5 if actor.climb else 10,) * (17 if upper else 14) + (10,) * (5 + x // 5) + (5,)


def turns(costs, speed, swift, *, first=0):
    """Do not move half a square or carry leftover feet to the next turn."""
    budget = first
    count = 0
    for bill in costs:
        if bill > budget:
            budget = speed * (2 + int(swift))
            require(budget >= bill, "immobile return")
            count += 1
        budget -= bill
    return count


@dataclass(frozen=True)
class Window:
    now: bool
    protected: bool
    grant: bool
    marginal: bool
    slack: int
    feather_after: bool
    climb_cost: int
    left: int
    first_drop: int


def forecast(a, z, x, remaining, *, line, aid=True):
    """Earliest legal rescue followed by a disengaged departure.

    'protected' tests the action budget to reach one rung down this turn,
    not an all-clear from attacks. 'grant' only records current line access.
    A projected climb may still fail and a blocker may move. A possible
    spell is a second route, not an assumed success at a future turn.
    """
    require(remaining >= 1 and a.speed >= 10, "invalid clock")
    climb = rise_price(a, z)
    costs = down_prices(a, x)
    need = sum(costs[:2])
    # Pay Dash once. A bonus-action Dash can preserve an action, but
    # the same bonus action cannot also heal.
    options = []
    for dash, bonus, quick in product((0, 1), repeat=3):
        if (bonus and not a.swift) or (not aid and quick):
            continue
        if aid and not (a.quick if quick else a.action):
            continue
        main = int(aid and not quick)
        side = int(aid and quick)
        if main + dash > 1 or side + bonus > 1:
            continue
        extra = a.speed * (1 + dash + bonus) - climb
        if extra < 0:
            continue
        disengage = not (main + dash) or bool(a.swift and not (side + bonus))
        ready = disengage and extra >= need
        free = not aid or (quick and a.free_quick)
        flight = a.feather and a.spell_slots > int(not free)
        options.append((ready, disengage, extra, flight))
    can = bool(options)
    immediate, _, left, flight = max(options, default=(False, False, 0, False))
    # If the first turn is used up getting to the casualty, allow a
    # second turn for treatment. Reserve an action to leave melee reach.
    wait = 0 if can else 1
    head = left if immediate else 0
    if not immediate:
        wait += 1
        head = a.speed * (1 + int(a.swift))
    slack = remaining - 1 - wait - turns(costs, a.speed, a.swift, first=head)
    return Window(can, immediate, line, not a.healthy, slack, flight, climb, left, need)


def stair(a, z):
    """Move two squares up the wall (or one in the lower comparison).
    The line remains reserved for the descending collector."""
    require(z in (75, 80), "unpriced staging point")
    return int(a.prone) * (a.speed // 2) + 5 + (z - 70) * (1 if a.climb else 2)


def decide(forecast_, *, urgent, policy):
    require(policy in ("regular", "limit", "early", "always"), "unknown response")
    if policy == "always":
        return "go"
    if forecast_.slack < 0:
        return "return"
    # No extra score for risk aversion. The cautious control only
    # attempts a rescue with an immediate, protected way off the floor.
    if policy == "limit":
        return "go" if forecast_.protected and forecast_.grant else "return"
    if forecast_.now and forecast_.protected and forecast_.grant:
        return "go"
    if policy == "early" and forecast_.now:
        return "go"
    if urgent and forecast_.now and forecast_.slack > 0:
        return "go"
    if forecast_.marginal and not forecast_.protected:
        return "return"
    if forecast_.slack < 1 and not forecast_.protected:
        return "return"
    return "go" if forecast_.now else "return"
