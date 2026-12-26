"""Finite contacts during an attempted theft. This trial starts on exposure, not on suspicion.
All quantitative outcomes use the public, auditable 18th-level cards or their ordinary substitute.
"""

import itertools
import json
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from strength.adventure import sanctuary_branch as targets
from strength.adventure.chain_catalog import read, require
from strength.adventure.landro_return import Stream
from strength.adventure.rescue_targets import Casualty
from strength.adventure.validation import digest

if __package__:
    from . import sanctum_watch as watch
else:
    import sanctum_watch as watch

FILE = Path(__file__).with_name("sanctum_inputs.json")
PARTY = ("Fighter", "Rogue", "Cleric", "Wizard")
HANDS = (*range(4),)
TOP = 315
LIMIT = 12
LAYOUT = ("guard", "loose")


@lru_cache(None)
def cards():
    raw = json.loads(FILE.read_bytes())
    for locator, stamp in raw["source"].items():
        filename, ptr = locator.split("#")
        require(digest(read(filename, ptr)) == stamp, "recheck " + locator)
    require(
        set(raw["cards"]) == {*PARTY, "Ref"}
        and all(
            v["level"] == 18 and v["speed"] == 30 and v["pb"] == 6
            for v in raw["cards"].values()
        ),
        "not the paid set",
    )
    require(
        read("bestiary/bestiary-veor.json", "/monster/27/hp/average") == TOP
        and "Common" in read("bestiary/bestiary-veor.json", "/monster/27/languages"),
        "different opponent",
    )
    return raw["cards"]


class Actor:
    def __init__(self, who, i, blade):
        c = cards()[who]
        self.sheet = c
        self.i = i
        self.name = who
        self.life = Casualty(c["hp"], c["hp"], False, character=True)
        self.slots = list(c["slots"])
        self.dex = c["stat"][1]
        self.armor = c["ac"]
        self.pos = watch.POSTS[i]
        self.wished = 0
        self.bonus = blade
        self.rapier = bool(blade)
        self.dodge = self.shield = self.afraid = self.studied = False
        self.react = True
        self.drawn = False
        self.floor_blade = None
        self.surge = c["stock"].get("Action Surge", 0)
        self.wind = c["stock"].get("Second Wind", 0)
        self.reroll = 3 if who == "Fighter" else 0
        self.used = []

    @property
    def up(self):
        return self.life.hp > 0

    def rank(self, n):
        return next((k for k, mass in enumerate(self.slots, 1) if k >= n and mass), 0)

    def pay(self, name, level, turn):
        require(
            self.up
            and name in self.sheet["abilities"]
            and 0 < level <= 9
            and self.rank(level) == level
            and not any(event == turn for event, k, h in self.used),
            "unavailable or duplicate spell",
        )
        self.slots[level - 1] -= 1
        self.used.append([turn, name, level])


@dataclass(frozen=True)
class Condition:
    mode: str
    plan: str
    substitute: int = -1
    swords: bool = True
    exposed: bool = True
    surprise: bool = False
    keeper: int | None = None
    onwatch: int | None = None
    reserve_ninth: bool = False
    hand_down: bool = True
    separate_end: bool = False
    attuned: bool = False
    high_cover: bool = False
    pickup: str = "mobile"
    relay: bool = True
    react_to_healing: bool = False
    withdraw_at: int = 0
    enchant: int = 0
    # Per-seat earlier requests. A competing loan and an unknown history both
    # block borrowing. A fresh request must precede the scene and be granted.
    loan: tuple = ()

    def __post_init__(self):
        require(
            self.mode in watch.MODES
            and type(self.withdraw_at) is int
            and self.withdraw_at in (0, 25, 50)
            and type(self.enchant) is int
            and self.enchant in (0, 1, 3)
            and not (self.enchant and self.swords)
            and type(self.loan) is tuple
            and (
                not self.loan
                or (
                    len(self.loan) == 4
                    and all(
                        t in ("other", "unknown", "rapier", "unused") for t in self.loan
                    )
                    and not self.swords
                    and not self.enchant
                    and not self.attuned
                    and all(t != "rapier" for t in self.loan[2:])
                )
            )
            and self.plan in LAYOUT
            and self.pickup in ("stationary", "desk", "mobile")
            and type(self.substitute) is int
            and self.substitute in (-1, *HANDS)
            and all(
                x is None or type(x) is int and x in HANDS
                for x in (self.keeper, self.onwatch)
            )
            and all(
                type(t) is bool
                for t in (
                    self.swords,
                    self.exposed,
                    self.surprise,
                    self.reserve_ninth,
                    self.hand_down,
                    self.separate_end,
                    self.attuned,
                    self.high_cover,
                    self.relay,
                    self.react_to_healing,
                )
            ),
            "case",
        )


class Meeting:
    @staticmethod
    def weapon(spec, i):
        if i >= 2 or (spec.substitute == i and not spec.hand_down):
            return 0
        if spec.swords:
            return 3
        return 2 if spec.loan and spec.loan[i] == "rapier" else 0

    def __init__(self, seed, condition, *, record=False):
        require(
            type(seed) is int
            and 0 <= seed < 2**32
            and isinstance(condition, Condition),
            "invalid opening",
        )
        self.dice = Stream(seed)
        self.spec = condition
        self.people = [
            Actor(
                "Ref" if i == condition.substitute else name,
                i,
                self.weapon(condition, i),
            )
            for i, name in enumerate(PARTY)
        ]
        self.keeper = condition.keeper
        if self.keeper is None:
            self.keeper = max(
                HANDS, key=lambda i: (self.people[i].life.hp, self.people[i].armor, -i)
            )
        holder = self.people[self.keeper]
        require(not condition.attuned or condition.plan == "guard", "missing rod")
        self.bound = holder.i if condition.attuned else None
        require(
            not condition.attuned
            or (
                condition.onwatch is None
                and watch.Watch(holder.life.hp, 0, 3600).finishes()
            ),
            "attunement needs a dedicated rest",
        )
        # The nominated keeper is given a place next to the desk, even if not the Fighter.
        holder.pos, self.people[0].pos = self.people[0].pos, holder.pos
        self.present = HANDS if condition.onwatch is None else (condition.onwatch,)
        if condition.onwatch is not None:
            require(self.keeper == condition.onwatch, "missing watchman")
        self.owner = self.keeper if condition.plan == "guard" else "desk"
        self.loose = watch.DESK if self.owner == "desk" else None
        self.turn = 0
        self.active = "start"
        self.log = [] if record else None
        self.kpos = watch.KAS
        self.c = Counter()
        self.hp = TOP
        self.gone = 0
        self.legends = 3
        self.parry = True
        self.noticed_healer = False
        self.down = False
        self.freed = False
        self.spoken = ()

        self.track = watch.geometry(condition.mode)
        self.ranked = []
        self.order = ()

        self.current = 0
        for person in self.people:
            if person.name == "Wizard":
                # Prior protection, no retroactive choice on recognizing an enemy.
                person.pay("Mage Armor", 1, "before-watch")
                require(person.armor == 13 + person.dex, "double Mage Armor")

    def logit(self, *event):
        if self.log is not None:
            self.log.append([self.turn, self.active, *event])

    def up(self):
        return [self.people[i] for i in self.present if self.people[i].up]

    def roll(self, label, n=20):
        return self.dice.number(f"watch/{self.turn}/{self.active}/{label}", n)

    def total(self, label, n, d):
        return self.dice.dice(f"watch/{self.turn}/{self.active}/{label}", n, d)

    def advantage(self, label, good=False, bad=False):
        value = self.roll(label)
        if bool(good) == bool(bad):
            return value
        reserve = self.roll(label + "/other")
        return (max if good else min)(value, reserve)

    def initiative(self):
        scores = []
        for i in self.present:
            p = self.people[i]
            # A cautious custody decision is not evidence of foreknowledge.
            check = self.advantage("initiative/" + str(i), bad=self.spec.surprise)
            scores.append((-(p.dex + check), i))
        scores.append(
            (-(5 + self.roll("initiative/Kas") + self.roll("betrayer", 10)), 4)
        )
        self.ranked = sorted(scores)
        self.order = tuple(i for _, i in self.ranked)
        self.logit("initiative", self.ranked)

    def distance(self, a, b):
        return watch.distance(self.spec.mode, a, b)

    def can_take(self, p):
        return self.loose is not None and self.distance(p.pos, self.loose) <= 5 and p.up

    def take(self, actor):
        place = self.kpos if actor == "Kas" else self.people[actor].pos
        require(
            self.owner in ("floor", "desk")
            and self.loose
            and self.distance(place, self.loose) <= 5,
            "not a loose object",
        )
        self.logit("recover", actor, self.loose)
        self.owner, self.loose = actor, None
        self.c["kasTook" if actor == "Kas" else "secured"] += 1

    def hit(self, p, label, riposte=False):
        require(
            p.up and self.distance(p.pos, self.kpos) <= 5 and not self.down,
            "bad target",
        )
        good = (p.afraid or p.life.prone) and p.name != "Rogue"
        bad = p.dodge
        d = self.advantage(label + "/hit", good, bad)
        ac = p.armor + 5 * p.shield
        hit = d != 1 and (d >= 19 or d + 15 >= ac)
        if (
            hit
            and p.name == "Wizard"
            and p.react
            and not p.shield
            and d < 19
            and d + 15 < ac + 5
            and p.rank(1)
            and (
                self.spec.separate_end
                and label.startswith("legend/")
                or not any(x[0] == self.current for x in p.used)
            )
        ):
            reaction = (
                f"end/{self.current}"
                if self.spec.separate_end and label.startswith("legend/")
                else self.current
            )
            p.pay("Shield", p.rank(1), reaction)
            p.shield = True
            p.react = False
            hit = False
            self.c["shield"] += 1
        damage = 0
        if hit:
            n = (4 if riposte else 2) * (2 if d >= 19 else 1)
            damage = self.total(label + "/harm", n, 8) + 11
            if p.name == "Rogue" and p.react:
                p.react = False
                damage //= 2
                self.c["dodge"] += 1
            p.life.harm(damage, critical=d >= 19)
            if not p.up:
                p.react = False
                p.dodge = False
                if p.drawn and p.rapier:
                    p.drawn = False
                    p.floor_blade = p.pos
                    self.c["lostBlade"] += 1
                if self.owner == p.i:
                    self.loose = p.pos
                    self.owner = "floor"
                    self.c["dropped"] += 1
        self.logit("riposte" if riposte else "sword", p.i, d, damage, p.life.hp)

    def uses_rod(self, p):
        return self.bound == p.i == self.owner and not p.rapier

    def armed(self, p):
        return (p.rapier and p.drawn) or self.uses_rod(p)

    def strike(self, p, j, *, leaving=False):
        require(
            p.up
            and self.armed(p)
            and self.hp > 0
            and not self.down
            and self.distance(p.pos, self.kpos) <= 5,
            "invalid strike",
        )
        label = f"{p.i}/" + ("opportunity" if leaving else "blade") + f"/{j}"
        advantage = p.studied and p.name == "Fighter"
        die = self.advantage(label + "/hit", advantage, p.afraid)
        rod = self.uses_rod(p)
        skill = p.sheet["stat"][0] if rod else p.dex
        pb = p.sheet["pb"] if p.name != "Ref" else 0
        extra = 3 if rod else p.wished or p.bonus
        require(extra in (1, 2, 3), "unverified weapon")
        score = die + skill + pb + extra
        hit = die != 1 and (die == 20 or score >= 18)
        parried = hit and self.parry and die != 20 and score < 21
        if parried:
            self.parry = False
            self.hit(p, label + "/reaction", True)
            hit = False
        if p.name == "Fighter":
            p.studied = not hit
        if not hit:
            self.logit("miss", p.i, j, die, parried)
            return
        ally = any(
            q is not p and self.distance(q.pos, self.kpos) <= 5 for q in self.up()
        )
        sneak = p.name == "Rogue" and not rod and not p.afraid and ally
        n = 2 if die == 20 else 1
        damage = (
            self.total(
                label + ("/staff" if rod else "/rapier"), n, 6 if rod or p.wished else 8
            )
            + skill
            + extra
        )
        if rod:
            self.c["staffHit"] += 1
        if sneak:
            damage += self.total(label + "/sneak", 9 * n, 6)
        self.hp -= damage
        if self.hp <= 0:
            self.hp = 1
            self.down = True
            self.parry = False
            if self.owner == "Kas":
                self.owner = "floor"
                self.loose = self.kpos
            self.c["knockout"] += 1
        self.logit("strike", p.i, die, damage, self.hp, self.down)

    def flee(self, available):
        require(
            (self.owner == "Kas" or self.c["withdraw"])
            and not self.down
            and not self.gone
            and available in (40, 80),
            "unpaid movement",
        )
        # Leave reach on a real edge. All opponents still in reach at the instant of
        # departure get the same chance to react. A legendary Move would prevent these.
        remaining = available
        cost = 0
        for point, spent in zip(watch.PATH[1:], self.track, strict=True):
            if spent > remaining:
                break
            candidates = [
                q
                for q in self.up()
                if q.react
                and self.armed(q)
                and self.distance(q.pos, self.kpos) <= 5 < self.distance(q.pos, point)
            ]
            for q in candidates:
                q.react = False
                self.c["opportunity"] += 1
                self.strike(q, 0, leaving=True)
                if self.down:
                    return
            self.kpos = point
            cost = spent
            self.gone = cost
        self.freed = self.kpos == watch.PATH[-1]
        self.logit("move", cost, self.gone, self.freed)

    def preferred(self):
        holder = self.people[self.owner]
        healer = self.people[2]
        if (
            self.spec.react_to_healing
            and self.noticed_healer
            and self.c["relay"]
            and self.owner != 2
            and healer.up
            and healer.i in self.present
            and holder.life.hp * 2 > holder.life.maximum
        ):
            self.c["shift"] += 1
            return healer
        return holder

    def hostile(self):
        self.parry = True
        self.legends = 3
        self.hp = min(TOP, self.hp + 20)
        for p in self.people:
            p.afraid = False
        if self.down:
            # Nonlethal melee left one HP. He can only disclose once he has
            # actually awakened. A direct kill has no such conversation.
            require(self.hp == 21, "regeneration altered")
            self.spoken = tuple(
                p.i for p in self.up() if self.distance(p.pos, self.kpos) <= 10
            )
            self.logit("awake", self.hp, self.spoken)
            return
        if self.turn == 1 and not self.spec.exposed:
            self.c["revealed"] += 1
            self.logit("reveal")
            if self.loose:
                self.take("Kas")
                self.flee(40)
            return
        if self.gone:
            self.freed = True
            self.gone = self.track[-1]
            self.kpos = watch.PATH[-1]
            self.logit("depart")
            return
        unspent = True
        if self.loose:
            self.take("Kas")
        if self.owner != "Kas":
            opponent = self.people[self.owner]
            if (
                self.hp * 100 <= TOP * self.spec.withdraw_at
                and opponent.life.hp * 2 > opponent.life.maximum
            ):
                self.c["withdraw"] += 1
                self.logit("withdraw", self.hp)
                self.flee(80)
                return
            bearer = self.preferred()
            require(
                bearer.up and self.distance(bearer.pos, watch.KAS) <= 5, "no contact"
            )
            face = self.roll("glare/" + str(bearer.i))
            fail = face + bearer.sheet["save"][4] < 23
            if fail and bearer.reroll:
                bearer.reroll -= 1
                face = self.roll("indomitable/" + str(bearer.i))
                fail = face + 18 + bearer.sheet["save"][4] < 23
            bearer.afraid = fail
            self.logit("frightened", bearer.i, fail)
            for j in range(3):
                if not bearer.up:
                    if bearer.i == self.owner or self.loose:
                        break
                    bearer = self.people[self.owner]
                unspent = False
                self.hit(bearer, f"multi/{j}/{bearer.i}")
            if self.loose:
                self.take("Kas")
        if self.owner == "Kas":
            self.flee(80 if unspent else 40)

    def answer(self):
        if (
            (self.turn == 1 and not self.spec.exposed and self.c["revealed"] == 0)
            or not self.legends
            or self.down
            or self.hp <= 0
        ):
            return
        if self.owner == "Kas":
            if self.c["contained"]:
                return
            self.legends -= 1
            require(self.gone and not self.freed, "invalid advance")
            i = watch.PATH.index(self.kpos)
            remaining = watch.walk(self.spec.mode, watch.PATH[i:])[-1]
            require(remaining <= 40, "not enough movement")
            self.gone += remaining
            self.kpos = watch.PATH[-1]
            self.freed = True
            self.c["legendMove"] += 1
            self.logit("legendary move", remaining)
        elif type(self.owner) is int and self.legends >= 2:
            bearer = self.preferred()
            if bearer.up:
                self.legends -= 2
                self.hit(bearer, f"legend/{self.active}/{bearer.i}")

    def allies(self, p):
        return sorted(
            [x for x in self.people if x.i in self.present and not x.life.dead],
            key=lambda q: (q.up, self.owner != q.i, q.life.hp / q.life.maximum, q.i),
        )

    def heal(self, p):
        before = sum(t.life.hp for t in self.people)
        action = self.treat(p)
        if (
            sum(t.life.hp for t in self.people) > before
            and not self.down
            and self.distance(p.pos, self.kpos) <= 10
        ):
            self.noticed_healer = True
        return action

    def treat(self, p):
        crew = self.allies(p)
        need = [q for q in crew if 2 * q.life.hp <= q.life.maximum]
        if not need:
            return False
        q = need[0]
        # A shield plus the Rod occupies both of the Cleric's hands. The
        # verbal spell still works. Named high-rank spells are local bindings.
        if (
            self.owner != p.i
            and len(need) >= 2
            and p.rank(9)
            and not self.spec.reserve_ninth
        ):
            p.pay("Mass Heal", 9, self.current)
            left = 700
            grants = []
            for q in crew:
                share = min(left, q.life.maximum - q.life.hp)
                if share and self.distance(q.pos, p.pos) <= 60:
                    q.life.heal(share)
                    grants.append([q.i, share])
                    left -= share
            self.logit("mass", grants)
            return True
        if (
            self.owner != p.i
            and p.rank(6)
            and p.rank(6) <= 8
            and q.life.maximum - q.life.hp >= 55
        ):
            rank = p.rank(6)
            p.pay("Heal", rank, self.current)
            amount = 70 + 10 * (rank - 6)
            q.life.heal(amount)
            self.logit("heal", rank, q.i, amount)
            return True
        if p.rank(1) and p.rank(1) <= 5:
            touch = self.owner != p.i and self.distance(p.pos, q.pos) <= 5
            rank = p.rank(1)
            name = "Cure Wounds" if touch else "Healing Word"
            p.pay(name, rank, self.current)
            amount = (
                self.total(f"care/{q.i}", 2 * rank, 8 if touch else 4)
                + p.sheet["stat"][4]
            )
            q.life.heal(amount)
            self.logit(name, rank, q.i, amount)
            return touch
        return False

    def follow(self, p, stand):
        """Move along the same surveyed lane. No second main action without payment."""
        require(
            self.owner == "Kas" and self.gone and not self.freed and not self.down,
            "not a chase",
        )
        # Stop in front of him. Never cross his occupied cell.
        edge = watch.PATH.index(self.kpos)
        path = (p.pos, *watch.PATH[:edge])
        cost = watch.walk(self.spec.mode, path)[-1] + stand
        # A globe can stop the flight but cannot force a confession.
        if (
            p.name == "Wizard"
            and not p.afraid
            and p.rank(5)
            and "Wall of Force" in p.sheet["abilities"]
            and watch.clear(p.pos, self.kpos, strict=self.spec.high_cover)
            and self.distance(p.pos, self.kpos) <= 120
            and self.distance(self.kpos, watch.PATH[-1]) > 5
            and all(self.distance(q.pos, self.kpos) > 5 for q in self.up())
        ):
            p.pay("Wall of Force", p.rank(5), self.current)
            self.c["contained"] += 1
            self.logit("wall", p.i, self.kpos)
            return False
        if not p.rapier or p.afraid:
            return False
        if cost > 60 or (cost > 30 and not (p.surge or p.name == "Rogue")):
            return False
        if cost > 30:
            if p.name == "Rogue":
                self.c["cunning"] += 1
            else:
                p.surge -= 1
                self.c["pursuitSurge"] += 1
        require(
            not any(q.i != p.i and path[-1] == q.pos for q in self.up()),
            "occupied pursuit",
        )
        p.pos = path[-1]
        self.c["caught"] += 1
        self.logit("follow", p.i, cost, p.pos)
        return True

    def recover(self):
        # Defeat did not transfer an unattended artifact. Give the nearest
        # available listener an actual move and pickup within one more round.
        if self.owner != "floor" or not self.spoken:
            return
        picks = []
        for q in self.up():
            if q.i not in self.spoken:
                continue
            if self.can_take(q):
                picks.append((0, q.i, q.pos))
                continue
            for cell in watch.PATH:
                distance = self.distance(q.pos, cell)
                if (
                    distance != 5
                    or self.distance(cell, self.loose) > 5
                    or cell == self.kpos
                    or any(j.pos == cell for j in self.people if j.i in self.present)
                ):
                    continue
                picks.append((distance, q.i, cell))
        if picks:
            cost, i, dest = min(picks)
            self.turn += 1
            self.active = i
            self.people[i].pos = dest
            self.logit("after", cost)
            self.take(i)
            self.c["latePickup"] += 1

    def approach(self, p, target, stand):
        if self.distance(p.pos, target) <= 5:
            return True
        # Stay in reach of Kas. One straight or diagonal step, or a path
        # through a friendly occupied square. No second interaction.
        used = {q.pos for q in self.people if q.i in self.present} | {self.kpos}
        candidates = []
        for end in ((5, 0), (3, 2), *watch.POSTS):
            if end in used or end in watch.PATH or end in watch.BLOCKED:
                continue
            if self.distance(end, target) > 5 or self.distance(end, self.kpos) > 5:
                continue
            for route in (
                (p.pos, end),
                *(
                    (p.pos, mid, end)
                    for mid in watch.POSTS
                    if mid != p.pos and mid != end
                ),
            ):
                if any(
                    max(abs(x1 - x), abs(y1 - y)) != 1
                    for (x, y), (x1, y1) in itertools.pairwise(route)
                ):
                    continue
                amount = watch.walk(self.spec.mode, route)[-1]
                if amount + stand <= p.sheet["speed"]:
                    candidates.append((amount, route))
        if candidates:
            cost, path = min(candidates)
            p.pos = path[-1]
            self.logit("desk-step", p.i, cost, path)
            self.c["stepped"] += 1

            return True
        return False

    def hero(self, p):
        p.dodge = p.shield = False
        p.react = True
        if self.turn == 1:
            p.studied = False
        if p.life.dying:
            p.life.death_save(self.roll(f"save/{p.i}"))
            self.logit("save", p.i, p.life.hp, p.life.passed, p.life.failed)
        if not p.up:
            p.react = False
            return
        stand = 15 if p.life.prone else 0
        if p.life.prone:
            p.life.prone = False
            self.logit("stand", p.i, p.sheet["speed"] // 2)
        if self.turn == 1 and not self.spec.exposed and not self.c["revealed"]:
            self.logit("no-warning", p.i)
            return
        before = self.owner
        if self.can_take(p):
            self.take(p.i)
        elif (
            self.loose
            and not self.down
            and not self.gone
            and (
                self.spec.pickup == "mobile"
                or self.spec.pickup == "desk"
                and self.owner == "desk"
            )
        ):
            if self.approach(p, self.loose, stand):
                self.take(p.i)
        elif (
            type(self.owner) is int
            and self.owner != p.i
            and not self.gone
            and not self.down
            and self.spec.relay
        ):
            holder = self.people[self.owner]
            # The recipient uses one interaction on their turn. Do not take
            # the attuned weapon out of a partner's active hands.
            need = holder.name == "Cleric" or holder.life.hp * 2 <= holder.life.maximum
            allow = (
                holder.up
                and need
                and not self.uses_rod(holder)
                and p.life.hp > holder.life.hp
                and p.name != "Cleric"
            )
            if allow and self.approach(p, holder.pos, stand):
                self.logit("handoff", holder.i, p.i, holder.life.hp, p.life.hp)
                self.owner = p.i
                self.c["relay"] += 1
        if self.down:
            if p.name == "Cleric":
                self.heal(p)
            return
        if p.floor_blade is not None:
            if self.distance(p.pos, p.floor_blade) > 5:
                return
            p.floor_blade = None
            p.drawn = True
            self.c["retrievedBlade"] += 1
            if self.owner != before:
                self.c["secondObject"] += 1
                self.logit("object-action", p.i)
                return
        following = bool(self.gone)
        surging = bool(p.surge)
        if following:
            if not self.follow(p, stand):
                return
            surging = surging and not self.c["pursuitSurge"]
        if p.name == "Fighter" and p.wind and p.life.hp * 2 <= p.life.maximum:
            p.wind -= 1
            p.life.heal(18 + self.roll("wind", 10))
            self.logit("wind", p.i, p.life.hp)
        if p.rapier or self.uses_rod(p):
            # The 2024 Attack action can draw one weapon; no draw on a reaction.
            p.drawn = True
            for action in range(2):
                if not p.up or self.down or self.hp <= 0:
                    break
                if action:
                    if not p.surge or not surging:
                        break
                    p.surge -= 1
                    self.logit("surge", p.i)
                for j in range(p.sheet["atts"]):
                    if not p.up or self.down or self.hp <= 0:
                        break
                    self.strike(p, action * 3 + j)
            return
        if p.name == "Cleric" and self.heal(p):
            return
        if (
            p.name == "Wizard"
            and self.spec.enchant
            and not self.c["wish"]
            and p.rank(9)
            and "Wish" in p.sheet["abilities"]
        ):
            # A declared attempt to enchant an ordinary carried shortsword. Move beside
            # a willing ally while staying in the enemy's reach. Never conjure a weapon.
            for friend in sorted(self.up(), key=lambda t: t.name != "Fighter"):
                if (
                    friend.name not in ("Fighter", "Rogue")
                    or friend.rapier
                    or self.uses_rod(friend)
                ):
                    continue
                if self.approach(p, friend.pos, stand):
                    p.pay("Wish", 9, self.current)
                    self.c["wish"] += 1
                    friend.rapier = True
                    friend.wished = self.spec.enchant
                    self.logit("enchanted", friend.i, friend.wished)
                    return
        if p.name == "Wizard" and (
            self.hp * 2 > TOP or not any(self.armed(q) or q.rapier for q in self.up())
        ):
            rank = next((i for i in range(5, 0, -1) if p.slots[i - 1]), 0)
            if rank:
                p.pay("Magic Missile", rank, self.current)
            elif p.sheet["mastery"]:
                rank = 1
            if rank:
                amount = (rank + 2) * (1 + self.roll("dart", 4))
                self.hp -= amount
                self.logit("missile", rank, amount, self.hp)
                return
        p.dodge = True

    def run(self):
        self.initiative()
        for turn in range(1, LIMIT + 1):
            self.turn = turn
            for i in self.order:
                self.active = "Kas" if i == 4 else i
                self.current += 1
                if i == 4:
                    self.hostile()
                elif not self.people[i].life.dead:
                    p = self.people[i]
                    self.hero(p)
                    if self.c["contained"]:
                        return self.finish("contained")
                    if self.hp > 0:
                        self.answer()
                if self.down and self.hp == 21:
                    self.recover()
                    return self.finish("spoke" if self.spoken else "no-witness")
                if self.freed:
                    return self.finish(
                        "theft" if self.owner == "Kas" else "departed-empty"
                    )
                if self.hp <= 0:
                    return self.finish("no-testimony")
                if (
                    not self.gone
                    and not self.up()
                    and all(not self.people[j].life.dying for j in self.present)
                ):
                    return self.finish("incapacitated")
        return self.finish("window")

    def finish(self, why):
        control = type(self.owner) is int and self.people[self.owner].up
        if why == "spoke" and not control:
            why = "unsecured"
        state = targets.Sanctuary(
            True
            if why == "theft"
            else None
            if why in ("corridor", "contained")
            else False,
            None,
            bool(self.down and self.hp == 21),
            control,
            bool(self.spoken),
            None,
        )
        claim = state.prevented
        require(
            claim == (why == "spoke") and (not claim or state.measure().low * 10 == 7),
            "unearned",
        )
        budgets = []
        for p in self.people:
            remain = list(p.sheet["slots"])
            for event, name, rank in p.used:
                remain[rank - 1] -= 1
            require(
                remain == p.slots
                and min(remain, default=0) >= 0
                and len({t[0] for t in p.used}) == len(p.used),
                "payment drift",
            )
            budgets.append(
                [
                    p.name,
                    p.life.hp,
                    p.life.dead,
                    p.life.stable,
                    p.life.failed,
                    p.slots,
                    p.surge,
                    p.wind,
                    p.reroll,
                    p.used,
                    p.life.passed,
                    p.life.prone,
                    p.floor_blade,
                    p.bonus,
                ]
            )
        return [
            why,
            self.turn,
            self.hp,
            self.owner,
            list(self.spoken),
            dict(self.c),
            list(self.order),
            budgets,
            self.gone,
            [[*p.pos] for p in self.people],
            4 if self.active == "Kas" else self.active,
        ]
