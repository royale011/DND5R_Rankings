"""First Abveku action, including spillover after an incapacitation.

The referee alone sees actual saves, armor, dice, HP and reaction budgets.
A policy is passed only perceived signs, affiliation, intent and public geometry.
"""

from dataclasses import dataclass, field
from functools import lru_cache
from typing import NamedTuple

from . import enemy_decisions as policy
from .chain_catalog import require
from .landro_return import Player, Stream
from .militia_saves import Reserve
from .social_actions import flags

GUARD, GUIDE = 1, 2


@dataclass(frozen=True)
class Plan:
    board: str = "packed-distant"
    signal: int = 15
    shift: bool = True
    continue_swings: bool = True
    approach: str = "rush"
    risk: str = "avoid"
    order: str = "before"
    visible: int = 15
    magic: bool = False
    cover: bool = True
    active: bool = True
    defenses: bool = True
    allow_move: bool = True

    def __post_init__(self):
        flags(
            self.shift,
            self.continue_swings,
            self.magic,
            self.cover,
            self.active,
            self.defenses,
            self.allow_move,
        )
        require(
            self.approach in ("rush", "look", "fixed")
            and self.risk in ("avoid", "accept")
            and self.order in ("before", "after")
            and all(type(m) is int and 0 <= m <= 15 for m in (self.signal, self.visible)),
            "unsupported perception setting",
        )


class Attack(NamedTuple):
    target: int
    point: int
    moved: int
    reach: int
    hit: bool
    critical: bool
    damage: int
    fell: bool


@dataclass
class Contact:
    people: list
    point: int
    movement: int
    initial: int
    multi: bool
    stunned: int = 0
    frozen: int = 0
    friends: int = 0
    exposed: int = 0
    attacks: list = field(default_factory=list)
    attacks_after_down: int = 0
    redirected: bool = False
    dance_used: bool = False
    reserve: Reserve | None = None

    def down(self):
        return sum((not p.hp) << i for i, p in enumerate(self.people))

    def save(self, i, links, stat):
        owner = self.people[i]
        base = getattr(owner.h.entry.seat, stat) - owner.h.aura
        disabled = self.down() | self.frozen | self.stunned
        return base + max(
            (p.h.aura for j, p in enumerate(self.people) if not disabled >> j & 1 and links[i][j] <= 10),
            default=0,
        )


class Dice:
    """An independent tape per opening. Same event indices under alternate policies."""

    def __init__(self, seed):
        self.rng = Stream(seed)
        self.cache = {}

    def d(self, name, n=20):
        k = (name, n)
        if k not in self.cache:
            self.cache[k] = self.rng.number(name, n)
        return self.cache[k]

    def damage(self, name, n, faces):
        return sum(self.d((name, j).__repr__(), faces) for j in range(n))


@lru_cache(4096)
def tape(seed):
    return Dice(seed)


def initiative_load(team, defenses):
    people = [Player(h, h.hp) for h in team]
    if defenses:
        for p in people:
            if (
                p.h.cls == "Wizard"
                and p.h.knows("Mage Armor")
                and p.h.armor == 13 + p.h.dex
                and not p.spend("Mage Armor", 1)
            ):
                p.h = p.h._replace(armor=10 + p.h.dex)
    return people


def dance(contact, panel, config, dice):
    source = panel["positions"][contact.point]
    # All initial saves are simultaneous, using the same pre-dance aura.
    impaired = 0
    for j, feet in enumerate(source["reach"]):
        if feet > 20:
            continue
        event = f"dance/{j}"
        roll = dice.d(event)
        mod = contact.save(j, panel["links"], "wis_save")
        if roll + mod >= 18:
            continue
        if not contact.reserve or not contact.reserve.resolve(
            contact.people, panel["links"], j, roll, mod, 18, contact.stunned | impaired, dice, event
        ):
            impaired |= 1 << j
    contact.frozen = impaired
    contact.dance_used = True
    for j, feet in enumerate(source["other"][:2]):
        if feet > 20:
            continue
        contact.exposed |= 1 << j
        # Glabrezu has +7 Wisdom. Do not label an untagged ability a spell.
        roll = dice.d(f"friend/{j}")
        if config.magic:
            roll = max(roll, dice.d(f"mr/{j}"))
        if roll + 7 < 18:
            contact.friends |= 1 << j
    require(all(d > 20 for d in source["other"][2:]), "militia has entered the effect")


def roll_attack(
    p, *, disabled, adjacent, covered, config, dice, key, bonus, count, faces, flat, paralyzed=None
):
    require(p.hp > 0, "no attacks on a fallen target")
    roll = dice.d(key + "/hit")
    if disabled:
        roll = max(roll, dice.d(key + "/advantage"))
    ac = p.h.armor + 2 * covered + 5 * int(getattr(p, "shielded", False))
    if roll == 1 or (roll != 20 and roll + bonus < ac):
        return False, False, 0
    # A declared hit is perceptible. Neither total nor future damage is given
    # to the reacting character. One reaction only, not one per attack.
    if config.defenses and not disabled and p.reaction and p.spend("Shield", 1, reaction=True):
        p.shielded = True
        if roll != 20 and roll + bonus < ac + 5:
            return False, False, 0
    critical = roll == 20 or (adjacent and (disabled if paralyzed is None else paralyzed))
    harm = flat + dice.damage(key + "/damage", count * (2 if critical else 1), faces)
    if config.defenses and not disabled and p.reaction:
        if p.h.entry.seat.reliable:
            p.reaction = False
            harm //= 2
        elif p.h.cls == "Monk" and p.h.running:
            p.reaction = False
            harm = max(0, harm - dice.d(key + "/deflect", 10) - p.h.dex - 13)
    p.harm(harm)
    return True, critical, harm


class Encounter:
    """One fixed geometric ruling. Neither targeting cache is shared across scenes."""

    def __init__(self, panel, config):
        self.board = panel
        self.config = config
        self.intent = policy.approach(
            panel, prefer=config.approach, friendly=config.risk, ready=config.active, visible=config.visible
        )
        require(self.intent is not None, "no visible combatant")
        self.cache = {}

    def next_claw(self, state, focus):
        c = self.config
        seen = policy.observe(
            sight=c.visible,
            moving=c.signal,
            freeze=state.frozen,
            down=state.down(),
            threats=(1 << GUIDE) | (1 << GUARD),
        )
        press = c.allow_move and bool(state.attacks)
        key = (state.point, state.movement, focus, seen, press)
        if key not in self.cache:
            self.cache[key] = policy.target(
                self.board, state.point, state.movement, seen, focus=focus, shift=c.shift, press=press
            )
        return self.cache[key]

    def start(self, team):
        b, c, a = self.board, self.config, self.intent
        start = b["positions"][a.point]
        state = Contact(initiative_load(team, c.defenses), a.point, 40 - start["feet"], a.point, a.multi)
        return state

    def run(self, team, dice, *, started=None):
        b, c, a = self.board, self.config, self.intent
        state = self.start(team) if started is None else started
        if a.multi and c.active and c.order == "before":
            dance(state, b, c, dice)
        focus = GUARD
        for swing in range(4 if a.multi else 1):
            if not c.continue_swings and state.down() >> focus & 1:
                break
            choice = self.next_claw(state, focus)
            if choice is None:
                break
            j, point, cost = choice
            if j != focus:
                if state.down() >> focus & 1:
                    state.attacks_after_down += 1
                else:
                    state.redirected = True
            focus = j
            state.movement -= cost
            state.point = point
            pos = b["positions"][point]
            reach = pos["reach"][j]
            require(state.movement >= 0 and reach <= 10, "infeasible claw")
            hit, crit, harm = roll_attack(
                state.people[j],
                disabled=bool((state.frozen | state.stunned) >> j & 1),
                paralyzed=bool(state.frozen >> j & 1),
                adjacent=reach <= 5,
                covered=c.cover and pos["cover"][j],
                config=c,
                dice=dice,
                key=f"claw/{swing}",
                bonus=11,
                count=3,
                faces=8,
                flat=6,
            )
            state.attacks.append(Attack(j, point, cost, reach, hit, crit, harm, not state.people[j].hp))
        if a.multi and c.active and c.order == "after":
            dance(state, b, c, dice)
        return state
