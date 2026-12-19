"""Funnel through S4, or teleport through the collapse; no free round or recovery."""

from .fort_hostiles import Hostiles
from .fort_map import cells, shortest
from .fort_units import ROOF, Body


class Finish(Hostiles):
    def release_roof(self):
        # From S5 to S4: measured to the upper landing, the climb, the
        # thirty-foot staircase and the ground-floor door. The three
        # combatants keep distinct positions and actions while arriving.
        for uid in ROOF:
            p = Body(uid, (-4, 3))
            p.active = False
            p.in_transit = True
            p.entry_delay = 25 + 20 + (60 if p.size == 2 else 30) + 15
            self.enemy[uid] = p
            self.pending.append(uid)
            self.incoming[uid] = -(p.init + self.roll("roof/init/" + uid))
        self.note("reinforcements", self.station.roof_reason)

    def enter(self):
        if not self.pending or not self.incoming:
            return
        self.phase = "reinforcements"
        self.order.extend((value, 0, uid) for uid, value in self.incoming.items())
        self.order.sort()
        self.incoming.clear()

    def arrivals(self, p):
        placed = {cell for unit in self.present() for cell in unit.tiles}
        teleport = p.i == ROOF[0] and p.ready and self.rule.roof == "hole"
        # Count every cell; do not put a second demon in a blocked entry.
        options = ((-5, 8), (-5, 7), (-6, 8)) if teleport else ((-4, 3),)
        spot = next((t for t in options if set(cells(t, p.size)) <= self.floor - placed), None)
        distance = 0 if teleport else p.entry_delay
        self.owner = p.i
        pace = p.speed
        p.rushed = p.i == "Garos" and distance > pace
        if p.rushed:
            pace += p.speed // 2
            p.bonus = False
        sprint = distance > pace
        if not teleport:
            p.entry_delay = max(0, distance - pace - p.speed * int(sprint))
        if not spot or not teleport and p.entry_delay > 0:
            self.note("approach", p.i, p.entry_delay)
            return False
        p.pos = spot
        p.active = True
        p.in_transit = False
        self.pending.remove(p.i)
        self.note("land", p.i, spot, teleport, sprint)
        if teleport:
            p.ready = False
        p.arrival = (teleport, sprint, max(0, pace + p.speed * int(sprint) - distance))
        return True

    def open_office(self):
        # Proof of access only after *all* seven combatants are gone.
        # Kills do not automatically turn into an audience.
        if not self.station.defeated.issuperset(self.enemy):
            return False
        if not self.room.gate.blocked:
            return True
        # All demons are actually dead or permanently banished; the
        # acknowledged call removes the barricade but not the lock.
        self.note("called")
        users = [p for p in self.party if p.awake and p.aid.hand.entry.seat.lock() is not None]
        if users:
            h = max(users, key=lambda t: t.aid.hand.entry.seat.lock().modifier)
            journey = shortest(
                self.mode, h.pos, 1, (3, 9), 1, 5, limit=self.path_limit - 20, floor=self.floor
            )
            if not journey:
                return False
            self.record["walkToNor"] = max(self.record["walkToNor"], (journey[1] + h.speed - 1) // h.speed)
            self.note("locksmith", h.i, journey[0])
            check = h.aid.hand.entry.seat.lock()
            for j in range(10):
                if max(check.floor, self.roll(f"lock/{j}")) + check.modifier >= 20:
                    self.record["lockActions"] = j + 1
                    return True
                if check.modifier < 0:
                    break
        return False

    def settle(self):
        if self.finished != "cleared":
            return
        self.record["post"] = 1
        # No attacks are rolled against a dead foe. Derive elapsed time
        # from an actual walk to the S3 threshold. Resolve intervening
        # recovery/checks before recording an audience.
        self.owner = "return"
        time = 0
        self.after_battle()
        if self.soldiers[0].stable and any(h.awake for h in self.party):
            hours = self.roll("stable/Nor", 4)
            self.tick += 600 * hours
            self.soldiers[0].heal(1)
            self.record["waitHours"] = hours
            self.note("stable-awake", hours)
        if not self.soldiers[0].hp:
            return
        routes = []
        for h in self.party:
            if not h.awake:
                continue
            path = shortest(self.mode, h.pos, 1, (3, 9), 1, 5, limit=self.path_limit - 20, floor=self.floor)
            if path:
                routes.append((path[1], h.i, path))
        if not routes:
            return
        _, j, path = min(routes)
        h = self.party[j]
        if h.life.prone:
            h.life.prone = False
            time += 1
        time += (path[1] + h.speed - 1) // h.speed
        self.note("arrive", j, path[0], time)
        self.record["walkToNor"] = time
        if not self.open_office():
            return
        # The last five-foot/ten-foot crossing and approach to Nor.
        self.tick += self.record["walkToNor"] + self.record["lockActions"] + 1
        report = self.station.report(met=True, stone=self.rule.stone, offered=self.rule.stone)
        self.record["met"] = 1
        self.record["allied"] = int(report["state"] == "allied")
        self.record["stone"] = int(report["handed"])
        self.note("audience", report["state"], report["handed"])

    def after_battle(self):
        for j in range(1, 7):
            self.tick += 1
            self.owner = "after"
            for p in self.party:
                if p.life.dying:
                    p.life.death_save(self.roll(f"return/{p.i}"), self.aura(p))
                if (
                    p.stun
                    and p.stun[0] == "word"
                    and self.save(p, 2, p.stun[2], f"shake/{p.i}", important=True)
                ):
                    p.stun = None
                if p.awake:
                    p.reset()
            for h in self.party:
                if not h.awake:
                    continue
                h.spent = False
                h.main = True
                self.unplayed = set()
                self.aid_allies(h)
            for i, t in enumerate(self.soldiers):
                if t.dying:
                    t.death_save(self.roll(f"guard/{i}"))
            if (
                j >= 5
                or not any(t.life.dying for t in self.party)
                and not any(t.dying for t in self.soldiers)
            ):
                break
