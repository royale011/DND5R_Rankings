"""Shared spatial and turn state for both sides; distances are in feet."""

from collections import Counter

from .abveku import Dice
from .chain_catalog import require
from .fort_map import (
    DEMONS,
    FLOOR,
    PARTY,
    SIEGE,
    VETERANS,
    between,
    cells,
    gap,
    lanes,
    shortest,
    travel,
)
from .fort_orders import Clock, Evidence
from .fort_units import DANCER, ROOF, Body, G, M, R
from .station_events import Station
from .station_pressure import Office


class Field:
    def __init__(self, team, seed, mode, room, rule, *, trace=False, policy="entered", offset=0, floor=FLOOR):
        require(
            isinstance(floor, frozenset) and (floor is FLOOR or FLOOR <= floor),
            "the station must remain intact",
        )
        self.floor = floor
        self.path_limit = 240 if floor is FLOOR else 540
        self.mode, self.rule = mode, rule
        self.dice = Dice(seed)
        self.log = [] if trace else None
        self.record = Counter()
        self.sign = {k: Evidence() for k in (M, *G, R, *ROOF)}
        self.tick = rule.gap
        self.clock = Clock()
        if rule.sight == "gate":
            self.clock.event("warned", 0)
        if rule.alarm is not None:
            self.clock.event("alarm", rule.alarm)
        self.clock.event(rule.contact, rule.gap)
        self.start = self.clock.start
        self.station = Station(elapsed=rule.gap)
        self.party = [
            Body(i, (x + offset, y), c) for i, (c, (x, y)) in enumerate(zip(team, PARTY, strict=True))
        ]
        self.enemy = {i: Body(i, p) for i, p in zip((M, *G, R), (*DEMONS, SIEGE), strict=True)}
        self.room = Office(room, policy, self.dice, trace=trace)
        self.room.station = self.station
        self.room.guards = tuple(
            self.station.roster[x] for x in ("Fallon Nor", "Garth", "Letta", "Bram", "Marta")
        )
        self.soldiers = self.room.guards
        self.onlookers = rule.sight == "gate"
        self.rangedAct = 0
        self.firstClear = self.firstHall = self.firstDoor = self.roofAt = None
        self.dominant = None
        self.incoming = {}
        self.pending = []
        self.hallLive = False
        self.finished = None
        self.tape = {}
        self.cue = 0
        self.nonces = Counter()
        self.withdrawals = 0
        self.civilians = list(VETERANS)
        self.guardsOutside = list(VETERANS)
        self.passage = False
        self.attempted = set()
        self.assigned = {}
        self.released = []
        self.phase = "court"
        self.events = 0
        self.owner = None
        self.force = None
        self.order = []
        self._memo = {}
        self.audit()

    def note(self, *args):
        if self.log is not None:
            self.log.append((self.tick, self.owner, *args))

    def address(self, event):
        # Match contact-relative rounds across scouting delays. Multiple
        # occurrences inside a turn are distinct even when they use one label.
        key = f"fort/{self.tick - self.start}/{self.owner}/{event}"
        i = self.nonces[key]
        self.nonces[key] += 1
        return key if not i else f"{key}/repeat/{i}"

    def roll(self, event, n=20):
        return self.dice.d(self.address(event), n)

    def total(self, event, n, faces):
        return self.dice.damage(self.address(event), n, faces)

    def present(self):
        return [
            u
            for u in (*self.party, *self.enemy.values())
            if u.active and not u.life.dead and u.vanish is None
        ]

    def live(self):
        return [u for u in self.enemy.values() if u.hp and u.active and u.vanish is None]

    def all_done(self):
        return not any(u.hp for u in self.enemy.values())

    def audit(self):
        cells_used = set()
        for p in self.present():
            require(all(t in self.floor and t not in cells_used for t in p.tiles), "overlap or wall")
            cells_used.update(p.tiles)
            p.check()

    def dist(self, p, q):
        return between(self.mode, p.pos, p.size, q.pos, q.size)

    def sight(self, p, q, limit=500):
        if (
            not p.active
            or not q.active
            or p.vanish is not None
            or q.vanish is not None
            or p.life.dead
            or q.life.dead
        ):
            return False
        if self.dist(p, q) > limit:
            return False
        if self.force and (p.i == self.force or q.i == self.force):
            return False
        return self.sight_at(p.pos, p.size, q.pos, q.size, limit)

    def sight_at(self, a, n, b, m, limit):
        from .fort_map import ray

        return any(
            gap(self.mode, u, v) <= limit and ray(u, v, self.floor) is not None
            for u in cells(a, n)
            for v in cells(b, m)
        )

    def cover(self, a, b):
        if self.dist(a, b) <= 5:
            return 0
        blocks = {pt for t in self.present() if t is not a and t is not b for pt in t.tiles}
        return (
            2
            if all(not blocks.isdisjoint(path) for path in lanes(a.pos, a.size, b.pos, b.size, self.floor))
            else 0
        )

    def notify(self, p, kind, *affected):
        if not p.card:
            return
        # The last visible instant counts for a fallen target or one
        # that vanishes. Knowing a friend's identity is not line of sight.
        for witness in self.live():
            if not witness.awake or not self.sight(witness, p, 120):
                continue
            if affected and not any(
                (
                    self.command_reach(witness, 120)
                    if who is self.soldiers[0]
                    else who is witness or self.sight_at(witness.pos, witness.size, who.pos, who.size, 120)
                )
                for who in affected
            ):
                continue
            self.sign[witness.i].notice(p.i, self.tick, kind)
        self.note("cue", p.i, kind)

    def aura(self, p):
        return max(
            (h.aura for h in self.party if h.awake and self.dist(h, p) <= 10 and self.sight(h, p)), default=0
        )

    def advantage(self, key, good=False, bad=False, faces=20):
        v = self.roll(key, faces)
        if bool(good) != bool(bad):
            v = (max if good else min)(v, self.roll(key + "/other", faces))
        return v

    def save(self, p, stat, dc, key, *, magic=False, important=False, con=False):
        if stat in (0, 1) and (p.impaired or not p.hp):
            return False
        mod = p.saves[stat]
        if p.card:
            mod += self.aura(p) - p.aura
        good = magic and p.i in (M, *G, R, ROOF[0], DANCER) or p.i == "Garos" and p.hp * 2 <= p.life.maximum
        if p.card:
            good |= (
                stat == 0
                and p.rage > 0
                or stat == 1
                and (p.dodge or p.level("Barbarian") >= 2)
                and p.awake
                or con
                and p.card.mind
            )
        bad = p.pinned is not None and stat == 1
        face = self.advantage(key, good, bad)
        if con and p.weakened:
            mod -= self.roll(key + "/static", 6)
        if self.blessing(p):
            mod += self.roll(key + "/bless", 4)
        if face + mod >= dc:
            return True
        if getattr(self, "techniques", False) and p.card:
            return self.rescue_save(p, key, face, mod, dc, important)
        if p.card and important:
            if p.stock["reroll"]:
                p.debit("reroll")
                return self.roll(key + "/indomitable") + p.level("Fighter") + mod >= dc
            for other in self.party:
                if other.awake and other.react and other.stock["flash"] and self.sight(other, p, 30):
                    other.debit("flash")
                    other.react = False
                    return face + mod + other.aid.flash >= dc
        return False

    def blessing(self, p):
        return (
            p.card
            and p.blessed is not None
            and self.party[p.blessed].focus
            and self.party[p.blessed].focus[0] == "Bless"
        )

    def free(self, p):
        for u in self.party:
            u.held.pop(p.i, None)
            if u.pinned == p.i:
                u.pinned = None

    def release(self, p):
        if not p.focus:
            return
        spell, _rank, targets, _end = p.focus
        p.focus = None
        for uid in targets:
            e = self.enemy[uid]
            if spell == "Wall of Force" and self.force == uid:
                self.force = None
            if e.stun and e.stun[1] == p.i and e.stun[0] == spell:
                e.stun = None
            if e.vanish == p.i:
                e.vanish = None
                self.restore_position(e)
        self.note("end", p.i, spell)

    def restore_position(self, p):
        others = {c for q in self.present() if q != p for c in q.tiles}
        if not others.isdisjoint(p.tiles):
            spots = [q for q in self.floor if set(cells(q, p.size)) <= self.floor - others]
            p.pos = min(spots, key=lambda q: (gap(self.mode, p.pos, q), q))

    def disable(self, p, condition):
        p.stun = condition
        p.dodge = False
        p.rage = 0
        self.release(p)
        self.free(p)

    def damage(self, p, amount, source, kind, *, critical=False, packet=None):
        if p.life.dead or not amount:
            return 0
        if not p.card and p.i in (M, *G, R, ROOF[0], DANCER) and kind in ("cold", "fire", "lightning"):
            amount //= 2
        if p.rage and kind in ("piercing", "slashing", "bludgeoning"):
            amount //= 2
        if amount < 1:
            return 0
        full_damage = amount
        if p.temp:
            x = min(p.temp, amount)
            p.temp -= x
            amount -= x
        old = p.hp
        if old and amount >= old and p.death_ward:
            amount = max(0, old - 1)
            p.death_ward = False
            self.record["wardUsed"] += 1
        if old and p.card and old <= amount < old + p.life.maximum and p.stock["nine"]:
            p.debit("nine")
            amount = old - 1
        if p.rage and old and old <= amount < old + p.life.maximum and p.level("Barbarian") >= 11:
            dc = p.relentless
            p.relentless += 5
            if self.save(p, 2, dc, source + "/relentless", important=True):
                p.life.hp = 2 * p.level("Barbarian")
                self.note("relentless", p.i)
                return old - p.hp
        p.life.harm(amount, critical=critical)
        if not p.card:
            self.record["militiaDamage" if source == "garrison" else "partyDamage"] += old - p.hp
        self.note("hurt", p.i, source, amount, p.hp)
        if old and not p.hp:
            self.record["falls" if p.card else "kills"] += 1
            self.release(p)
            self.free(p)
            p.rage = 0
            p.dodge = False
            if p.life.dead:
                p.dead_at = self.tick
        if p.stun and p.stun[0] == "Hypnotic Pattern":
            p.stun = None
        if p.focus and not self.save(
            p, 2, min(30, max(10, full_damage // 2)), source + "/con", con=True, important=True
        ):
            self.release(p)
        return old - p.hp

    def snap(self, p):
        if not p.awake:
            return
        p.life.prone = False

    def route(self, p, q, reach, avoid=False):
        here = self.present()
        blocked = tuple(
            sorted(
                c
                for u in here
                if (bool(u.card) != bool(p.card) and u.awake or u.i == self.force) and u != q
                for c in u.tiles
            )
        )
        reserved = tuple(sorted([c for u in here if u is not p for c in u.tiles] + self.civilians))
        if not p.card:
            blocked = tuple(sorted((*blocked, *self.civilians)))
        return shortest(
            self.mode,
            p.pos,
            p.size,
            q.pos,
            q.size,
            reach,
            blocked,
            reserved,
            p.parity,
            self.path_limit,
            floor=self.floor,
        )

    def walk(self, p, path, *, safe=False):
        if not path or not p.can_move or p.move <= 0:
            return False
        start = p.pos
        r = path[0]
        last = 0
        taken = {tile for q in self.present() if q is not p for tile in q.tiles} | set(self.civilians)
        difficult = {
            t for h in self.present() if not h.awake and bool(h.card) != bool(p.card) for t in h.tiles
        }
        costs = []
        used = 0
        parity = p.parity
        for n in range(1, len(r)):
            v, parity = travel(self.mode, r[n - 1 : n + 1], p.size, parity, floor=self.floor)
            entered = set(cells(r[n], p.size)) - set(cells(r[n - 1], p.size))
            if not difficult.isdisjoint(entered):
                from .fort_map import DEBRIS, ROCKS

                if (DEBRIS | ROCKS).isdisjoint(entered):
                    v += 5
            used += v
            if used > p.move:
                break
            costs.append((used, parity))
            if taken.isdisjoint(cells(r[n], p.size)):
                last = n
        attackers = self.live() if p.card else self.party
        for n in range(1, last + 1):
            if not safe:
                for u in attackers:
                    if not u.awake or not u.react:
                        continue
                    reach = u.reach
                    if self.dist(u, p) <= reach < between(
                        self.mode, u.pos, u.size, r[n], p.size
                    ) and self.sight(u, p):
                        self.opportunity(u, p)
                        if not p.can_move:
                            self.restore_position(p)
                            return False
            p.pos = r[n]
            self.entry_effects(p, n, r[n - 1])
            if not p.can_move:
                self.restore_position(p)
                return False
        if last:
            amount, p.parity = costs[last - 1]
            p.move -= amount
            self.note("walk", p.i, start, p.pos, amount)
        return p.pos != start
