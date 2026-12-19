"""Choice by witnessed harm, control or rescue. No access to scores or remaining spell slots."""

from .fort_heroes import Heroes
from .fort_map import ROCKS, between, cells, gap
from .fort_units import ROOF, G, M, R


class Hostiles(Heroes):
    def target(self, p, reach=500, *, focus=None, spell=False):
        options = []
        for q in self.party:
            if not q.hp or not self.sight(p, q, reach):
                continue
            d = self.dist(p, q)
            if spell and q.i in self.assigned:
                continue
            options.append(
                (
                    self.sign[p.i].rank(
                        q.i,
                        self.tick,
                        focus=q == focus,
                        gripped=bool(q.pinned) and not spell,
                        near=d <= 5,
                        clear=spell or not self.cover(p, q),
                        immediate=d <= 5 and q.awake and not spell,
                        distance=d,
                        position=q.pos,
                        policy=self.rule.threat,
                    ),
                    q,
                )
            )
        return max(options, key=lambda t: t[0])[1] if options else None

    def teleport(self, p, q):
        if not p.ready or self.dist(p, q) > 120:
            return False
        blocked = {x for other in self.present() if p != other for x in other.tiles}
        blocked.update(self.civilians)
        spots = []
        x, y = q.pos
        for a in range(x - 2, x + 2):
            for b in range(y - 2, y + 2):
                pos = (a, b)
                region = set(cells(pos, 2))
                if not region <= self.floor or not region.isdisjoint(blocked) or not region.isdisjoint(ROCKS):
                    continue
                if not self.sight_at(p.pos, 2, pos, 2, 120):
                    continue
                spots.append(
                    (
                        sum(between(self.mode, pos, 2, u.pos, 1) <= 5 for u in self.party if u.awake),
                        -gap(self.mode, pos, p.pos),
                        pos,
                    )
                )
        if not spots:
            return False
        p.pos = max(spots)[-1]
        p.ready = p.bonus = False
        self.free(p)
        self.note("teleport", p.pos)
        self.entry_effects(p, 0)
        return True

    def approach(self, p, seek):
        q = self.target(p)
        if not q:
            if not any(t.awake for t in self.party):
                return None
            # Walk toward the known entrance. No target is selected
            # from an unseen party position.
            from .fort_map import shortest

            blocks = tuple(sorted(t for h in self.party if h.awake for t in h.tiles))
            occupied = tuple(sorted(t for h in self.present() if h != p for t in h.tiles))
            self.walk(
                p,
                shortest(
                    self.mode,
                    p.pos,
                    p.size,
                    (0, -2 if p.pos[1] > 0 else 2),
                    1,
                    5,
                    blocks,
                    occupied,
                    limit=self.path_limit,
                    floor=self.floor,
                ),
            )
            q = self.target(p)
            if not q or not p.awake:
                return None
        if self.dist(p, q) > seek and not self.target(p, seek):
            route = self.route(p, q, seek)
            if (
                p.i in (M, ROOF[0])
                and (not route or route[1] > p.move)
                and self.sight(p, q)
                and self.teleport(p, q)
            ):
                pass
            else:
                self.walk(p, route)
        return self.target(p, seek) if p.awake else None

    def snake(self, p):
        q = self.approach(p, 5)
        if not q:
            if p.awake and (t := self.target(p)):
                p.move += p.pace
                self.walk(p, self.route(p, t, 5))
            return
        if not any(t.pinned == p.i for t in self.party) and (
            q.impaired or not self.save(q, 0, 17, "constrict", important=True)
        ):
            q.pinned = p.i
            self.damage(q, self.total("crush", 2, 10) + 4, "crush", "bludgeoning")
            self.note("restrain", q.i)
        for j in range(6):
            q = self.target(p, 5, focus=q)
            if not q:
                break
            self.blade(p, q, f"blade/{j}")

    def pincer(self, p):
        q = self.approach(p, 10)
        if not p.awake:
            return
        attacked = False
        for i in (0, 1):
            q = self.target(p, 10, focus=q)
            if not q:
                break
            attacked = True
            self.claw(p, q, f"pincer/{i}")
        # A visible ongoing effect can be answered instead of Pummel.
        for h in self.party:
            if not h.focus:
                continue
            name, rank, targets, _expiry = h.focus
            if name not in ("Hypnotic Pattern", "Hold Monster", "Spirit Guardians"):
                continue
            victim = (
                h
                if name == "Spirit Guardians"
                else next((self.enemy[k] for k in targets if self.enemy[k].hp and self.enemy[k].stun), None)
            )
            if not victim or not self.sight(p, victim, 120):
                continue
            if not self.counter(p, "dispel") and (rank <= 3 or self.roll("dispel/ability") + 4 >= 10 + rank):
                if victim is h:
                    self.release(h)
                else:
                    victim.stun = None
            return
        victim = self.target(p, 60, spell=True)
        if (
            victim
            and p.stock["stun"]
            and self.rule.foe_magic
            and (p.i == G[0] and self.rule.reserve_stuns >= 1 or p.i == G[1] and self.rule.reserve_stuns >= 2)
        ):
            p.debit("stun")
            self.assigned[victim.i] = p.i
            self.record["stunAttempt"] += 1
            self.record["heroTarget"] += int(victim.i == 0)
            self.note(
                "stun", victim.i, self.sign[p.i].impact.get(victim.i), self.sign[p.i].cast.get(victim.i)
            )
            if not self.counter(p, "power"):
                if victim.hp <= 150:
                    self.disable(victim, ("word", p.i, 16))
                else:
                    victim.stopped_by = p.i
            return
        if not attacked and not self.target(p, 10) and p.awake and (far := self.target(p)):
            p.move += p.pace
            self.walk(p, self.route(p, far, 10))
            return
        captive = next((h for h in self.party if h.hp and p.i in h.held and self.dist(p, h) <= 10), None)
        if captive:
            value = self.total("slam", 3, 6) + 5
            active = captive.awake and captive.aid.hand.evasion
            if self.save(captive, 1, 17 - self.cover(p, captive), "slam/save"):
                value = 0 if active else value // 2
            elif active:
                value //= 2
            self.damage(captive, value, "slam", "bludgeoning")

    def hostile_area(self, p, level, spell, targets, radius, amount, dc, stat, kind):
        choice = self.aim(p, targets, radius, 60 if p.i == R else 150)
        if not choice:
            return False
        point, group = choice
        self.note("hostile-area", spell, point, [t.i for t in group])
        if self.counter(p, spell):
            return True
        # A blast chosen against visible threats may still injure an
        # unconscious bystander. They were not used to pick its centre.
        from .fort_aid import footprint

        group = [
            t
            for t in self.party
            if not t.life.dead and point in footprint(self.mode, t.tiles, radius, "ball", self.floor)
        ]
        for t in group:
            value = amount
            evasion = t.aid.hand.evasion and t.awake and stat == 1
            if self.save(t, stat, dc, spell + "/" + str(t.i), magic=True):
                value = 0 if evasion else value // 2
            elif evasion:
                value //= 2
            self.damage(t, value, spell + "/" + str(t.i), kind)
        return True

    def route_to_threshold(self, p):
        from .fort_map import shortest

        foes = tuple(sorted(t for h in self.party if h.awake for t in h.tiles))
        allocated = tuple(sorted(t for h in self.present() if h != p for t in h.tiles))
        return shortest(
            self.mode,
            p.pos,
            p.size,
            (3, 9),
            1,
            5,
            foes,
            allocated,
            p.parity,
            self.path_limit,
            floor=self.floor,
        )

    def siege(self, p):
        if not self.hallLive:
            return
        # A real nearby opponent or a just-observed intervention can
        # interrupt the siege. The shape of the hidden room is never a cue.
        threat = self.target(p, 120)
        direct = threat and (
            self.dist(p, threat) <= 10
            or threat.pos[1] > 0
            or self.sign[p.i].impact.get(threat.i, (-10, ""))[0] >= self.tick - 1
            and self.rule.tactical
        )
        if direct:
            self.room.turn += 1
            self.record["divert"] += 1
            for v in (0, 1):
                t = self.target(p, 120, focus=threat)
                if t:
                    self.attack(
                        p,
                        t,
                        f"hammer/{v}",
                        13,
                        4,
                        6,
                        7,
                        "bludgeoning",
                        special="stone",
                        melee=self.dist(p, t) <= 10,
                    )
            self.hostile_area(
                p,
                6,
                "Shatter",
                [h for h in self.party if h.hp and self.sight(p, h)],
                10,
                self.total("thunder", 7, 8),
                19,
                2,
                "thunder",
            )
        elif self.room.gate.blocked or self.room.up():
            # The two panels meet at the threshold. Track the siege demon
            # on the main floor as far as its near face; it may not occupy
            # the wall or the party's space. No extra indoor movement grant.
            if not self.room.gate.blocked:
                dest = (1, 7)
                if p.pos != dest and not p.busy:
                    route = self.route_to_threshold(p)
                    self.walk(p, route)
                    if not p.awake:
                        return
            self.room.siege_hp = p.hp
            self.room.assault(lambda n: self.counter(p, "shatter"))
            if not self.room.gate.blocked and self.firstDoor is None:
                self.firstDoor = self.tick
            self.sync_room()
        elif threat:
            # A surviving invader turns back to the fight.
            self.note("known-enemy", threat.i)
            self.record["turnedBack"] += 1
            for v in (0, 1):
                t = self.target(p, 120, focus=threat)
                if t:
                    self.attack(
                        p,
                        t,
                        f"return/{v}",
                        13,
                        4,
                        6,
                        7,
                        "bludgeoning",
                        special="stone",
                        melee=self.dist(p, t) <= 10,
                    )
        else:
            self.room.turn += 1

    def knight(self, p):
        focus = self.approach(p, 5)
        if not p.awake:
            return
        for j in range(3):
            t = self.target(p, 120, focus=focus)
            if not t:
                break
            d = self.dist(p, t)
            if d <= 5:
                self.attack(p, t, f"axe/{j}", 7, 1, 12, 4, "slashing", melee=True, special="axe")
            elif p.stock["javelin"]:
                p.debit("javelin")
                if self.attack(p, t, f"spear/{j}", 7, 4, 6, 4, "piercing", weak=d > 30):
                    t.hindered = True

    def mage(self, p):
        targets = [t for t in self.party if t.hp and self.sight(p, t, 150)]
        if (
            p.stock["blast"]
            and targets
            and self.hostile_area(p, 4, "Fireball", targets, 20, self.total("fire", 9, 6), 14, 1, "fire")
        ):
            p.debit("blast")
            return
        for j in range(3):
            q = self.target(p, 120)
            if not q:
                break
            self.attack(p, q, f"arcane/{j}", 6, 3, 8, 3, "force", melee=self.dist(p, q) <= 5)

    def enemy_turn(self, p):
        if p.i in (M, ROOF[0]):
            self.snake(p)
        elif p.i in G:
            self.pincer(p)
        elif p.i == R:
            self.siege(p)
        elif p.i == "Omina":
            self.mage(p)
        else:
            self.knight(p)
