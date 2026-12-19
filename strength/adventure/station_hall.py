"""Interleaved first assault on the office. Enemy choice never sees a hidden saving throw."""

from dataclasses import dataclass, field

from .chain_catalog import require
from .pyarados import INSIDE, NOR
from .rescue_targets import Ruling
from .station_breach import Barrier
from .station_events import Station

OFFICE = (NOR, *INSIDE)


@dataclass(frozen=True)
class Siege:
    hp: int = 80
    width: int = 10
    group: str = "tight"
    attack: str = "full"
    cover: bool = True
    reply: bool = True
    ruling: Ruling = Ruling.MISSION

    def __post_init__(self):
        require(
            self.hp in (40, 80, 120)
            and self.width in (5, 10)
            and self.group in ("tight", "wide")
            and self.attack in ("full", "hammers", "passage", "hold"),
            "unregistered controls",
        )


class Targets:
    def __init__(self, row, policy):
        self.room = row["hall"][policy.group]
        self.ranges = self.room["range"]
        sight = self.room["sight"][int(policy.width == 10)]
        self.visible = sum(1 << i for i, v in enumerate(sight["visible"]) if v)
        self.areas = []
        for j, (point, b) in enumerate(zip(self.room["points"], self.room["bursts"], strict=True)):
            if not sight["clear"][j] or b["range"] > 60:
                continue
            mask = sum(1 << i for i, d in enumerate(b["distance"]) if d <= 10)
            self.areas.append((point, mask))
        self.best = {}
        for live in range(1, 32):
            known = live & self.visible
            if not known:
                continue

            def score(pair, known=known):
                p, bits = pair
                # Prefer covering the most visible opponents. At a tie, favour
                # the armed commander and the centreline, not an unseen guard.
                return ((bits & known).bit_count(), bool(bits & known & 1), -abs(p[1]), -p[0])

            self.best[known] = max(self.areas, key=score)

    def burst(self, standing):
        return self.best.get(standing & self.visible)


@dataclass
class Battle:
    row: dict
    policy: Siege
    dice: object
    targets: Targets
    station: Station = field(default_factory=Station)
    trace: bool = False

    def __post_init__(self):
        self.gate = Barrier(self.policy.hp)
        self.guards = tuple(self.station.roster[k] for k in OFFICE)
        self.nor_reaction = True
        self.parry = [False, True, True, True, True]
        self.siege_hp = 294
        self.turn = 0
        self.hits = self.falls = self.ripostes = self.area_hits = self.bolts = self.attacks = self.heard = (
            self.bursts
        ) = 0
        self.first_loss = None
        self.log = []
        self.opened_by_spell = False

    def note(self, *args):
        if self.trace:
            self.log.append((self.turn, *args))

    def up(self):
        return sum(1 << i for i, c in enumerate(self.guards) if c.hp)

    def incoming(self, j, amount, source, critical=False):
        person = self.guards[j]
        standing = bool(person.hp)
        person.harm(amount, critical=critical)
        if not person.hp:
            self.falls |= 1 << j
            if standing and self.first_loss is None:
                self.first_loss = self.turn
        self.note(source, j, amount, person.hp)

    def answer(self, i, which):
        j = self.guards[i]
        if (
            not self.policy.reply
            or self.gate.blocked
            or not self.siege_hp
            or not j.hp
            or not self.targets.visible >> i & 1
        ):
            return
        # Published longbow / heavy crossbow actions, at standard range.
        key = f"inside/{self.turn}/{i}/{which}"
        roll = self.dice.d(key + "/hit")
        if j.prone:
            roll = min(roll, self.dice.d(key + "/other"))
        bonus, number, face, plus = (9, 3, 8, 5) if not i else (3, 2, 10, 1)
        self.bolts += 1
        if roll == 1 or roll != 20 and roll + bonus < 20 + 2 * self.policy.cover:
            return
        amount = self.dice.damage(key + "/damage", number * (1 + (roll == 20)), face) + plus
        self.siege_hp = max(0, self.siege_hp - amount)
        self.note("reply", i, amount, self.siege_hp)

    def guard_turn(self, i):
        person = self.guards[i]
        if not i:
            self.nor_reaction = True
        if i:
            self.parry[i] = True
        if person.dying:
            person.death_save(self.dice.d(f"inside/death/{self.turn}/{i}"))
        if not person.hp:
            return
        person.prone = False
        for n in range(3 if not i else 2):
            self.answer(i, n)

    def visible_target(self):
        choices = [i for i, g in enumerate(self.guards) if g.hp and self.targets.visible >> i & 1]
        if not choices:
            return None
        # A standing threat is easier to hit than a prone one at range.
        return min(choices, key=lambda i: (self.guards[i].prone, self.targets.ranges[i], i != 0, i))

    def stone(self, n):
        if self.gate.blocked:
            amount = self.gate.blow(self.dice, self.turn, n)
            self.note("hammer", n, amount, self.gate.hp)
            return
        i = self.visible_target()
        if i is None:
            return
        self.attacks += 1
        j = self.guards[i]
        key = f"siege/{self.turn}/hammer/{n}"
        roll = self.dice.d(key + "/hit")
        melee = self.targets.ranges[i] <= 10
        if j.prone:
            distant = self.targets.ranges[i] > 5
            roll = (min if distant else max)(roll, self.dice.d(key + "/other"))
        ac = (18 if not i else 17) + 2 * self.policy.cover
        if roll == 1 or roll != 20 and roll + 13 < ac:
            return
        if melee and i and self.parry[i] and self.policy.reply:
            self.parry[i] = False
            if roll != 20 and roll + 13 < ac + 2:
                return
        if not i and self.nor_reaction and self.policy.reply:
            self.nor_reaction = False
            if roll != 20 and roll + 13 < ac + 4:
                self.ripostes += 1
                self.answer(0, "counter")
                return
        self.hits += 1
        amount = self.dice.damage(key + "/dmg", (4 + 2 * int(j.prone)) * (1 + (roll == 20)), 6) + 7
        j.prone = True
        self.incoming(i, amount, "hammer-target", roll == 20)

    def shatter(self, interdict):
        choice = None if self.gate.blocked else self.targets.burst(self.up())
        if not self.gate.blocked and choice is None:
            return
        self.bursts += 1
        if interdict is not None and interdict(self.turn):
            self.note("spell-interrupted")
            return
        self.heard += 1
        if self.gate.blocked:
            # Cover evaluated at the instant of the spell. No retroactive
            # propagation through the hole just made by this same effect.
            amount = self.gate.shatter(self.dice, self.turn)
            self.note("shatter-door", amount, self.gate.hp)
            return
        center, mask = choice
        damage = self.dice.damage(f"siege/{self.turn}/shatter", 7, 8)
        self.note("burst", center, mask, damage)
        for j, person in enumerate(self.guards):
            if person.dead or not mask >> j & 1:
                continue
            self.area_hits += 1
            passed = self.dice.d(f"siege/{self.turn}/con/{j}") + (8 if j == 0 else 2) >= 19
            self.incoming(j, damage // 2 if passed else damage, "thunder")

    def assault(self, interdict=None):
        if not self.siege_hp:
            return
        self.turn += 1
        if self.policy.attack == "hold":
            return
        if self.policy.attack == "passage" and self.gate.blocked:
            if interdict is None or not interdict(self.turn):
                self.gate.blocked = False
                self.gate.method = "passage"
                self.opened_by_spell = True
                self.note("alternate-passage")
            return
        for n in (1, 2):
            self.stone(n)
            if not self.siege_hp:
                return
        if self.policy.attack != "hammers":
            self.shatter(interdict)

    def result(self):
        return {
            "open": int(not self.gate.blocked),
            "destroyed": int(self.gate.hp == 0),
            "doorHP": self.gate.hp,
            "attacker": self.siege_hp,
            "neutralized": int(not self.siege_hp),
            "hammerHits": self.hits,
            "through": self.area_hits,
            "bursts": self.bursts,
            "nor": self.guards[0].hp,
            "norUp": int(bool(self.guards[0].hp)),
            "norDead": int(self.guards[0].dead),
            "norFell": self.falls & 1,
            "up": self.up().bit_count(),
            "dead": sum(p.dead for p in self.guards),
            "dying": sum(p.dying for p in self.guards),
            "anyFall": int(bool(self.falls)),
            "allUp": int(self.up() == 31),
            "allDown": int(not self.up()),
            "shots": self.bolts,
            "reply": self.ripostes,
        }


def sequence(dice):
    # XMM Warrior Commander and the four identical veterans each use
    # their printed initiative. The demon wins an exact tie in this panel.
    return tuple(i for _, i in sorted((-(dice.d(f"siege/init/{i}") + b), i) for i, b in enumerate((7, 9, 3))))


def round_(battle, order, interdict=None):
    for seat in order:
        if seat == 0:
            battle.assault(interdict)
        elif seat == 1:
            battle.guard_turn(0)
        else:
            for i in range(1, 5):
                battle.guard_turn(i)
