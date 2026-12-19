"""Observe the shaft at points that the rescuer actually traverses.
Only the next segment changes. Combat and the subsequent pickup still run.
"""

from dataclasses import dataclass

from .chain_catalog import require
from .egress_field import Policy, pay_onward
from .egress_plan import down_prices, kit, turns
from .egress_trials import Run
from .timely_aid import methods


@dataclass(frozen=True)
class Steps(Policy):
    inspect: bool = True
    watch: bool = False
    ranged: bool = False


class StopOnWall(Exception):
    """Successful early stop in the shared ascent, before the floor step."""


class Watch(Run):
    stationed = False

    def attend(self, p):
        self.stand_cost = p.speed // 2 if p.life.prone else 0
        try:
            super().attend(p)
        except StopOnWall:
            require(self.stationed and self.track["turned"] == self.turn, "unpriced observation")

    def landing(self, p):
        if self.rule_set.inspect:
            self.inspect_route(p)
        return super().landing(p)

    def inspect_route(self, p):
        # A full approach and a successful wall check or a usable line
        # have already been confirmed. Reprice only the walked prefix.
        require(p.hp and (self.holding_line or p.climbing), "no support")
        start = p.pos
        main, bonus = p.main, p.bonus
        observer = kit(p)
        path = self.shaft[p.i]
        q = self.party[self.lead]
        entry = start[2]
        for z in range(entry, 81, 5):
            pt = [start[0], 0, z]
            if self.occupied(p, pt):
                continue
            # The route itself is committed. A choice only occurs after
            # checking the actual line of sight at this point.
            p.pos = pt
            if not self.sight(p, q, 60):
                continue
            distance = (
                self.stand_cost + (5 if entry == 70 else 0) + (z - entry) * (1 if observer.climb else 2)
            )
            p.main = p.bonus = True
            require(pay_onward(p, distance), "could not get here")
            if not q.hp:
                can = any(
                    self.sight(p, q, r) for _, r in methods(p, current=True, main=p.main, bonus=p.bonus)
                )
                if not can:
                    continue
            elif self.rule_set.ranged:
                continue
            self.exit["sighted"] = 1
            self.exit["watchDown"] = int(not q.hp)
            self.exit["height"] = z
            self.diary.append([self.turn, "look", z, list(q.pos), int(q.hp > 0), distance])
            self.stationed = True
            self.perch = False
            p.path = path["cells"].index(pt)
            self.track["turned"] = self.turn
            self.take(p)
            if not q.hp:
                self.raise_one(p)
                self.exit["fromWell"] = int(q.hp > 0)
            if p.main:
                p.dodge = True
                p.main = False
            raise StopOnWall()
        p.pos = start
        p.main, p.bonus = main, bonus

    def move(self, p):
        if not (self.stationed and self.rule_set.watch and p.i == self.observer and p.awake):
            return super().move(p)
        q = self.party[self.lead]
        # Wait only while actually seeing the other person above us
        # and while at least one spare turn remains beyond the way out.
        path = self.shaft[p.i]
        bills = down_prices(kit(p), path["start"][0])[p.path :]
        needed = turns(bills, p.speed, p.h.entry.seat.swift)
        if (
            self.sight(p, q, 60)
            and q.pos[2] > p.pos[2]
            and self.rule_set.deadline - self.turn > needed
            and (
                q.hp or any(self.sight(p, q, r) for _, r in methods(p, current=False, main=True, bonus=True))
            )
        ):
            self.exit["watchRounds"] += 1
            if not self.begin(p):
                return
            if not q.hp:
                self.raise_one(p)
            if p.main:
                p.main = False
                p.dodge = True
            return
        self.stationed = False
        return super().move(p)
