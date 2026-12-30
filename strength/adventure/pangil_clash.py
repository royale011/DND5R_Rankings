"""A bounded active opposition control in the southern clearing. Stop on relief,
zero dragon HP or loss of the measured firing window. No free return."""

import json
import sys
from collections import Counter
from functools import cache
from itertools import pairwise, product
from pathlib import Path

from strength.adventure import foundry_reach as high
from strength.adventure import grid_policy as grid
from strength.adventure import inputs
from strength.adventure import pangil_window as base
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.landro_return import Stream
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.rescue_targets import Casualty
from strength.adventure.validation import digest, encode
from strength.resources.cold_cards import options

PUBLIC = ROOT / "docs/work-notes/bakunawa-20261227"
FIRST = (8, 8)
NEAR = (8, 12)
ROUTE = tuple((8, i) for i in range(8, 13))
AC = {"Ref": 16, "Fighter": 17, "Wizard": 16, "Rogue": 17, "Druid": 15}
ACTORS = (*base.TEAM, "Ref")


@cache
def stats():
    people = base.members()
    book = {}
    with inputs.full_vocabulary():
        for n in ACTORS:
            c = options(n, 10, 0, 0)[0][1][0]
            require(digest(c) == people[n][0], "changed party")
            if n == "Wizard":
                require(
                    {
                        "Shield",
                        "Mage Armor",
                        "Dispel Magic",
                        "Dimension Door",
                        "Wall of Force",
                        "Feather Fall",
                    }
                    <= set(c["known"]),
                    "missing defense",
                )
            if n == "Druid":
                require(
                    {"Healing Word", "Dispel Magic"} <= set(c["known"]), "missing care"
                )
            if n in ("Druid", "Wizard"):
                require(tuple(c["slots"][:5]) == (4, 3, 3, 3, 2), "slot count")
            else:
                require(c["ac"] == AC[n], "armor")
            book[n] = (c["hp"], *c["save"][:2], c["stat"][1])
    return book


@cache
def gap(m, origin, point):
    x, y = origin
    return min(
        high.feet((u, v, 1), (*point, 0), m)
        for u in range(x, x + 4)
        for v in range(y, y + 4)
    )


def audit(m, k, sites):
    grid.consistent(
        sites == base.move(m)
        and all(gap(m, NEAR, z) <= 10 for z in sites)
        and all(gap(m, FIRST, z) <= 60 for z in sites)
        and sum(base.feet(m, x, y) for x, y in pairwise(ROUTE)) == 20,
        "unreachable talons",
    )


@cache
def dome(mode, count):
    # A clear eastern patch is an explicit conditional formation. Use
    # the farthest cube corner in feet, not just five creature centres.
    centre = (15, 9)
    near = ((15, 9), (15, 8), (15, 10), (14, 9), (16, 9))
    people = near if count == 5 else near[:3] + ((5, 9), (5, 10))
    grid.consistent(
        count in (3, 5)
        and len(set(people)) == 5
        and base.feet(mode, base.START[2], centre) <= 120
        and all(
            sum((10 * abs(x - y) + 5) ** 2 for x, y in zip(pt, centre, strict=True))
            + 100
            <= 400
            for pt in people[:count]
        )
        and all(base.feet(mode, pt, centre) >= 15 for pt in people[count:])
        and all(gap(mode, p, centre) >= 20 for p in (FIRST, NEAR)),
        "barrier placement",
    )
    return people


class Fight:
    def __init__(
        self,
        mode,
        seed,
        replaced,
        *,
        potent,
        stance,
        stun,
        breath,
        study,
        escape="solo",
        fixed=False,
        intervene="stop",
        covered=0,
        stay=False,
        edition="XMM",
    ):
        require(
            mode in grid.MODES
            and replaced in ("none", *base.TEAM)
            and all(type(x) is bool for x in (potent, stun, breath, study))
            and isinstance(stance, base.Stand),
            "unbound choice",
        )
        self.names = tuple("Ref" if role == replaced else role for role in base.TEAM)
        require(escape in ("solo", "blocked", "pair"), "unsupported escape")
        require(type(fixed) is bool, "unregistered crew assignment")
        self.fixed = fixed
        self.stay = stay
        self.escape = escape
        self.mode = mode
        self.draw = Stream(seed)
        self.place = list(base.START)
        self.dragon = FIRST
        self.swallowed = set()
        self.stance = stance
        self.stun = stun
        self.spent = set()
        self.potent = potent
        self.breath = breath
        self.study = study
        self.team = {
            i: Casualty(stats()[n][0], stats()[n][0], False, character=True)
            for i, n in enumerate(self.names)
        }
        self.wind = 4
        self.surge = True
        self.indomitable = True
        self.arrows = [20] * 4
        self.slots = {"Wizard": [3, 3, 3, 3, 2], "Druid": [4, 3, 3, 3, 2]}
        self.reactions = [True] * 4
        self.shield = False
        self.targets = set()
        self.root = [30] * 4
        self.hits = []
        require(
            intervene in ("stop", "watch", "revive", "early"), "unknown intervention"
        )
        require(type(covered) is int and covered in (0, 3, 5), "unsupported formation")
        if covered:
            dome(mode, covered)
        self.covered = covered
        self.wall = False
        self.intervene = intervene
        self.boss = Casualty(150, 150, True)
        self.resistance = 3
        self.stunned = False
        self.legendary = 3
        self.linked = False
        self.asked = False
        self.truce = False
        self.counter = Counter()
        self.round = 0
        tracker = base.veteran(edition)
        self.order = sorted(
            range(6),
            key=lambda i: (
                -(stats()[self.names[i]][3] if i < 4 else tracker if i == 4 else 1)
                - self.draw.number(f"init/{i}", 20),
                self.draw.number(f"tie/{i}", 2**32),
            ),
        )

    def seen(self, i):
        return self.team[i].hp and i not in self.swallowed

    def pay(self, n, minimum):
        caps = self.slots[n]
        slot = next((j for j in range(minimum - 1, len(caps)) if caps[j]), None)
        if slot is None:
            return 0
        caps[slot] -= 1
        self.counter[n + "Slots"] += 1
        return slot + 1

    def save(self, i, ability, bar, tag):
        role = self.names[i]
        mod = stats()[role][ability]
        if self.draw.number(tag, 20) + mod >= bar:
            return True
        if role == "Fighter" and self.indomitable:
            self.indomitable = False
            self.counter["reroll"] += 1
            return self.draw.number(tag + "/second", 20) + mod + 10 >= bar
        return False

    def threat(self, label, reach):
        # Only witnessed hits on the blisters alter priorities. Ties have
        # a separate stream. No hidden defense or party resource is read.
        ids = [
            i
            for i in self.team
            if self.seen(i) and gap(self.mode, self.dragon, self.place[i]) <= reach
        ]
        return sorted(
            ids,
            key=lambda i: (
                i not in self.targets,
                self.draw.number(label + f"/target/{i}", 2**32),
            ),
        )

    def hit(self, kind, tag):
        choices = self.threat(tag, 10)
        if not choices:
            return
        i = choices[0]
        n = self.names[i]
        face = self.draw.number(tag + "/hit", 20)
        if face == 1:
            return
        armor = AC[n] + 5 * int(n == "Wizard" and self.shield)
        if face != 20 and face + 9 < armor:
            return
        if (
            n == "Wizard"
            and not self.shield
            and self.reactions[i]
            and self.paid != i
            and self.pay(n, 1)
        ):
            self.reactions[i] = False
            self.shield = True
            self.counter["shield"] += 1
            if face != 20 and face + 9 < armor + 5:
                return
        crit = 2 if face == 20 else 1
        harm = (
            self.draw.dice(tag + "/teeth", 4 * crit, 6)
            if kind == "bite"
            else self.draw.dice(tag + "/slam", crit, 8)
            + self.draw.dice(tag + "/storm", crit, 10)
        ) + 5
        if n == "Rogue" and self.reactions[i]:
            harm //= 2
            self.reactions[i] = False
            self.counter["dodge"] += 1
        self.damage(i, harm)
        if (
            kind == "bite"
            and len(self.swallowed) < 2
            and not self.team[i].dead
            and (not self.team[i].hp or not self.save(i, 1, 17, tag + "/save"))
        ):
            self.swallowed.add(i)
            self.counter["swallowed"] += 1
        # The slam can push up to ten feet. The dragon holds its attackers
        # within reach in this control. No forced step or unearned damage.

    def damage(self, i, amount):
        patient = self.team[i]
        patient.harm(amount)
        if self.wall and self.names[i] == "Wizard":
            dc = min(30, max(10, amount // 2))
            if patient.hp:
                self.counter["concentration"] += 1
                tag = f"{self.round}/hold/{self.counter['concentration']}"
                if self.draw.number(tag, 20) + stats()["Wizard"][2] >= dc:
                    return
            self.wall = False
            self.counter["breaks"] += 1

    def screen(self, i):
        if self.names[i] != "Wizard" or not self.covered or self.wall or self.truce:
            return False
        if self.round < self.stance.arrived or not self.counter["volley"]:
            return False
        if not self.pay("Wizard", 5):
            return False
        self.wall = True
        self.counter["walls"] += 1
        self.paid = i
        return True

    def hunters(self):
        if self.truce:
            return
        if self.wall:
            self.counter["prevented"] += self.covered
        amount = self.stance.incoming(
            self.round, frozenset(range(self.covered)) if self.wall else frozenset()
        )
        if not amount:
            return
        self.counter["volley"] += 1
        # Damage is per hunter; no additional attack or saving throw.
        for _ in range(amount // 10):
            if self.boss.dead:
                break
            self.boss.harm(10)
            if not self.boss.hp:
                self.counter["fell"] = 1
                if self.intervene == "stop":
                    break

    def rescue(self, label):
        if self.intervene not in ("revive", "early") or self.boss.dead:
            return False
        if self.boss.hp and (self.intervene != "early" or self.boss.hp > 75):
            return False
        # The early control requires a visible Bloodied condition.
        slot = self.pay("Druid", 5 if self.boss.hp else 1)
        if not slot:
            return False
        amount = 5 + self.draw.dice(label + "/host", 2 * slot, 4)
        self.counter["raiseDragon"] += int(not self.boss.hp)
        self.counter["healDragon"] += 1
        self.boss.heal(amount)
        return True

    def turn(self):
        self.legendary = 3
        if self.boss.dying:
            face = self.draw.number(f"{self.round}/dragonSave", 20)
            if face < 10 and self.resistance:
                self.resistance -= 1
                self.counter["resisted"] += 1
                face = 10
            self.boss.death_save(face)
            self.counter["dragonSave"] += 1
        for i in sorted(self.swallowed):
            patient = self.team[i]
            if not patient.dead:
                self.damage(i, self.draw.dice(f"{self.round}/inside/{i}", 3, 6))
        if self.stunned or not self.boss.hp:
            self.stunned = False
            self.counter["skips"] += 1
            return
        self.boss.prone = False
        self.dragon = NEAR
        self.hit("bite", f"{self.round}/bite")
        self.hit("slam", f"{self.round}/slam")

    def react(self, after):
        if self.stunned or not self.boss.hp or not self.legendary:
            return
        tag = f"{self.round}/after/{after}"
        if self.breath and self.legendary == 3:
            targets = self.threat(tag, 60)[:2]
            if len(targets) == 2:
                self.legendary = 0
                damage = self.draw.dice(tag + "/bolts", 4, 10)
                for i in targets:
                    if not self.save(i, 2, 15, tag + f"/dex/{i}"):
                        self.damage(i, damage)
                self.counter["arcs"] += 1
                return
        if self.threat(tag, 10):
            self.hit("slam", tag)
            self.legendary -= 1
            self.counter["slam"] += 1
        elif self.threat(tag, 60):
            self.dragon = NEAR
            self.legendary -= 1
            self.counter["glide"] += 1

    def teleport(self, i, companion, label):
        points = {i: (10, 16)}
        # The pair control requires actual mutual communication, a willing
        # conscious passenger and verified adjacency within the gullet.
        if self.escape == "pair" and companion is not None:
            points[companion] = (11, 16)
        self.counter["door"] += 1
        occupied = {self.place[p] for p in self.team if p not in self.swallowed}
        if set(points.values()) & occupied:
            self.counter["doorFailed"] += 1
            damage = self.draw.dice(label + "/collision", 4, 6)
            for j in points:
                self.damage(j, damage)
            return
        for j, destination in points.items():
            grid.consistent(
                base.feet(self.mode, destination, points[i]) <= 5
                and gap(self.mode, self.dragon, destination) < 500,
                "unseen destination",
            )
            self.swallowed.remove(j)
            self.place[j] = destination
        self.counter["rescued"] += len(points) - 1

    def action(self, i):
        n = self.names[i]
        char = self.team[i]
        self.reactions[i] = True
        if n == "Wizard":
            self.shield = False
        label = f"{self.round}/person/{i}"
        if char.dying:
            char.death_save(self.draw.number(label + "/save", 20))
        if not char.hp:
            return
        if i in self.swallowed:
            if n == "Fighter" and self.wind and char.hp * 2 <= char.maximum:
                self.wind -= 1
                char.heal(10 + self.draw.number(label + "/help", 10))
            if n == "Wizard" and self.escape != "blocked" and self.pay(n, 4):
                # A previously seen floor square. A blocked space consumes
                # the spell. This trial has no additional occupants there.
                self.paid = i
                companion = next(
                    (j for j in sorted(self.swallowed) if j != i and self.team[j].hp),
                    None,
                )
                self.teleport(i, companion, label)
            return
        moved = char.prone
        char.prone = False
        if self.screen(i):
            return
        if n == "Fighter" and self.wind and char.hp * 2 <= char.maximum:
            self.wind -= 1
            char.heal(10 + self.draw.number(label + "/help", 10))
        spell = False
        if n == "Druid":
            if not any(
                u.dying and k not in self.swallowed for k, u in self.team.items()
            ):
                spell = self.rescue(label)
            hurt = [
                k
                for k, u in self.team.items()
                if k not in self.swallowed and not u.dead and 2 * u.hp <= u.maximum
            ]
            if hurt and not spell:
                k = min(hurt, key=lambda k: (self.team[k].hp, k))
                slot = self.pay(n, 1)
                if slot:
                    self.team[k].heal(5 + self.draw.dice(label + "/care", 2 * slot, 4))
                    spell = True
                    self.counter["care"] += 1
        scout = "Rogue" if "Rogue" in self.names else "Wizard"
        available = {p for j, p in enumerate(self.names) if self.seen(j)}
        observe = (
            scout
            if self.fixed
            else next(
                p
                for p in ("Rogue", "Wizard", "Druid", "Fighter", "Ref")
                if p in available
            )
        )
        if self.study and not self.counter["study"] and n == observe:
            self.counter["study"] = 1
            self.counter["othersInspect"] += int(n != scout)
            d = self.draw.number("inspect/" + n, 20)
            bonus = {"Rogue": 10, "Wizard": 9, "Druid": 9, "Fighter": 7, "Ref": 2}[n]
            self.linked = (max(10, d) if n == "Rogue" else d) + bonus >= 14
            return
        if (
            self.linked
            and not self.asked
            and self.round >= self.stance.arrived
            and not self.wall
        ):
            primary = next((p for p in ("Rogue", "Ref") if p in available), None)
            lead = primary
            if not self.fixed and lead != "Rogue":
                # A speaker can still take over before the first proposal.
                if self.wind and "Fighter" in available:
                    lead = "Fighter"
                elif not lead and "Druid" in available:
                    lead = "Druid"
            if n == lead:
                self.asked = True
                self.counter["othersSpeak"] += int(n != primary)
                d = self.draw.number("final plea/" + n, 20)
                total = (max(10, d) if n == "Rogue" else d) + {
                    "Rogue": 4,
                    "Fighter": -1,
                    "Ref": 2,
                    "Druid": 0,
                }[n]
                if n == "Fighter" and self.wind and total < 20:
                    total += self.draw.number("final plea/Fighter/wind", 10)
                    if total >= 20:
                        self.wind -= 1
                        self.counter["speechWind"] += 1
                self.truce = total >= 20
                return
        # Only after learning about the corruption and while the dragon
        # is over the clear strip south of the hazard. This is a control
        # with prior knowledge of the chapter-specific temporary remedy.
        if (
            self.stun
            and n in self.slots
            and self.linked
            and not spell
            and self.dragon == NEAR
            and self.boss.hp
            and not self.stunned
            and n not in self.spent
            and all(z[1] >= 16 for z in self.place)
            and self.pay(n, 3)
        ):
            self.spent.add(n)
            self.paid = i
            self.stunned = self.draw.number(label + "/suppress", 20) + 5 >= 15
            self.counter["success"] += int(self.stunned)
            return
        first_target = next(j for j in (3, 2, 0, 1) if self.root[j])
        if (
            n == "Druid"
            and (
                self.stay
                or base.feet(self.mode, self.place[i], base.CELLS[first_target]) > 60
            )
            and self.place[i] == base.START[i]
            and self.place[i] != base.move(self.mode)[i]
        ):
            target = base.move(self.mode)[i]
            grid.consistent(
                base.feet(self.mode, self.place[i], target) == 5
                and (
                    gap(self.mode, self.dragon, self.place[i]) > 10
                    or gap(self.mode, self.dragon, target) <= 10
                ),
                "unpaid opportunity",
            )
            self.place[i] = target
            moved = True
        swings = 1
        if n == "Fighter":
            swings = 4 if self.surge else 2
            self.surge = False
        for atk in range(swings):
            k = next(j for j in (3, 2, 0, 1) if self.root[j])
            point = self.place[i]
            if n not in ("Druid", "Wizard"):
                if not self.arrows[i]:
                    break
                self.arrows[i] -= 1
            reach = 60 if n == "Druid" else 120 if n == "Wizard" else 80
            grid.consistent(
                base.feet(self.mode, point, base.CELLS[k]) <= reach, "range"
            )
            block = base.cover(point, base.CELLS[k]) if self.dragon == FIRST else 0
            damage, kind = base.attack(
                self.draw,
                n,
                self.round,
                i,
                atk,
                ac=17 + block,
                steady=n == "Rogue" and not moved,
                threatened=bool(self.boss.hp)
                and not self.stunned
                and gap(self.mode, self.dragon, point) <= 5,
                potent=n == "Druid" and self.potent,
            )
            if damage:
                self.targets.add(i)
                self.hits.append((k, damage, kind))
                self.root[k] = max(
                    0, self.root[k] - damage * (2 if kind in ("fire", "radiant") else 1)
                )
            if not any(self.root):
                break
        if (
            n == "Druid"
            and not self.stay
            and self.place[i] != base.START[i]
            and self.place[i] == (9, 15)
        ):
            # The two ordinary steps cost ten feet total, even after
            # standing up. Leave room beneath a descending dragon.
            grid.consistent(
                base.feet(self.mode, self.place[i], base.START[i]) == 5
                and (
                    gap(self.mode, self.dragon, self.place[i]) > 10
                    or gap(self.mode, self.dragon, base.START[i]) <= 10
                ),
                "unsafe return step",
            )
            self.place[i] = base.START[i]
            self.counter["returned"] += 1

    def finish(self):
        ending = "limit"
        for r in range(1, 9):
            self.round = r
            for i in self.order:
                self.paid = None
                if i == 5:
                    self.turn()
                    if self.boss.dead:
                        ending = "down"
                        break
                elif i == 4:
                    if r < self.stance.arrived:
                        continue
                    self.hunters()
                    if self.boss.dead or (
                        self.intervene == "stop" and not self.boss.hp
                    ):
                        ending = "down"
                        break
                    self.react("hunters")
                else:
                    if self.team[i].dead:
                        continue
                    self.action(i)
                    if not any(self.root):
                        ending = "cleared"
                        break
                    self.react(i)
                if not any(self.seen(x) for x in self.team) and not any(
                    self.names[j] == "Wizard"
                    and self.team[j].hp
                    and self.escape != "blocked"
                    and any(self.slots["Wizard"][3:])
                    for j in self.swallowed
                ):
                    ending = "isolated"
                    break
            if ending != "limit":
                break
        require(
            tuple(self.root) == base.ends.blisters(self.hits)
            and self.counter["WizardSlots"] + sum(self.slots["Wizard"]) == 14
            and self.counter["DruidSlots"] + sum(self.slots["Druid"]) == 15
            and min(self.arrows) >= 0
            and self.boss.hp >= 0,
            "lost state",
        )
        # The clock stops at the fourth destruction. A hunter who never
        # stood down can still be a threat; do not award safety or a report.
        return dict(
            n=1,
            cleared=int(ending == "cleared"),
            dragonDown=int(ending == "down"),
            separated=int(ending == "isolated"),
            late=int(ending == "limit"),
            noThreat=int(
                ending == "cleared"
                and self.truce
                and bool(self.boss.hp or self.boss.stable)
            ),
            deadDragon=int(self.boss.dead),
            clearedAtZero=int(ending == "cleared" and not self.boss.hp),
            zeroThenFree=int(ending == "cleared" and bool(self.counter["fell"])),
            pendingInside=int(
                ending == "cleared"
                and any(not self.team[j].dead for j in self.swallowed)
            ),
            aliveInside=sum(not self.team[i].dead for i in self.swallowed),
            deaths=sum(t.dead for t in self.team.values()),
            zero=sum(not t.dead and not t.hp for t in self.team.values()),
            turns=self.round,
            asked=int(self.asked),
            truce=int(self.truce),
            volley=self.counter["volley"],
            arrows=80 - sum(self.arrows),
            usedSurge=int(not self.surge),
            wind=4 - self.wind,
            dispel=len(self.spent),
            **{
                k: self.counter[k]
                for k in (
                    "study",
                    "success",
                    "skips",
                    "shield",
                    "dodge",
                    "care",
                    "arcs",
                    "slam",
                    "glide",
                    "healDragon",
                    "raiseDragon",
                    "dragonSave",
                    "fell",
                    "resisted",
                    "walls",
                    "breaks",
                    "concentration",
                    "prevented",
                    "returned",
                    "othersInspect",
                    "othersSpeak",
                    "speechWind",
                    "swallowed",
                    "door",
                    "doorFailed",
                    "rescued",
                    "reroll",
                    "WizardSlots",
                    "DruidSlots",
                )
            },
        )


def simulate(mode, seed, replaced, policy, *, edition="XMM"):
    arrival, warning, hold, potent, stun, breath, study, *extra = policy
    return Fight(
        mode,
        seed,
        replaced,
        potent=potent,
        stance=base.Stand(arrival, warning, hold),
        stun=stun,
        breath=breath,
        study=study,
        escape=extra[0] if extra else "solo",
        fixed=len(extra) > 1 and extra[1] == "fixed",
        stay=len(extra) > 1 and extra[1] == "stay",
        intervene=extra[2] if len(extra) > 2 else "stop",
        covered=extra[3] if len(extra) > 3 else 0,
        edition=edition,
    ).finish()


SCENES = {
    "here": (1, False, "none", False, False, True, True),
    "wall": (1, False, "none", False, False, True, True, "solo", "normal", "revive", 5),
    "split": (
        1,
        False,
        "none",
        False,
        False,
        True,
        True,
        "solo",
        "normal",
        "revive",
        3,
    ),
    "wallDirect": (
        4,
        False,
        "none",
        False,
        False,
        True,
        True,
        "solo",
        "normal",
        "revive",
        5,
    ),
    "wallPause": (
        1,
        True,
        "observe",
        False,
        False,
        True,
        True,
        "solo",
        "normal",
        "revive",
        5,
    ),
    "fixed": (1, False, "none", False, False, True, True, "solo", "fixed"),
    "pause": (1, True, "observe", False, False, True, True),
    "stand": (1, True, "hold", False, False, True, True),
    "direct": (4, False, "none", False, False, True, True),
    "noStudy": (1, False, "none", False, False, True, False),
    "potent": (1, False, "none", True, False, True, True),
    "suppress": (1, False, "none", False, True, True, True),
    "waitBelow": (1, False, "none", False, True, True, True, "solo", "stay"),
    "melee": (1, False, "none", False, False, False, True),
    "silent": (1, False, "none", False, False, True, True, "blocked"),
    "watch": (1, False, "none", False, False, True, True, "solo", "normal", "watch"),
    "revive": (1, False, "none", False, False, True, True, "solo", "normal", "revive"),
    "early": (1, False, "none", False, False, True, True, "solo", "normal", "early"),
    "revivePause": (
        1,
        True,
        "observe",
        False,
        False,
        True,
        True,
        "solo",
        "normal",
        "revive",
    ),
    "reviveDirect": (
        4,
        False,
        "none",
        False,
        False,
        True,
        True,
        "solo",
        "normal",
        "revive",
    ),
    "pair": (1, False, "none", False, False, True, True, "pair"),
}


def measure(edition="XMM"):
    groups = {}
    # Same task, weapon and monster rolls wherever the physical action
    # survives the intervention. Keep the base opening for every comparison.
    for rule, mode, who in product(SCENES, grid.MODES, ("none", *base.TEAM)):
        if rule == "potent" and who == "Druid":
            continue
        for k, seed in enumerate(base.SEEDS):
            outcome = simulate(mode, seed, who, SCENES[rule], edition=edition)
            for b in (k // 512, 2):
                by = groups.setdefault((mode, rule, b, who), Counter())
                by.update(outcome)
    out = []
    for (m, plan, batch, who), t in sorted(groups.items()):
        require(
            t["n"] == (1024 if batch == 2 else 512)
            and sum(t[v] for v in ("cleared", "dragonDown", "separated", "late"))
            == t["n"]
            and t["noThreat"] <= t["cleared"]
            and t["pendingInside"] <= t["cleared"]
            and t["rescued"] <= t["door"] <= t["swallowed"],
            "unbalanced result",
        )
        out.append(
            dict(mode=m, plan=plan, batch=batch, replaced=who, **t, rankEligible=False)
        )
    return out


def build(out=None):
    check = grid.choose({m: {"lanes": base.move(m)} for m in grid.MODES}, audit)
    book = base.PUBLIC / "evidence.json"
    require(
        json.loads(book.read_bytes())["code"] == sha(Path(base.__file__).read_bytes()),
        "review prior study",
    )
    source = {}
    for f, section, ids in (
        ("class/class-fighter.json", "classFeature", (24, 35)),
        ("class/class-rogue.json", "classFeature", (34,)),
        ("class/class-druid.json", "classFeature", (30, 31, 32)),
        ("spells/spells-xphb.json", "spell", (99, 103, 180, 216, 304)),
        ("variantrules.json", "variantrule", (220,)),
    ):
        for i in ids:
            key = "/" + section + "/" + str(i)
            source[f + "#" + key] = digest(read(f, key))
    for f, ptr in (
        ("conditionsdiseases.json", "/status/2"),
        ("spells/spells-xphb.json", "/spell/373"),
        ("spells/spells-xphb.json", "/spell/133"),
    ):
        source[f + "#" + ptr] = digest(read(f, ptr))
    require(
        "Component Pouch"
        in {item[0] for item in base.burden_sheets.kit("Wizard", 10)["items"]},
        "material",
    )
    meta = {
        "previous": sha(book.read_bytes()),
        "code": sha(Path(__file__).read_bytes()),
        "additional": source,
        "party": digest(stats()),
        "rankEligible": False,
        "grid": check,
    }
    if out is None:
        saved = json.loads((PUBLIC / "evidence.json").read_bytes())
        older, amount, stamp = saved.pop("reference")
        require(
            older == "contact-2014.csv"
            and amount == 624
            and len(data(PUBLIC / older)) == amount
            and sha((PUBLIC / older).read_bytes()) == stamp,
            "changed legacy conditions",
        )
        name, n, h = saved.pop("table")
        require(
            saved == meta
            and name == "contact.csv"
            and n == 624
            and sha((PUBLIC / name).read_bytes()) == h
            and len(data(PUBLIC / name)) == n,
            "changed experiment",
        )
        return
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()), "outside"
    )
    table = measure()
    out.mkdir()
    meta["table"] = save(out, "contact", table)
    meta["reference"] = save(out, "contact-2014", measure("MM"))
    (out / "evidence.json").write_bytes(encode(meta))
    print(meta["grid"], meta["table"])


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
