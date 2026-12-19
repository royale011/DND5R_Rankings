"""S1 courtyard attack, retreat, reactions and the shared first pass through initiative."""

from .chain_catalog import require
from .pyarados import COURT
from .station_cards import HOLD, PATTERN, WALL
from .station_controls import Casts, sequence
from .station_events import Station
from .station_hall import Battle, Siege, Targets


class Yard:
    def __init__(self, table, kit, dice, options, *, order=None, trace=False):
        self.opt = options
        self.dice = dice
        self.row, self.targets = table
        self.pos = 8 if options.initial_front else 0
        self.order = sequence(kit, dice) if order is None else order
        require(tuple(sorted(self.order)) == tuple(range(9)), "invalid combat order")
        self.sp = Casts(kit, self.view["reach"][:4], dice, options, self.order)
        self.s = self.sp.s
        self.t = self.sp.t
        self.station = Station()
        self.station.intervene()
        self.room = Battle(self.row, Siege(), dice, self.targets, self.station, trace)
        self.act = self.strangled = self.attempted = self.spell_count = self.dispels = self.teleport = 0
        self.grip = self.pinned = self.blades = self.pincers = self.hammered = 0
        self.spell_targets = set()
        self.signals = {}
        self.log = [] if trace else None
        self.gate_control = None
        self.moved = 0
        self.disengage = self.veto = 0
        self.turn_blocked = 0
        self.hall_attempt = "none"

    @property
    def view(self):
        return self.row["views"][self.pos]

    def event(self, *e):
        if self.log is not None:
            self.log.append(e)

    def blind(self, j):
        return bool(self.t.disabled() >> j & 1)

    def target(self, k, limit, focus=None, spell=False):
        options = []
        for j, d in enumerate(self.view["reach"][4 + k][:4]):
            if not self.s.people[j].hp or d > limit or spell and j in self.spell_targets:
                continue
            pos = self.view["units"][j][0]
            # A spell just witnessed, a visible grip, the armed front line
            # and the guide's shortbow. No HP, class or saving throw rank.
            options.append(
                (
                    (
                        bool(self.sp.observed >> j & 1),
                        bool(self.pinned >> j & 1) and not spell,
                        j == focus,
                        not spell and not self.view["cover"][4 + k][j],
                        j == (2 if spell else 1),
                        -d,
                        pos[0],
                        -pos[1],
                    ),
                    j,
                )
            )
        return max(options)[1] if options else None

    def hit(self, k, i, key):
        p = self.s.people[i]
        blade = not k
        advantage = (
            self.blind(i) or bool(self.pinned >> i & 1) or p.prone and self.view["reach"][4 + k][i] <= 5
        )
        dis = p.prone and self.view["reach"][4 + k][i] > 5
        roll = self.dice.d(key + "/hit")
        if advantage != dis:
            roll = (max if advantage else min)(roll, self.dice.d(key + "/other"))
        ac = p.h.armor + 2 * self.view["cover"][4 + k][i] + 5 * int(getattr(p, "shielded", False))
        attack = roll + (10 if blade else 9)
        if roll == 1 or roll != 20 and attack < ac:
            return False
        if not self.blind(i) and p.reaction and p.spend("Shield", 1, reaction=True):
            self.sp.observed |= 1 << i
            p.shielded = True
            if roll != 20 and attack < ac + 5:
                return False
        times = 2 if roll == 20 else 1
        dmg = self.dice.damage(key + "/weapon", times if blade else 2 * times, 10) + 5
        if blade:
            dmg += self.dice.damage(key + "/necrotic", times * 2, 6)
        if not self.blind(i) and p.reaction:
            if p.h.entry.seat.reliable:
                p.reaction = False
                dmg //= 2
            elif p.h.running:
                p.reaction = False
                dmg = max(0, dmg - self.dice.d(key + "/monk", 10) - p.h.dex - 13)
        self.sp.wound(i, dmg, key)
        self.event("hit", k, i, dmg, p.hp)
        return True

    def constrict(self, who):
        if who is None or not self.s.people[who].hp:
            return
        self.attempted += 1
        event = f"yard/hold/{who}"
        failed = self.blind(who)
        if not failed:
            roll = self.dice.d(event)
            strength = self.sp.kit[who].strength_save
            mod = strength + self.t.save(who, "strength") - self.sp.hands[who].entry.seat.strength
            if self.s.reserve:
                failed = not self.s.reserve.resolve(
                    self.s.people, self.t.links, who, roll, mod, 17, self.t.disabled(), self.dice, event
                )
            else:
                failed = roll + mod < 17
        if failed:
            self.strangled += 1
            self.pinned |= 1 << who
            self.sp.wound(who, self.dice.damage(event + "/hurt", 2, 10) + 4, event)
            self.event("restrained", who)

    def marilith(self):
        if self.row["walk"][0]["feet"] > 40:
            if not self.opt.charged:
                return
            self.teleport = 1
        self.pos |= 1
        i = self.target(0, 5)
        if not self.opt.first_blade:
            self.constrict(i)
        for n in range(6):
            i = self.target(0, 5, i)
            if i is None:
                break
            self.blades += 1
            self.hit(0, i, f"yard/blade/{n}")
        if self.opt.first_blade:
            self.constrict(self.target(0, 5, i))

    def glabrezu(self, k):
        self.pos |= 1 << k
        hand = []
        i = None
        for n in range(2):
            i = self.target(k, 10, i)
            if i is None:
                break
            self.pincers += 1
            if self.hit(k, i, f"yard/pincer/{k}/{n}") and self.s.people[i].hp:
                self.grip |= 1 << i
                hand.append(i)
        reach = self.view["reach"][4 + k][:4]
        if self.sp.dispel(k, reach):
            self.dispels += 1
            return
        j = self.target(k, 60, spell=True)
        if j is not None and self.opt.charged:
            # Declare only the target. The other demon has not been
            # informed whether the cast succeeded.
            self.signals[j] = (k, bool(self.sp.observed >> j & 1), self.s.down(), tuple(self.spell_targets))
            self.spell_targets.add(j)
            self.event("target", k, j, bool(self.sp.observed >> j & 1), self.s.down())
            self.spell_count += 1
            if not self.sp.stop(f"yard/stun/{k}", reach, 9) and self.s.people[j].hp <= 150:
                self.t.stunned |= 1 << j
                self.s.stunned = self.t.stunned
                if j == self.sp.author:
                    self.sp.fall()
                self.event("stunned", j)
            return
        targets = [x for x in hand if self.s.people[x].hp]
        if targets:
            i = targets[0]
            key = f"yard/pummel/{k}"
            self.hammered += 1
            amount = self.dice.damage(key + "/dmg", 3, 6) + 5
            if not self.blind(i):
                roll = self.dice.d(key + "/save")
                if self.pinned >> i & 1:
                    roll = min(roll, self.dice.d(key + "/other"))
                if roll + self.t.save(i, "dex_save") + 2 * self.view["cover"][4 + k][i] >= 17:
                    amount = 0 if self.sp.hands[i].evasion else amount // 2
                elif self.sp.hands[i].evasion:
                    amount //= 2
            self.sp.wound(i, amount, key)

    def player(self, i):
        if self.t.begin(i):
            self.act |= 1 << i
            p = self.s.people[i]
            if not (self.grip | self.pinned) >> i & 1:
                p.prone = False
            other = self.order[self.order.index(i) + 1 :]
            before = len(p.uses)
            self.t.act(i, other)
            if len(p.uses) == before and not self.room.turn:
                self.sp.control(i, self.view["range"][i])
            if (
                self.opt.edge
                and not i
                and not self.room.turn
                and not self.pos & 8
                and self.sp.ready(i)
                and (not self.opt.conditional or not self.sp.ward)
                and not (self.grip | self.pinned) & 1
                and p.h.entry.seat.speed >= 10
                and self.view["range"][i] > 60
                and self.row["views"][self.pos | 8]["range"][i] <= 60
            ):
                leaves = self.row["views"][self.pos | 8]["leaves"]
                # A control spell used the main action. With only a bonus
                # rescue spent, a regular Disengage is still payable.
                used = any(spell in (WALL, PATTERN, HOLD) for spell, _ in p.uses[before:])
                if leaves and used:
                    self.veto = 1
                else:
                    self.disengage = int(bool(leaves))
                    self.pos |= 8
                    self.moved = 5
                    self.t.links = self.view["reach"][:4]
            require(len(p.uses) - before <= 1, "two slots on turn")
            if len(p.uses) > before:
                self.sp.observed |= 1 << i
            self.event("action", i, p.uses[before:])
        self.t.end(i)
        self.s.stunned = self.t.stunned

    def siege(self):
        if self.opt.delay:
            return
        sp = self.sp
        if sp.ward:
            self.gate_control = sp.ward
            self.turn_blocked = 1
            self.room.turn += 1
            if sp.ward == HOLD and max(self.dice.d(f"yard/end/{j}") for j in (1, 2)) + 9 >= sp.dc:
                sp.ward = sp.author = None
                sp.released += 1
        else:
            if sp.cards[0].counter is not None:
                self.hall_attempt = (
                    "obscured"
                    if not self.opt.clear
                    else "beyond"
                    if self.view["range"][0] > 60
                    else "incapacitated"
                    if self.blind(0)
                    else "reaction"
                    if not self.s.people[0].reaction
                    else "depleted"
                    if not sp.ready(0)
                    else "available"
                )
            self.room.assault(lambda n: sp.stop("yard/shatter", self.view["range"], 10, siege=True))

    def run(self):
        for seat in self.order:
            if seat <= 3:
                self.player(seat)
            elif seat == 4:
                self.marilith()
            elif seat == 5:
                self.glabrezu(1)
                self.glabrezu(2)
            elif seat == 6:
                self.siege()
            elif seat == 7:
                self.room.guard_turn(0)
            else:
                for i, name in enumerate(COURT):
                    # An already wounded soldier spends their own action
                    # Disengaging and follows a checked 30-foot route.
                    path = self.row["exits"][i]
                    self.station.retreat(name, out_of_reach=bool(path))
                for j in range(1, 5):
                    self.room.guard_turn(j)
        c = self.sp
        result = self.room.result()
        result.update(
            {
                "untouched": int(self.room.gate.hp == self.room.gate.maximum),
                "tried": c.attempts,
                "effect": c.held,
                "shrug": c.resisted,
                "interrupted": self.turn_blocked,
                "maintained": int(bool(c.ward)),
                "wall": int(self.gate_control == WALL),
                "pattern": int(self.gate_control == PATTERN),
                "hold": int(self.gate_control == HOLD),
                "lost": c.lost,
                "conChecks": c.hits,
                "dispel": self.dispels,
                "stripped": c.stripped,
                "endSave": c.released,
                "counter": c.tried,
                "prevented": c.countered,
                "counterHall": c.stone_answers,
                "stoppedHall": c.stone_stops,
                "uses": c.slots(),
                "nonSlots": c.extra,
                "restrained": self.strangled,
                "constrict": self.attempted,
                "blades": self.blades,
                "pincers": self.pincers,
                "stuns": self.spell_count,
                "pummels": self.hammered,
                "teleported": self.teleport,
                "acted": self.act.bit_count(),
                "none": int(not self.act),
                "ownTurn": self.act & 1,
                "otherTurns": (self.act & 14).bit_count(),
                "partyDown": self.s.down().bit_count(),
                "selfDown": self.s.down() & 1,
                "othersDown": (self.s.down() & 14).bit_count(),
                "revived": self.t.revived.bit_count(),
                "deferred": int(self.opt.delay),
                "moved": self.moved,
                "disengage": self.disengage,
                "veto": self.veto,
                "stepProtected": int(bool(self.moved and self.turn_blocked)),
                "stepDisabled": int(bool(self.moved and self.hall_attempt == "incapacitated")),
                "stepSpent": int(bool(self.moved and self.hall_attempt in ("depleted", "reaction"))),
                "stepTried": int(bool(self.moved and c.stone_source == 0)),
                "counterTooFar": int(self.hall_attempt == "beyond"),
                "wardBefore": int(self.turn_blocked and not c.ward),
                "pool": sum(ca.pool - a for ca, a in zip(c.cards, self.t.lay, strict=True)),
                "origin": sum(ca.initiate and not a for ca, a in zip(c.cards, self.t.initiate, strict=True)),
                "rerolls": sum(x[0] == "reroll" for x in self.s.reserve.events) if self.s.reserve else 0,
                "flashes": sum(x[0] == "flash" for x in self.s.reserve.events) if self.s.reserve else 0,
                "retreat": len(self.station.withdrawn),
            }
        )
        return result


def tables(row):
    return row, Targets(row, Siege())
