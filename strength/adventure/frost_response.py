"""ICC 16. Rescue windows between a verified breath and the patient's next turn.

Short, legal witnesses. Never infer free recovery, full dock access, or a
player's preferences from a successful response.
"""

import json
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

from strength.adventure import grid_policy, lifeline_grid
from strength.adventure.chain_catalog import read, require
from strength.adventure.validation import digest

PIN = Path(__file__).with_name("frost_sources.json")


def verify():
    pins = json.loads(PIN.read_text())
    require(len(pins) == 47, "missing source")
    for k, h in pins.items():
        require(digest(read(*k.split("#"))) == h, "source changed: " + k)
    return digest(pins)


def blocked(gap, *, present=True):
    require(
        type(gap) is int and gap >= 0 and type(present) is bool, "missing dragon state"
    )
    return present and gap <= 60


def avert(hp, damage, *, temp=0, ward=False):
    """Acute non-massive damage. No healing occurs on a Death Ward trigger."""
    require(
        all(type(v) is int and v >= 0 for v in (hp, damage, temp))
        and hp
        and type(ward) is bool,
        "invalid patient",
    )
    body = max(0, hp - max(0, damage - temp))
    return (
        (1 if ward and not body else body),
        max(0, temp - damage),
        ward and bool(body),
    )


def death(d20, gap, *, present=True, successes=0, failures=0, bonus=0):
    """Resolve this death save only. A blocked 20 still meets the ordinary DC."""
    require(
        type(d20) is int
        and 1 <= d20 <= 20
        and type(bonus) is int
        and bonus >= 0
        and all(type(i) is int and 0 <= i < 3 for i in (successes, failures)),
        "invalid save",
    )
    if d20 == 20 and not blocked(gap, present=present):
        return "awake", 0, 0
    if d20 == 1:
        failures += 2
    elif d20 + bonus >= 10:
        successes += 1
    else:
        failures += 1
    if successes >= 3:
        return "stable", 0, 0
    return ("dead" if failures >= 3 else "down"), successes, failures


def consume(dealt, missing, gap, *, present=True):
    """Actual damage after defenses. Suppression applies to the Abomination too."""
    require(all(type(x) is int and x >= 0 for x in (dealt, missing)), "not damage")
    return dealt, 0 if blocked(gap, present=present) else min(missing, dealt)


def clear_window(studies, *, concentration=True, valid=True):
    """Only the caster's uninterrupted Maze. Not a probability the airship arrives.
    A return after the last needed action cannot undo it; count earlier Study attempts only.
    """
    require(
        type(studies) is int
        and 0 <= studies <= 100
        and type(concentration) is type(valid) is bool,
        "unbound study",
    )
    if not valid or not concentration or studies == 100:
        return F(0)
    return F(15, 20) ** studies


@dataclass(frozen=True, order=True)
class Tools:
    speed: int = 30
    door: bool = False
    maze: bool = False
    ward: bool = False
    word: bool = False
    gratis: bool = False
    touch: bool = False
    heal: bool = False
    lay: bool = False
    light: bool = False
    focus: int = 0
    mercy: bool = False
    surge: bool = False
    potion: bool = False
    attacks: int = 1

    def __post_init__(self):
        require(
            type(self.speed) is int
            and 0 <= self.speed <= 100
            and type(self.focus) is int
            and 0 <= self.focus <= 16
            and type(self.attacks) is int
            and 1 <= self.attacks <= 3
            and all(
                type(v) is bool
                for k, v in vars(self).items()
                if k not in ("speed", "focus", "attacks")
            )
            and (not self.gratis or self.word),
            "malformed resources",
        )


@dataclass(frozen=True)
class Window:
    distance: int
    slowed: bool = False
    consent: bool = True
    hand: bool = True
    before_injured: bool = True
    # The next healer's ability to act despite outside interference must
    # be independently established for this upper comparison.
    protected: bool = False
    shove: bool = False
    used: int = 0

    def __post_init__(self):
        require(
            type(self.distance) is int
            and self.distance % 5 == 0
            and 15 <= self.distance <= 65
            and type(self.used) is int
            and self.used >= 0
            and self.used % 5 == 0
            and all(
                type(v) is bool
                for k, v in vars(self).items()
                if k not in ("distance", "used")
            ),
            "no staging",
        )


@dataclass(frozen=True)
class Response:
    method: str
    gap: int
    cost: tuple
    combined: bool = False

    def __post_init__(self):
        require(
            0 < self.gap
            and self.cost
            and sum(action.startswith("slot") for action in self.cost) <= 1,
            "slot limit",
        )


def bonus(t, *, spent):
    if t.lay:
        return "hands/1"
    if t.light:
        return "light/1"
    if t.potion:
        return "vial/1"
    if t.gratis:
        return "origin/word"
    if t.word and not spent:
        return "slot/word"
    return None


def healing(t, distance):
    """Adjacent helper at the side of the old tile. Straight clear side lane."""
    if distance <= t.speed + 5:
        if t.lay:
            return "hands/1"
        if t.potion:
            return "vial/1"
        if t.touch:
            return "slot/cure"
        if t.mercy and t.focus:
            return "focus/heal"
    if distance <= t.speed + 60:
        if t.light:
            return "light/1"
        if t.gratis:
            return "origin/word"
        if t.word:
            return "slot/word"
        if t.heal:
            return "slot/heal"
    return None


def options(t, helper, window):
    """Three legal escape families plus removing the source. Initial actors
    are adjacent to the downed ally; pre-agreed direction and destination.
    All moves use non-overlapping parallel lanes. No obstacles or extra foes.
    """
    gap = window.distance
    if not blocked(gap):
        now = healing(t, 0)
        if now:
            yield Response("ordinary", gap, (now,))
        return
    step = 65 - gap
    speed = t.speed // 2 if window.slowed else t.speed
    available = max(0, speed - window.used)

    def together(where):
        if not window.protected or not window.before_injured:
            return None
        return healing(helper, where - gap)

    if t.maze:
        one = bonus(t, spent=True)
        if one and not window.slowed:
            yield Response("maze", gap, ("slot/maze", one))
        # The dragon just completed its own turn. During this window it
        # has no Study action before the second ally if Maze is retained.
        backup = healing(helper, 0)
        if backup and window.before_injured:
            yield Response("maze", gap, ("slot/maze", "ally/" + backup), True)
    if window.consent and t.door:
        now = bonus(t, spent=True)
        if now and not window.slowed:
            yield Response("door", 105, ("slot/door", now))
        if later := together(105):
            yield Response("door", 105, ("slot/door", "ally/" + later), True)
    # Enhanced Step of the Wind requires a paid point for the passenger.
    if window.consent and t.focus >= 1 and step <= available + speed:
        if not window.slowed:
            if t.mercy and t.focus >= 2:
                yield Response("wind", 65, ("focus/wind", "focus/heal"))
            if t.touch:
                yield Response("wind", 65, ("focus/wind", "slot/cure"))
        if later := together(65):
            yield Response("wind", 65, ("focus/wind", "ally/" + later), True)
    # A clear corner behind the patient. Approach diagonally one square
    # then follow each 5 ft push. No grapple, attack roll, or damage.
    if window.shove and not window.slowed and step // 5 <= t.attacks and gap >= 30:
        now = bonus(t, spent=False)
        if now and available >= step + (5 if now in ("hands/1", "vial/1") else 0):
            yield Response("push", 65, ("shove",) * (step // 5) + (now,))
        if t.focus and t.mercy and available >= step + 5:
            yield Response(
                "push", 65, ("shove",) * (step // 5) + ("focus/flurry-heal",)
            )
    if not window.hand:
        return
    # Attack (Grapple) and ordinary hauling. An extra Fighter action can
    # buy Dash, never a Magic action. The unconscious ally fails Str/Dex.
    double = step * 2 > available
    if double and not (t.surge and available + speed >= step * 2):
        return
    start = ("grapple", "surge/dash") if double else ("grapple",)
    if not window.slowed:
        now = bonus(t, spent=False)
        if now:
            yield Response("drag", 65, (*start, now))
        if t.mercy and t.focus:
            yield Response("drag", 65, (*start, "focus/flurry-heal"))
    if later := together(65):
        yield Response("drag", 65, (*start, "ally/" + later), True)


@lru_cache(None)
def methods(t, ally, win):
    return tuple(options(t, ally, win))


def geometry():
    batches = {}
    for mode in grid_policy.MODES:
        table = {}
        for x in (6, 7, 10, 12, 13):
            for end in (13, 21):
                # Huge creature occupies columns -2..0 and rows -1..1.
                wyrm = tuple((a, b) for a in range(-2, 1) for b in range(-1, 2))
                patient = (x, 0)
                carrier = (x, -1)
                helper = (x, 1)

                def near(p, mode=mode, wyrm=wyrm):
                    return min(lifeline_grid.feet(mode, p, c) for c in wyrm)

                out = (end, 0)
                dist = lifeline_grid.feet(mode, helper, out)
                table[x, end] = {
                    "mode": mode,
                    "start": near(patient),
                    "landing": near(out),
                    "passenger": lifeline_grid.feet(mode, carrier, patient),
                    "helper": dist,
                    "move": lifeline_grid.feet(mode, carrier, (end, -1)),
                    "afterPounce": near((end - 8, 0)),
                    "blocked": blocked(near(out)),
                    "rankEligible": False,
                }
        batches[mode] = table

    def audit(mode, key, row):
        x, end = key
        grid_policy.consistent(
            row["start"] == x * 5
            and row["passenger"] == 5
            and row["landing"] == end * 5
            and row["afterPounce"] == (end - 8) * 5
            and row["move"] == (end - x) * 5
            and row["helper"] == 5 * max(1, end - x)
            and not row["blocked"],
            "crossing distance",
        )

    decision = grid_policy.choose(batches, audit)
    return [
        dict(v, primary=mode == decision["primary"])
        for mode in grid_policy.MODES
        for v in batches[mode].values()
    ]
