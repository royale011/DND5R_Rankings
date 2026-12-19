"""Observed consequences, separate reaction budgets and attack-by-attack harm."""

from .chain_catalog import require
from .fort_field import Field
from .fort_units import DANCER, ROOF, G, M, R


class Attacks(Field):
    def counter(self, source, key):
        if source.card:
            mage = self.enemy.get("Omina")
            if (
                not mage
                or not mage.awake
                or not mage.react
                or not mage.stock["magic"]
                or not self.sight(mage, source, 60)
            ):
                return False
            mage.debit("magic")
            mage.react = False
            if self.counter(mage, key + "/response"):
                return False
            return not self.save(source, 2, 14, key + "/interrupt", magic=True)
        visible = [
            h
            for h in self.party
            if h.awake and h.react and h.aid.counter is not None and self.sight(h, source, 60)
        ]
        if not visible:
            return False
        if source.i in G:
            self.cue += 1
            if self.rule.reaction == "hall" and self.enemy[R].hp:
                return False
            if self.rule.reaction == "wait" and self.cue == 1:
                return False
        for h in visible:
            price = h.aid.price
            if h.reserved and price == "slot":
                continue
            if price == "slot":
                if not h.pay("Counterspell", 3):
                    continue
            elif price == "leyline" and h.stock["leyline"]:
                h.debit("leyline")
            elif price == "fragments" and h.stock["fragments"] >= 2:
                h.debit("fragments", 2)
            else:
                continue
            h.react = False
            self.record["counter"] += 1
            self.notify(h, "cast")
            if self.save(source, 2, 13 + h.aid.counter, key + "/answer", magic=True):
                return False
            self.notify(h, "blocked", source)
            self.record["stopped"] += 1
            return True
        return False

    def cast(self, p, spell, rank, key, *, up=False):
        # A spell negated by Counterspell does not expend its slot.
        if not p.awake or spell not in p.available:
            return 0
        if rank and not p.slot(rank):
            return 0
        self.notify(p, "cast")
        p.reserved = bool(rank)
        stopped = self.counter(p, key)
        p.reserved = False
        if stopped:
            return -1
        return p.pay(spell, rank, up=up) if rank else 1

    def fright(self, p):
        return bool(p.card and p.level("Barbarian") >= 2 and p.rage)

    def attack(
        self,
        p,
        q,
        key,
        to_hit,
        number,
        die,
        flat,
        kind,
        *,
        melee=False,
        tool=None,
        crit=20,
        weak=False,
        vital=False,
        special=None,
        extra=False,
        edge=False,
    ):
        require(p.awake and q.hp > 0 and self.sight(p, q), "illegal attack")
        d = self.dist(p, q)
        defend = q.awake and q.dodge and not q.busy
        advantage = bool(
            edge
            or q.impaired
            or q.pinned is not None
            or q.life.prone
            and d <= 5
            or q.advantage
            or p.studied == q.i
            or p.i == "Garos"
            and p.hp * 2 <= p.life.maximum
        )
        if q.grant is not None:
            q.grant = None
            advantage = True
        adjacent = any(
            u.awake and self.dist(p, u) <= 5 and self.sight(u, p)
            for u in (self.live() if p.card else self.party)
        )
        if getattr(self, "techniques", False) and self.unhindered(p, tool):
            adjacent = weak = False
        bad = bool(
            weak
            or defend
            or p.life.prone
            or p.pinned is not None
            or q.life.prone
            and d > 5
            or any(k != q.i for k in p.held)
            or not melee
            and adjacent
            or p.miss
        )
        p.miss = None
        face = self.advantage(key + "/hit", advantage, bad)
        score = face + to_hit + (self.roll(key + "/bless", 4) if self.blessing(p) else 0)
        if p.weakened:
            score -= self.roll(key + "/static", 6)
        ac = q.ac + self.cover(p, q) + 5 * int(q.shield)
        hit = face >= crit or face != 1 and score >= ac
        if getattr(self, "techniques", False):
            before_defense = hit
            score = self.contest(p, q, key, tool, face, crit, score, hit)
            hit = face >= crit or face != 1 and score >= ac
        if hit and q.react and q.awake:
            if q.parry and melee:
                q.react = False
                ac += q.parry
            elif q.i == "Omina" and not q.shield and q.stock["magic"]:
                q.debit("magic")
                q.react = False
                if not self.counter(q, key + "/shield"):
                    q.shield = True
                    ac += 5
            elif q.card and not q.shield and "Shield" in q.available and q.slot(1):
                q.react = False
                if self.cast(q, "Shield", 1, key + "/shield") > 0:
                    ac += 5
                    q.shield = True
                    if face < crit and score < ac:
                        self.notify(q, "blocked")
            hit = face >= crit or face != 1 and score >= ac
        if getattr(self, "techniques", False):
            if before_defense and not hit and p.card:
                score = self.contest(p, q, key, tool, face, crit, score, False)
                hit = face != 1 and score >= ac
            self.resolved(p, q, key, tool, face, hit)
        p.studied = None
        if not hit:
            if p.level("Fighter") >= 13:
                p.studied = q.i
            return False
        double = face >= crit or bool(q.stun and q.stun[0] in ("Hold Monster", "wand", "dance") and d <= 5)
        n = 2 if double else 1
        dmg = max(0, self.total(key + "/dmg", number * n, die) + flat)
        rider = 0
        if special == "blade":
            rider += self.total(key + "/necrotic", 2 * n, 6)
        if special == "axe":
            rider += self.total(key + "/thunder", 3 * n, 6)
        if special == "stone":
            if q.life.prone:
                dmg += self.total(key + "/extra", 2 * n, 6)
            q.life.prone = True
        if p.card:
            if p.rage and melee:
                dmg += 3
            if p.focus and p.focus[0] in ("Hex", "Hunter's Mark") and q.i in p.focus[2]:
                rider += self.total(key + "/mark", n, 6)
            rogue = p.level("Rogue")
            if (
                rogue
                and tool
                and tool.name
                in (
                    "Dagger",
                    "Shortbow",
                    "Shortsword",
                    "Rapier",
                    "Longbow",
                    "Scimitar",
                    "Hand Crossbow",
                    "Light Crossbow",
                    "Pistol",
                    "Dart",
                )
                and not p.sneak
                and (not bad or advantage)
                and (
                    advantage
                    and not bad
                    or any(h is not p and h.awake and self.dist(h, q) <= 5 for h in self.party)
                )
            ):
                p.sneak = True
                dmg += self.total(key + "/sneak", n * ((rogue + 1) // 2), 6)
            if p.level("Paladin") >= 11 and tool and (melee or tool.name == "Javelin"):
                rider += self.total(key + "/radiant", n, 8)
            if melee and tool and p.bonus and not extra and "Divine Smite" in p.available:
                if p.stock["smite"]:
                    p.debit("smite")
                    rank = 1
                    self.notify(p, "cast")
                    if self.counter(p, key + "/smite"):
                        rank = -1
                else:
                    rank = self.cast(p, "Divine Smite", 1, key + "/smite", up=True)
                if rank:
                    p.bonus = False
                if rank > 0:
                    rider += self.total(
                        key + "/smite", n * (rank + 1 + int(q.i not in ("Garos", "Omina"))), 8
                    )
            if p.level("Monk") >= 5 and melee and not p.stun_used and p.stock["focus"]:
                p.stun_used = True
                p.debit("focus")
                if not self.save(q, 2, p.card.dc, key + "/ki"):
                    self.disable(q, ("ki", p.i, 0))
                    self.notify(p, "stopped", q)
                else:
                    q.grant = p.i
                    q.slow = p.i
        if getattr(self, "techniques", False):
            rider += self.on_hit(p, q, key, tool, double, dmg, rider)
            if (
                q.card
                and q.level("Monk") >= 13
                and q.react
                and q.awake
                and kind not in ("slashing", "bludgeoning", "piercing")
            ):
                dmg, rider = self.energy_guard(q, key, dmg, rider)
        if q.card and q.react and q.awake:
            original = dmg + rider
            if q.level("Rogue") >= 5:
                q.react = False
                dmg //= 2
                rider = original // 2 - dmg
            elif q.level("Monk") >= 3 and kind in ("slashing", "bludgeoning", "piercing"):
                q.react = False
                reduction = self.roll(key + "/deflect", 10) + q.card.stats[1] + q.level("Monk")
                rider = max(0, rider - max(0, reduction - dmg))
                dmg = max(0, dmg - reduction)
        if q.rage and kind in ("slashing", "bludgeoning", "piercing"):
            dmg //= 2
            kind = "mixed"
        if q.i in (*G, M, R, ROOF[0], DANCER) and kind in ("cold", "fire", "lightning"):
            dmg //= 2
            kind = "mixed"
        if self.damage(q, dmg + rider, key, kind, critical=double) > 0 and p.card:
            self.notify(p, "hurt", q)
        return True

    def weapon(self, h, q, tool, key, *, reaction=False):
        melee = tool.limit == 5
        dist = self.dist(h, q)
        if dist > tool.limit or not self.sight(h, q, tool.limit):
            return False
        if not melee:
            if not h.stock.get("ammo"):
                return False
            h.debit("ammo")
        if self.fright(h) and melee and not reaction:
            h.advantage = True
        return self.attack(
            h,
            q,
            key,
            tool.hit,
            tool.count,
            tool.faces,
            tool.flat,
            "slashing",
            tool=tool,
            melee=melee,
            weak=dist > tool.reach,
            crit=tool.crit,
            extra=reaction,
            edge=h.advantage and melee,
        )

    def opportunity(self, p, q):
        p.react = False
        key = f"oa/{p.i}/{q.i}"
        if p.card:
            self.weapon(p, q, p.card.close, key, reaction=True)
        elif p.i in (M, ROOF[0]):
            self.blade(p, q, key)
        elif p.i in G:
            self.claw(p, q, key)
        elif p.i == R:
            self.attack(p, q, key, 13, 4, 6, 7, "bludgeoning", melee=True, special="stone")
        elif p.i == "Omina":
            self.attack(p, q, key, 6, 3, 8, 3, "force", melee=True)
        else:
            self.attack(p, q, key, 7, 1, 12, 4, "slashing", melee=True, special="axe")

    def blade(self, p, q, key):
        return self.attack(p, q, key, 10, 1, 10, 5, "slashing", melee=True, special="blade")

    def claw(self, p, q, key):
        if self.attack(p, q, key, 9, 2, 10, 5, "slashing", melee=True):
            if q.size == 1 and sum(p.i in h.held for h in self.party) < 2:
                q.held[p.i] = 15
            return True
        return False
