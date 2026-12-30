"""An attack is proposed using the shooter's public view, before any die is drawn."""

from functools import lru_cache
from typing import NamedTuple

from strength.adventure.chain_catalog import require

SHORT = "Shortsword"
LONG = "Longsword"
BOW = "Longbow"
SPEAR = "Spear"
GREAT = "Greatsword"


class Policy(NamedTuple):
    trained: tuple[str, ...]
    respond: bool
    study: bool
    bonus: bool
    estimate_bonus: bool
    step: bool = False
    sweep: str = ""


# The proficiency and physical kit never change. The first two controls
# exclude the selected weapons from training or leave the plan unchanged.
def policies(build):
    if build == "great":
        return {
            mode: Policy(
                (GREAT, SPEAR) if mode != "off" else (SPEAR,), False, True, False, False, sweep=mode
            )
            for mode in ("off", "graze", "sap", "guard")
        }
    if build == "dex":
        narrow = (BOW, LONG)
        all_tools = (BOW, LONG, SHORT)
    else:
        require(build == "str", "unsupported equipment")
        narrow = all_tools = (LONG, SPEAR)
    variants = {
        "ordinary": Policy((), False, True, False, False),
        "passive": Policy(narrow, False, True, False, False),
        "protect": Policy(narrow, True, True, False, False),
        "fixedBonus": Policy(narrow, True, True, True, False),
        "viking": Policy(narrow, True, True, True, True),
    }
    if build == "dex":
        variants.update(
            blade=Policy((LONG, SHORT), True, True, False, False),
            step=Policy((LONG, SHORT), True, True, False, False, True),
            shorts=Policy(all_tools, True, True, False, False),
            fixedShorts=Policy(all_tools, False, True, False, False),
            noFocus=Policy(all_tools, True, False, False, False),
        )
    return variants


class Target(NamedTuple):
    name: str
    feet: int
    bloodied: bool
    prone: bool
    danger: int  # 2: adjacent to visibly injured ally; 1: adjacent to another ally
    open: bool  # not apparently incapacitated
    asleep: bool
    studied: bool
    vexed: bool
    sapped: bool


class Menu(NamedTuple):
    build: str
    hand: str  # the blade alongside the bow, or permanent strength longsword
    ammo: int
    threat: bool
    remaining: int  # attacks in the current Attack action, including this one
    own: bool
    spent: bool
    react: bool
    targets: tuple[Target, ...]
    bow: bool = True
    missing: tuple[str, ...] = ()


class Intent(NamedTuple):
    target: str
    weapon: str
    equip: str
    effect: str
    bonus: bool

    @property
    def physical(self):
        return self.target, self.weapon, self.equip

    @property
    def on_hit(self):
        return ("" if self.effect == "Graze" else self.effect), self.bonus

    @property
    def on_miss(self):
        return self.effect == "Graze"


def offers(menu, foe):
    if menu.react:
        if menu.hand and foe.feet <= 5:
            yield menu.hand, "keep"
        return
    if foe.feet <= 5:
        if menu.hand:
            yield (
                menu.hand,
                "sheathe-after" if menu.build == "dex" and menu.remaining > 1 else "keep",
            )
        elif menu.build == "dex":
            if SHORT not in menu.missing:
                yield SHORT, "draw"
            if LONG not in menu.missing:
                yield LONG, "draw"
        elif menu.build == "great":
            if GREAT not in menu.missing:
                yield GREAT, "draw"
        elif LONG not in menu.missing:
            yield LONG, "draw"
    if menu.ammo:
        if (
            menu.build == "dex"
            and BOW not in menu.missing
            and (menu.bow or not menu.hand)
            and foe.feet <= 600
        ):
            yield BOW, "sheathe" if menu.hand else "keep" if menu.bow else "draw"
        if menu.build in ("str", "great") and 5 < foe.feet <= 60:
            yield SPEAR, "throw"


def candidates(menu):
    return tuple((t, w, h) for t in menu.targets for w, h in offers(menu, t))


def option(menu, policy, foe, weapon, handling):
    trained = weapon in policy.trained
    # A level 13 Fighter can substitute Sap for Vex/Slow when trained.
    # Limit this comparison to defensive Sap and the native Shortsword Vex.
    useful = trained and foe.open and not foe.sapped
    effect = ""
    if trained:
        effect = "Sap"
        if weapon == GREAT and (
            policy.sweep == "graze" or policy.sweep == "guard" and not (useful and foe.danger == 2)
        ):
            effect = "Graze"
        if weapon == SHORT and not (useful and (foe.danger == 2 or menu.remaining <= 1)):
            effect = "Vex"
    return Intent(
        foe.name,
        weapon,
        handling,
        effect,
        bool(menu.own and not menu.spent and policy.bonus and trained and weapon in (LONG, SPEAR)),
    )


def priority(menu, policy, foe, action):
    w = action.weapon
    ranged = w in (BOW, SPEAR)
    weak = ranged and (menu.threat or foe.prone or foe.feet > (150 if w == BOW else 20))
    upper = foe.studied and policy.study or foe.vexed and policy.respond
    protect = policy.respond and action.effect == "Sap" and not foe.sapped and foe.open
    # A nearby foe threatening an injured ally gets first consideration.
    # With comparable shots, protect a second ally before duplicating Sap.
    emergency = protect and foe.danger == 2
    fresh = protect and foe.danger > 0
    # An optional preference for a heavier hit when a prior miss already
    # supplies advantage. No hidden AC, revealed die, or outcome is read.
    premium = policy.estimate_bonus and action.bonus and upper and not weak
    return (
        not foe.asleep,
        not weak,
        emergency,
        foe.danger == 2,
        upper,
        fresh,
        foe.bloodied,
        foe.danger > 0,
        not ranged,
        premium,
        w == SHORT,
        -foe.feet,
    )


def decide(menu, policy, available=None):
    # Iteration order breaks ties. Observations are in visible order, not
    # sorted by the hidden initiative schedule.
    if available is None:
        available = candidates(menu)
    best = chosen = None
    for foe, w, handling in available:
        move = option(menu, policy, foe, w, handling)
        score = priority(menu, policy, foe, move)
        if best is None or score > best:
            best = score
            chosen = move
    return chosen


@lru_cache(16384)
def lookup(menu, policy):
    return decide(menu, policy)


def intercept(menu, policy, move):
    # Declare a destination without knowing the future route, enemy
    # reactions, concealed blockers or the outcome of a trap.
    if not (
        policy.step
        and policy.respond
        and menu.build == "dex"
        and menu.own
        and not menu.react
        and not menu.threat
        and move > 0
        and menu.ammo
        and BOW not in policy.trained
        and BOW not in menu.missing
    ):
        return None
    if not any(w in policy.trained and w not in menu.missing for w in (LONG, SHORT)):
        return None
    choices = [
        t
        for t in menu.targets
        if t.danger == 2 and t.open and not t.sapped and 5 < t.feet <= 5 + move
    ]
    return min(choices, key=lambda t: t.feet).name if choices else None
