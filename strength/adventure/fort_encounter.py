"""Station engagement. Initiative, costs and elapsed turns survive a change of area."""

from .fort_finish import Finish
from .fort_map import between, shortest, travel
from .fort_units import DANCER, ROOF, G, M, R
from .station_events import COURT, HOSTILES, START_HP


class Encounter(Finish):
    def prelude(self):
        # The same three turns elapse whether or not the party has the
        # tools to spend them. Nothing here targets a future enemy.
        if not self.rule.prepared:
            return
        for turn in ("Aid", "Death Ward", "Bless"):
            for p in self.party:
                p.spent = False
                if turn not in p.available:
                    continue
                target = sorted(
                    self.party, key=lambda a: (not a.aid.heal if a.card else True, a.life.maximum, a.i)
                )
                if turn == "Aid" and not self.record["aid"]:
                    rank = p.pay("Aid", 2, up=True)
                    if not rank:
                        continue
                    self.record["aid"] = 1
                    for q in target[:3]:
                        q.life.maximum += 5 * (rank - 1)
                        q.life.hp += 5 * (rank - 1)
                elif turn == "Death Ward":
                    q = next((x for x in target if not x.death_ward), None)
                    if q and p.pay(turn, 4):
                        q.death_ward = True
                elif turn == "Bless" and not any(t.focus and t.focus[0] == "Bless" for t in self.party):
                    rank = p.pay(turn, 1)
                    if not rank:
                        continue
                    p.focus = ("Bless", rank, (), self.start + 10)
                    for q in target[: 2 + rank]:
                        q.blessed = p.i
        self.record["preSlots"] = sum(len(x.used) for x in self.party)

    def rolls(self):
        self.order = []
        for p in self.party:
            face = self.advantage("init/" + str(p.i), p.card.kit.origin.advantage)
            self.order.append((-(p.init + face), 1, p.i))
        # The previously wounded Marilith, the Glabrezu pair, Rendelith,
        # commander and veterans have separate entries in the same order.
        for i, n in ((M, 10), ("pair", 6), (R, 7), ("command", 9), ("guard", 3)):
            self.order.append(
                (-(n + self.advantage("init/" + str(i), bad=self.rule.ambush and i in (M, "pair", R))), 0, i)
            )
        self.order.sort()

    def sync_room(self):
        r = self.enemy[R]
        if self.room.siege_hp < r.hp:
            self.damage(r, r.hp - self.room.siege_hp, "garrison", "piercing")
        self.room.siege_hp = r.hp

    def withdraw(self):
        # They leave the battle by the southern edge. Every turn costs
        # Disengage and up to 30 feet. Staying in reach is not yet safe.
        blocked = tuple(sorted(t for e in self.live() if e.awake for t in e.tiles))
        people = {t for p in self.party for t in p.tiles}
        for i, (name, cell) in enumerate(zip(COURT, self.guardsOutside, strict=True)):
            if cell is None:
                continue
            others = {p for j, p in enumerate(self.guardsOutside) if j != i and p}
            reserved = tuple(sorted(people | others))
            dest = (cell[0], -12)
            path = shortest(self.mode, cell, 1, dest, 1, 5, blocked, reserved, 0, 45, floor=self.floor)
            if not path:
                continue
            home = cell
            for j, p in enumerate(path[0]):
                if travel(self.mode, path[0][: j + 1], floor=self.floor)[0] > 30:
                    break
                if p not in reserved:
                    home = p
            self.guardsOutside[i] = home
            self.note("retreat", name, cell, home)
            if home[1] <= -7 and all(
                between(self.mode, home, 1, t.pos, t.size) > (10 if t.i in (*G, R) else 5)
                for t in self.live()
            ):
                self.station.retreat(name, out_of_reach=True)
                self.guardsOutside[i] = None
                self.withdrawals += 1
        self.civilians = [p for p in self.guardsOutside if p is not None]

    def guards(self, commander):
        if not commander and self.withdrawals < 3:
            self.withdraw()
        r = self.enemy[R]
        self.room.siege_hp = r.hp
        for j in (0,) if commander else (1, 2, 3, 4):
            if self.force == R or r.vanish is not None:
                # Fully isolated targets cannot be attacked, but allies
                # are never denied turns or death saves by that isolation.
                self.room.siege_hp = 0
                self.room.guard_turn(j)
                self.room.siege_hp = r.hp
            else:
                self.room.guard_turn(j)
                self.sync_room()

    def seek(self, p, dash=False):
        if p.busy or not p.awake:
            return
        if dash:
            p.move += p.pace
        # Walk toward an observed foe, an open gate or a known doorway.
        # No coordinate of a concealed enemy is passed to the controller.
        visible = self.order_targets(p)
        if visible:
            self.walk(p, self.route(p, visible[0], 5))
        elif self.force and self.enemy[self.force].hp and all(u.i == self.force for u in self.live()):
            holder = next((h for h in self.party if h.focus and h.focus[0] == "Wall of Force"), None)
            if holder is p:
                self.release(p)
        elif p.pos[1] <= 0:
            blocks = tuple(sorted(t for u in self.live() if u.awake for t in u.tiles))
            reserved = tuple(sorted(t for u in self.present() if u is not p for t in u.tiles))
            self.walk(
                p,
                shortest(
                    self.mode,
                    p.pos,
                    1,
                    (0, 2),
                    1,
                    5,
                    blocks,
                    reserved,
                    p.parity,
                    self.path_limit,
                    floor=self.floor,
                ),
            )
        else:
            # No visible target inside. Check the known door or the
            # direction of arrival of the reinforcements.
            target = (-4, 3) if self.roofAt else (3, 9)
            blocks = tuple(sorted(t for u in self.live() if u.awake for t in u.tiles))
            reserved = tuple(sorted(t for u in self.present() if u is not p for t in u.tiles))
            self.walk(
                p,
                shortest(
                    self.mode,
                    p.pos,
                    1,
                    target,
                    1,
                    5,
                    blocks,
                    reserved,
                    p.parity,
                    self.path_limit,
                    floor=self.floor,
                ),
            )

    def turn_start(self, p):
        p.reset()
        p.parity = 0
        p.advantage = False
        p.stun_used = False
        if p.sorcery and self.tick >= p.sorcery:
            p.sorcery = 0
        if p.focus and self.tick >= p.focus[3]:
            name, _, ids, _ = p.focus
            if name == "Banishment":
                for k in ids:
                    t = self.enemy[k]
                    if t.vanish == p.i and k in (M, *G, R, ROOF[0], DANCER):
                        t.active = False
                        self.record["banished"] += 1
            self.release(p)
        if p.card:
            for t in self.enemy.values():
                if t.grant == p.i:
                    t.grant = None
                if t.stun and t.stun[:2] == ("ki", p.i):
                    t.stun = None
                if t.slow == p.i:
                    t.slow = None
                if t.chill == p.i:
                    t.chill = None
        if p.studied and p.studied not in self.enemy:
            p.studied = None
        if p.pinned and self.dist(p, self.enemy[p.pinned]) > 5:
            p.pinned = None
        if p.card:
            for k in list(p.held):
                if self.dist(p, self.enemy[k]) > 10:
                    p.held.pop(k)
        if p.i in (M, ROOF[0]) and not p.ready and not p.arrival and self.roll("teleport/charge", 6) >= 5:
            p.ready = True
        speed = max(0, p.speed - 5 * p.hindered - 10 * (p.chill is not None))
        if (
            p.slow is not None
            or not p.card
            and any(h.focus and h.focus[0] == "Spirit Guardians" and self.sight(h, p, 15) for h in self.party)
        ):
            speed //= 2
        p.pace = 0 if p.busy else speed
        p.move = p.pace
        if p.can_move and p.life.prone and p.move >= speed // 2 and p.move:
            p.life.prone = False
            p.move -= speed // 2

    def turn_end(self, p):
        if not p.hp:
            return
        if not p.card:
            for h in self.party:
                self.pulse(h, p)
        if p.burn and p.hp:
            self.damage(p, p.burn, "acid", "acid")
            p.burn = 0
        if p.weakened and (
            self.tick >= p.weakened[1] or self.save(p, 3, p.weakened[0], "static-end", magic=True)
        ):
            p.weakened = None
        if p.stun:
            effect, _source, dc = p.stun
            if effect == "word" and self.save(p, 2, dc, "stun-end", magic=True, important=True):
                p.stun = None
            if effect == "Hold Monster" and self.save(p, 4, dc, "hold-end", magic=True):
                p.stun = None
        p.hindered = False
        if p.rage and p.rage <= self.tick:
            if p.bonus:
                p.bonus = False
                p.rage = self.tick + 1
            else:
                p.rage = 0

    def round_turn(self, uid):
        self.clock.claim(uid, self.tick)
        self.owner = uid
        for ally in self.party:
            if ally.stopped_by == uid:
                ally.stopped_by = None
        self.pulsed = set()
        for u in (*self.party, *self.enemy.values()):
            u.sneak = False
            u.spent = False
            if u.i in (M, ROOF[0]):
                u.react = True
        if uid in ("command", "guard"):
            self.guards(uid == "command")
            return
        p = self.party[uid] if isinstance(uid, int) else self.enemy[uid]
        arrived = p.in_transit
        if arrived and not self.arrivals(p):
            return
        if p.life.dead or not p.active or p.vanish is not None:
            if p.i == R and self.hallLive:
                self.room.turn += 1
            return
        self.turn_start(p)
        if arrived:
            teleport, sprint, p.move = p.arrival
            if teleport or p.i == "Garos" and p.rushed:
                p.bonus = False
            if teleport:
                p.ready = False
            self.entry_effects(p, 0)
            if sprint:
                self.turn_end(p)
                p.arrival = None
                return
        if p.card:
            self.unplayed.discard(uid)
            self.player_turn(p)
        elif p.awake and p.i != self.force:
            self.enemy_turn(p)
        elif p.i == R and self.hallLive:
            self.room.turn += 1
        if p.stun and p.can_move and self.rule.move_stunned and p.move:
            self.record["stunCanMove"] += 1
            if p.card:
                friends = [
                    h for h in self.party if h.awake and (h.aura or h.aid.heal is not None or h.stock["lay"])
                ]
                if friends and not any(self.dist(p, q) <= q.reach for q in self.live() if q.awake):
                    anchor = min(friends, key=lambda h: self.dist(p, h))
                    if self.walk(p, self.route(p, anchor, 5)):
                        self.record["stunWalk"] += 1
            elif p.i in (M, *G, ROOF[0], DANCER):
                q = self.target(p)
                reach = p.reach
                if q and self.dist(p, q) > reach:
                    self.walk(p, self.route(p, q, reach))
        self.turn_end(p)
        p.arrival = None

    def check_progress(self):
        for uid, q in self.enemy.items():
            if uid in self.station.active and (q.life.dead or not q.active and not q.in_transit):
                self.station.defeat(uid)
        if self.firstClear is None and set(HOSTILES["S1"]) <= self.station.defeated:
            self.firstClear = self.tick
        if self.firstHall is None and any(p.pos[1] > 0 for p in self.party):
            self.firstHall = self.tick
            self.clock.event("hall", self.tick)
        if not self.hallLive and (self.firstClear or self.firstHall):
            self.hallLive = True
        if self.station.roof_reason and self.roofAt is None:
            self.roofAt = self.tick
            self.release_roof()
        if self.roofAt and not self.pending and not self.station.active:
            self.finished = "cleared"

    def play(self):
        if self.rule.contact == "hall":
            for i, p in enumerate(self.party):
                p.pos = ((-1, 2), (0, 2), (-1, 1), (0, 1))[i]
            self.firstHall = self.start
        elif self.rule.approach == "front":
            for i, p in enumerate(self.party):
                p.pos = ((-2, -4), (-1, -4), (-2, -5), (-1, -5))[i]
        elif self.rule.approach == "west":
            for i, p in enumerate(self.party):
                p.pos = ((-6, -6), (-5, -5), (-6, -5), (-5, -6))[i]
        if self.rule.march:
            for p in self.party:
                p.pos = (p.pos[0], p.pos[1] - self.rule.march)
        self.audit()
        if self.clock.failed:
            self.finished = "deadline"
            return self.result()
        self.guardsOutside = list(self.civilians)
        self.station.intervene()
        if self.clock.intervention is None:
            self.clock.event("intervention", self.start)
        self.hallLive = self.rule.clock == "together" or self.clock.hall is not None
        self.prelude()
        self.rolls()
        for n in range(1, self.rule.max_rounds + 1):
            self.tick = self.start + n
            self.owner = "round"
            self.unplayed = set(range(len(self.party)))
            self.assigned.clear()
            if self.roofAt and self.tick > self.roofAt:
                self.enter()
            for _, _, who in self.order:
                for i in G if who == "pair" else (who,):
                    self.round_turn(i)
                    self.check_progress()
            self.note(
                "round-state",
                tuple(p.hp for p in self.party),
                tuple((uid, q.hp) for uid, q in self.enemy.items()),
                self.room.guards[0].hp,
            )
            if not self.onlookers and any(h.awake and self.sight(h, self.enemy[R]) for h in self.party):
                self.onlookers = True
            if n == 1:
                self.record["firstActions"] = self.record["turns"]
                self.record["firstLoss"] = sum(not u.hp for u in self.party)
            self.station.advance(1)
            self.audit()
            if not self.finished:
                if all(t.life.dead for t in self.party):
                    self.finished = "dead"
                elif not any(t.hp or t.life.dying for t in self.party):
                    self.finished = "incapacitated"
                elif self.room.guards[0].dead:
                    self.finished = "lost-commander"
            if self.finished:
                break
        if not self.finished:
            self.finished = "window"
        self.record["combatRounds"] = self.tick - self.start
        self.settle()
        return self.result()

    def result(self):
        for p in self.party:
            p.check()
        alive = sum(not p.life.dead for p in self.party)
        standing = sum(p.hp > 0 for p in self.party)
        heroes = sum(p.awake for p in self.party)
        self.note("end-state", self.finished, standing)
        return {
            "stop": self.finished,
            "turn": self.tick - self.start,
            **{
                k: self.record[k]
                for k in ("combatRounds", "post", "met", "stone", "allied", "walkToNor", "lockActions")
            },
            "court": int(self.firstClear is not None),
            "gate": int(self.firstDoor is not None),
            "withdrawn": self.withdrawals,
            "outAll": int(self.withdrawals == 3),
            "courtyardFoes": sum(not self.enemy[k].active or self.enemy[k].life.dead for k in (M, *G)),
            "remaining": sum(q.hp for q in self.enemy.values() if q.active),
            "yardDamage": sum(START_HP[k] - self.enemy[k].hp for k in (M, *G)),
            "roofKills": sum(k in self.station.defeated for k in ROOF),
            "hall": int(self.firstHall is not None),
            "roof": int(self.roofAt is not None),
            "clear": int(self.finished == "cleared"),
            "dead": len(self.party) - alive,
            "standing": standing,
            "ownUp": int(self.party[0].hp > 0),
            "otherUp": sum(h.hp > 0 for h in self.party[1:]),
            "heroSpent": len(self.party[0].used),
            "allUp": int(standing == len(self.party)),
            "doorRound": (self.firstDoor - self.start) if self.firstDoor else 0,
            "courtRound": (self.firstClear - self.start) if self.firstClear else 0,
            "livingZero": sum(not u.hp and not u.life.dead for u in self.party),
            "firstLoss": self.record["firstLoss"],
            "attempted": self.record["firstActions"],
            "allyHealing": sum(h.stood for h in self.party),
            "partyDamage": self.record["partyDamage"],
            "militiaDamage": self.record["militiaDamage"],
            "preSlots": self.record["preSlots"],
            "wardUsed": self.record["wardUsed"],
            "ready": heroes,
            "pending": sum(t.life.dying for t in self.party),
            "stable": sum(t.life.stable for t in self.party),
            "ownPending": int(self.party[0].life.dying),
            "ownStable": int(self.party[0].life.stable),
            "ownDeath": int(self.party[0].life.dead),
            "othersDeath": sum(t.life.dead for t in self.party[1:]),
            "slots": sum(len(p.used) for p in self.party),
            "damage": sum(START_HP[k] - q.hp for k, q in self.enemy.items()),
            "removed": len(self.station.defeated),
            "stunCanMove": self.record["stunCanMove"],
            "stunWalk": self.record["stunWalk"],
            "waitHours": self.record["waitHours"],
            "norUp": int(bool(self.soldiers[0].hp)),
            "norDead": int(self.soldiers[0].dead),
            "norDying": int(self.soldiers[0].dying),
            "effort": sum(p.life.maximum - p.hp for p in self.party),
            **{
                k: self.record[k]
                for k in (
                    "counter",
                    "stopped",
                    "raised",
                    "banished",
                    "divert",
                    "heroTarget",
                    "stunAttempt",
                    "turns",
                    "falls",
                )
            },
        }
