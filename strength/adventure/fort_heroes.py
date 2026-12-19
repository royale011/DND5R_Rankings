"""Finite choices made before the next roll, using only currently visible combatants."""

from .fort_aid import Aid
from .fort_units import ROOF, M, R


class Heroes(Aid):
    def order_targets(self, p):
        enemies = [e for e in self.live() if e.i != self.force and self.sight(p, e)]

        def rank(e):
            return (
                not e.stun or e.stun[0] != "Hypnotic Pattern",
                e.hp * 2 <= e.life.maximum,
                e.i == "Omina",
                e.i == R and e.pos[1] > 0 and self.rule.goal == "rescue" and p.pos[1] > 0,
                self.dist(p, e) <= 5,
                e.i in (M, ROOF[0]),
                -self.dist(p, e),
            )

        return sorted(enemies, key=rank, reverse=True)

    def area(self, p, targets):
        if p.spent or not p.slot(2):
            return False
        for name, rank, radius, reach, faces, attribute, kind in (
            ("Synaptic Static", 5, 20, 120, 6, 3, "psychic"),
            ("Vitriolic Sphere", 4, 20, 150, 4, 1, "acid"),
            ("Fireball", 3, 20, 150, 6, 1, "fire"),
            ("Shatter", 2, 10, 60, 8, 2, "thunder"),
        ):
            if name not in p.available or not p.slot(rank):
                continue
            choice = self.aim(p, targets, radius, reach)
            if not choice:
                continue
            point, group = choice
            if len(group) < 2 and (
                name in ("Fireball", "Shatter")
                or "Disintegrate" in p.available
                and p.slot(6)
                or targets[0] not in group
            ):
                continue
            paid = self.cast(p, name, rank, "area")
            if paid < 1:
                return paid < 0
            count = {
                "Synaptic Static": 8,
                "Vitriolic Sphere": 10 + 2 * (paid - 4),
                "Shatter": paid + 1,
                "Fireball": paid + 5,
            }[name]
            base = self.total("area", count, faces)
            self.note("area", name, point, [q.i for q in group])
            for q in group:
                key = f"area/{q.i}"
                ok = self.save(q, attribute, p.card.dc + int(bool(p.sorcery)), key, magic=True)
                if not ok:
                    if kind == "psychic":
                        q.weakened = (p.card.dc + int(bool(p.sorcery)), self.tick + 10)
                    if kind == "acid":
                        q.burn = self.total(key + "/acid", 5, 4)
                if self.damage(q, base // 2 if ok else base, key, kind) > 0:
                    self.notify(p, "hurt", q)
            return True
        return False

    def offense(self, p, targets):
        if p.rage or not targets:
            return False
        e = targets[0]
        if p.level("Sorcerer") and not p.sorcery and p.bonus and p.stock["innate"]:
            p.bonus = False
            p.sorcery = self.tick + 10
            p.debit("innate")
        if not p.focus:
            gate = self.enemy.get(R)
            if (
                gate in targets
                and gate.awake
                and self.hallLive
                and self.onlookers
                and self.rule.goal == "rescue"
                and self.room.gate.blocked
                and self.rule.tactical
            ):
                for spell in ("Wall of Force", "Hypnotic Pattern", "Hold Monster"):
                    if self.protect(p, gate, spell):
                        return True
            if self.rule.goal == "divide" and len(targets) >= 2 and self.rule.tactical:
                for spell in ("Banishment", "Hypnotic Pattern", "Hold Monster", "Wall of Force"):
                    if self.protect(p, e, spell):
                        return True
            if (
                "Spirit Guardians" in p.available
                and p.slot(3)
                and any(self.dist(p, q) <= 15 for q in targets)
            ):
                paid = self.cast(p, "Spirit Guardians", 3, "radiant", up=True)
                if paid > 0:
                    self.set_focus(p, "Spirit Guardians", paid, [], 100)
                    self.entry_effects(p, 0)
                return True
        if self.area(p, targets):
            return True
        if "Disintegrate" in p.available and self.sight(p, e, 60) and p.slot(6):
            rank = self.cast(p, "Disintegrate", 6, "ray")
            if rank > 0 and not self.save(
                e, 1, p.card.dc + int(bool(p.sorcery)) - self.cover(p, e), "ray-save", magic=True
            ):
                self.damage(e, self.total("ray", 10 + (rank - 6) * 3, 6) + 40, "ray", "force")
                self.notify(p, "hurt", e)
            return True
        if e.i not in ("Omina",) and "Magic Missile" in p.available and p.slot(1) and self.sight(p, e, 120):
            rank = self.cast(p, "Magic Missile", 1, "missile", up=True)
            if rank > 0:
                self.damage(e, self.total("missile", rank + 2, 4) + rank + 2, "missile", "force")
                self.notify(p, "hurt", e)
            return True
        return False

    def spell_attack(self, p, e):
        name = p.card.trick
        if not name or p.rage:
            return False
        limit = 120 if name in ("Fire Bolt", "Eldritch Blast") else 60
        if not self.sight(p, e, limit):
            return False
        cast = self.cast(p, name, 0, "cantrip")
        if cast <= 0:
            return cast < 0
        dc = p.card.dc + int(bool(p.sorcery))
        q = p.card.stats
        if name in ("Sacred Flame", "Vicious Mockery"):
            radiant = name == "Sacred Flame"
            if not self.save(e, 1 if radiant else 4, dc, "cantrip/save", magic=True):
                amount = self.total("cantrip/amount", 3, 8 if radiant else 6)
                if radiant and p.level("Cleric") >= 7:
                    amount += q[4]
                if not radiant:
                    e.miss = True
                self.damage(e, amount, "cantrip", "radiant" if radiant else "psychic")
                self.notify(p, "hurt", e)
            return True
        if name == "Eldritch Blast":
            for i in range(3):
                if not e.hp:
                    targets = [t for t in self.order_targets(p) if self.sight(p, t, 120)]
                    if not targets:
                        break
                    e = targets[0]
                self.attack(p, e, f"beam/{i}", 5 + q[5], 1, 10, q[5] if p.card.agonizing else 0, "force")
            return True
        typ = {"Starry Wisp": "radiant", "Fire Bolt": "fire", "Ray of Frost": "cold"}[name]
        hit = self.attack(
            p,
            e,
            "cantrip",
            p.card.dc - 8,
            3,
            10 if typ == "fire" else 8,
            q[4] if typ == "radiant" and p.level("Druid") >= 7 else 0,
            typ,
            edge=bool(p.sorcery),
        )
        if hit and typ == "cold":
            e.chill = p.i
        return True

    def strike(self, p, key):
        options = self.order_targets(p)
        if not options:
            return False
        e = options[0]
        close = p.card.close
        far = p.card.far
        if self.dist(p, e) <= 5:
            self.weapon(p, e, close, key)
            return True
        if far and p.stock.get("ammo") and self.sight(p, e, far.limit):
            self.weapon(p, e, far, key)
            return True
        return False

    def offensive_turn(self, p):
        targets = self.order_targets(p)
        if not targets:
            return False
        e = targets[0]
        if self.offense(p, targets):
            return True
        if (
            p.card.trick
            and (p.card.attacks == 1 and p.level("Rogue") < 5 or p.card.agonizing)
            and self.spell_attack(p, e)
        ):
            return True
        if p.level("Barbarian") >= 1 and p.bonus and not p.rage and p.stock["rage"]:
            p.debit("rage")
            p.rage = self.tick + 1
            p.bonus = False
            self.release(p)
        if p.bonus and not p.focus and not p.rage:
            for name in ("Hunter's Mark", "Hex"):
                if name not in p.available or not self.sight(p, e, 90):
                    continue
                if name == "Hunter's Mark" and p.stock["marks"]:
                    p.debit("marks")
                    self.notify(p, "cast")
                    paid = -1 if self.counter(p, "mark") else 1
                else:
                    paid = self.cast(p, name, 1, "mark")
                if paid:
                    p.bonus = False
                    if paid > 0:
                        self.set_focus(p, name, paid, [e], 600)
                    break
        done = False
        for j in range(p.card.attacks):
            if self.strike(p, f"attack/{j}"):
                done = True
            else:
                break
        if done and p.stock["surge"] and self.order_targets(p):
            p.debit("surge")
            for j in range(p.card.attacks):
                if not self.strike(p, f"surge/{j}"):
                    break
        if (
            done
            and p.level("Monk") >= 5
            and p.bonus
            and any(self.dist(p, t) <= 5 for t in self.order_targets(p))
        ):
            p.bonus = False
            count = 1
            if p.stock["focus"]:
                p.debit("focus")
                count = 3 if p.level("Monk") >= 10 else 2
            for j in range(count):
                chosen = next((t for t in self.order_targets(p) if self.dist(p, t) <= 5), None)
                if chosen:
                    self.weapon(p, chosen, p.card.close, f"flurry/{j}")
        if p.rage and done:
            p.rage = self.tick + 1
        return done

    def player_turn(self, p):
        if not p.hp and not p.life.dead:
            if p.life.dying:
                p.life.death_save(self.roll("death"), self.aura(p))
            if p.hp:
                self.record["natural"] += 1
        if not p.awake:
            return
        self.record["turns"] += 1
        self.record["selfTurns" if p.i == 0 else "otherTurns"] += 1
        p.main = True
        self.aid_allies(p)
        if not p.awake:
            return
        if p.bonus and p.stock["wind"] and p.hp * 2 <= p.life.maximum:
            p.debit("wind")
            p.bonus = False
            p.life.heal(self.roll("wind", 10) + p.level("Fighter"))
        if not p.main:
            return
        options = self.order_targets(p)
        if p.busy and not options:
            return
        if options:
            first = options[0]
            caster = p.card.trick and p.card.attacks <= 1
            ranged = p.card.far and p.stock.get("ammo") and p.card.far.reach >= 60
            if caster and self.dist(p, first) > 60 and not p.busy:
                self.walk(p, self.route(p, first, 60))
            elif not ranged and not caster and self.dist(p, first) > 5 and not p.busy:
                self.walk(p, self.route(p, first, 5))
        elif self.live():
            self.seek(p)
        if not p.awake:
            return
        if not self.offensive_turn(p) and self.live() and not p.busy:
            self.seek(p, dash=True)
        if p.bonus and not p.rage:
            self.aid_allies_bonus(p)

    def aid_allies_bonus(self, p):
        p.main = False
        if any(not u.hp and not u.life.dead for u in self.party):
            self.aid_allies(p)
