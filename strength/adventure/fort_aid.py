"""Help at the current location, area placement with actual friendly-fire checks."""

from functools import lru_cache

from .fort_attack import Attacks
from .fort_map import FLOOR, gap, ray
from .fort_units import R


@lru_cache(20480)
def footprint(mode, points, radius, shape, floor=FLOOR):
    return frozenset(
        (x, y)
        for x, y in floor
        if any(
            (
                gap(mode, t, (x, y)) <= radius
                if shape == "ball"
                else -2 <= t[0] - x <= 3 and -2 <= t[1] - y <= 3
            )
            and ray((x, y), t, floor) is not None
            for t in points
        )
    )


class Aid(Attacks):
    def marked(self, p, q):
        return q.i in self.attempted or q.hp * 2 <= q.life.maximum

    def set_focus(self, p, name, rank, targets, turns):
        self.release(p)
        p.focus = (name, rank, tuple(q.i for q in targets), self.tick + turns)

    def protect(self, p, q, name):
        if not p.card or not self.sight(p, q):
            return False
        allow = {
            "Wall of Force": (5, 120),
            "Hold Monster": (5, 90),
            "Banishment": (4, 30),
            "Hypnotic Pattern": (3, 120),
        }
        rank, limit = allow[name]
        if not self.sight(p, q, limit) or name not in p.available or not p.slot(rank) or p.focus:
            return False
        if name == "Wall of Force" and self.force is not None:
            return False
        nearby = [
            t for t in self.live() if t is not q and t.awake and self.sight(p, t, limit) and t.i != self.force
        ]
        targets = [q, *nearby]
        # Do not place a dome where another creature shares its space.
        if name == "Wall of Force" and (
            q.size != 2 or any(self.dist(q, u) <= 5 for u in self.present() if u is not q)
        ):
            return False
        if name == "Hypnotic Pattern":
            zone = self.aim(p, targets, 15, 120, "cube")
            if zone is None or q not in zone[1]:
                return False
            targets = zone[1]
        pay = self.cast(
            p, name, rank, "control/" + name, up=name in ("Hold Monster", "Banishment") and len(targets) > 1
        )
        if pay <= 0:
            return pay < 0
        if name == "Wall of Force":
            self.set_focus(p, name, pay, [q], 100)
            self.force = q.i
            self.free(q)
            self.note("wall", q.i)
            return True
        if name != "Hypnotic Pattern":
            targets = targets[: pay - rank + 1]
        failed = []
        for t in targets:
            stat = 5 if name == "Banishment" else 4
            if self.save(t, stat, dict(p.card.kit.controls)[name], "control/" + str(t.i), magic=True):
                continue
            failed.append(t)
            if name == "Banishment":
                t.vanish = p.i
                self.free(t)
            else:
                self.disable(t, (name, p.i, dict(p.card.kit.controls)[name]))
        if failed:
            self.set_focus(p, name, pay, failed, 10)
            self.notify(p, "stopped", *failed)
        self.note("control", name, [x.i for x in failed])
        return True

    def aim(self, p, enemies, radius, reach, shape="ball"):
        if not enemies:
            return None

        def zone(t):
            return footprint(self.mode, t.tiles, radius, shape, self.floor)

        friends = self.party if p.card else self.live()
        forbidden = set()
        for h in friends:
            if h.active and not h.life.dead:
                forbidden.update(zone(h))
        if p.card:
            for cell in self.civilians:
                forbidden.update(footprint(self.mode, (cell,), radius, shape, self.floor))
        possible = footprint(self.mode, p.tiles, reach, "ball", self.floor) - forbidden
        if not possible:
            return None
        targets = [(u, zone(u)) for u in enemies]
        # Search empty centers as well. Public board, not later saves.
        choices = set.union(*(set(subset) for _, subset in targets)) & possible
        if not choices:
            return None
        point = max(
            choices,
            key=lambda c: (sum(c in v for _, v in targets), c in targets[0][1], -gap(self.mode, p.pos, c), c),
        )
        return point, [u for u, v in targets if point in v]

    def heal(self, p, who, amount, name):
        life = who.life if hasattr(who, "life") else who
        down = life.hp == 0
        if not life.heal(max(1, amount)):
            return
        if down:
            self.record["raised"] += 1
            self.notify(p, "revived", who)
        if who is not life:
            who.stood += int(down)
        self.note("heal", name, who.i if who is not life else "commander", amount)

    def aid_one(self, p, q, *, commander=False):
        other = self.enemy[R] if commander else q
        close = self.command_reach(p, 5) if commander else self.sight(p, q, 5)
        far = self.command_reach(p, 60) if commander else self.sight(p, q, 60)
        if not far:
            return False
        if p.bonus and close and p.stock["lay"]:
            p.debit("lay")
            p.bonus = False
            self.heal(p, q, 1, "lay")
            return True
        if p.rage:
            return False
        if p.bonus and p.aid.heal is not None:
            if p.stock["slotless"]:
                p.debit("slotless")
                self.notify(p, "cast")
                rank = -1 if self.counter(p, "initiate") else 1
            else:
                rank = self.cast(p, "Healing Word", 1, "word")
            if rank:
                p.bonus = False
                if rank > 0:
                    self.heal(p, q, self.total("word", 2 * rank, 4) + p.aid.heal, "word")
                return True
        if p.main and "Cure Wounds" in p.available and close:
            rank = self.cast(p, "Cure Wounds", 1, "touch")
            if rank:
                p.main = False
                if rank > 0:
                    self.heal(p, q, self.total("touch", 2 * rank, 8) + p.card.dc - 13, "touch")
                return True
        if p.main and "Heal" in p.available and (rank := self.cast(p, "Heal", 6, "heal")):
            p.main = False
            if rank > 0:
                self.heal(p, q, 70 + 10 * (rank - 6), "heal")
            return True
        if p.main and (close or "Spare the Dying" in p.available):
            life = q if commander else q.life
            if not life.dying:
                return False
            p.main = False
            if "Spare the Dying" in p.available:
                if self.cast(p, "Spare the Dying", 0, "spare") > 0:
                    life.stabilize()
            elif close:
                check = p.aid.hand.entry.seat.actor["Medicine"]
                if max(check.floor, self.roll("medicine")) + check.modifier >= 10:
                    life.stabilize()
            self.note("help", "Nor" if commander else other.i, life.stable)
            return True
        return False

    def aid_allies(self, p):
        down = [t for t in self.party if not t.hp and not t.life.dead and self.sight(p, t, 60)]
        commander = self.room.guards[0]
        nor = not commander.hp and not commander.dead and self.command_reach(p, 60)
        if not down and not nor:
            return
        down.sort(key=lambda t: (not t.life.dying, t.i not in self.unplayed, self.dist(p, t), t.i))
        if len(down) + int(nor) > 1 and p.bonus and not p.rage and p.aid.mass is not None:
            rank = self.cast(p, "Mass Healing Word", 3, "mass")
            if rank:
                p.bonus = False
                if rank > 0:
                    amount = self.total("mass", rank - 1, 4) + p.aid.mass
                    for ally in down[: 6 - int(nor)]:
                        self.heal(p, ally, amount, "mass")
                    if nor:
                        self.heal(p, commander, amount, "mass")
                return
        if nor and self.rule.goal == "rescue" and self.aid_one(p, commander, commander=True):
            return
        for t in down:
            if self.aid_one(p, t):
                return
        if nor:
            self.aid_one(p, commander, commander=True)

    def pulse(self, h, t):
        if not h.focus or h.focus[0] != "Spirit Guardians" or not t.hp or not self.sight(h, t, 15):
            return
        key = (h.i, t.i)
        if key in self.pulsed:
            return
        self.pulsed.add(key)
        c = f"guardians/{h.i}/{t.i}"
        amount = self.total(c, h.focus[1], 8)
        if self.save(t, 4, h.card.dc, c + "/save", magic=True):
            amount //= 2
        if self.damage(t, amount, c, "radiant") > 0:
            self.notify(h, "hurt", t)

    def entry_effects(self, p, n, previous=None):
        for h, t in [(p, u) for u in self.live()] if p.card else [(u, p) for u in self.party]:
            if not h.focus or h.focus[0] != "Spirit Guardians":
                continue
            other = t if p.card else h
            if previous is not None and self.sight_at(previous, p.size, other.pos, other.size, 15):
                continue
            self.pulse(h, t)

    def command_reach(self, p, feet):
        if self.room.gate.blocked or p.pos[1] <= 0:
            return False
        return gap(self.mode, p.pos, self.command_pos()) <= feet

    def command_pos(self):
        return (4, 12) if self.room.position & 1 else (4, 10)
