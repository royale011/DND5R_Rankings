"""Decisions at initiative, on a roll and at the point of harm. No future dice or DC for players."""

from .chain_catalog import require
from .roles_loadout import MARK, is_pc, uses


class Defence:
    techniques = True
    save_actor = None

    def event(self, who, name, target=None, value=1):
        self.record["power", who.i, name] += 1
        self.note("power", who.i, name, None if target is None else target.i, value)

    def advantage(self, key, good=False, bad=False, faces=20):
        if key.startswith("init/") and key[5:].isdigit():
            p = self.party[int(key[5:])]
            if not is_pc(p) or not p.active:
                return super().advantage(key, good, bad, faces)
            if p.form == "Champion":
                self.event(p, "athlete")
                good = True
            if p.form == "Gloom Stalker":
                self.event(p, "ambusher")
            value = super().advantage(key, good, bad, faces)
            if p.stock["superiority"] and p.awake:
                p.debit("superiority")
                value += self.roll(key + "/ambush", 10)
                self.event(p, "ambush")
            if p.form == "Samurai" and not p.stock["spirit"]:
                p.stock["spirit"] = 1
                self.event(p, "tireless")
            return value
        # Preserve both dice. Reroll only one, even on a failed save.
        p = self.save_actor
        if p is None and self.frame and key == self.frame[2] + "/hit":
            p = self.frame[0]
        if not is_pc(p) or faces != 20:
            return super().advantage(key, good, bad, faces)
        good = bool(good or self.shouted(p))
        double = good != bool(bad)
        first = self.roll(key)
        other = self.roll(key + "/other") if double else first
        keep = max if good else min
        value = keep(first, other)
        # With advantage, keep the higher and reroll the lower die. With
        # disadvantage replace the lower and take the lower of the new pair.
        if p.heroic and value <= 7:
            p.heroic = False
            self.event(p, "heroic")
            fresh = self.roll(key + "/heroic")
            if self.save_actor is not None and double:
                self.pair = (max(first, other), fresh, good)
            return keep(max(first, other), fresh) if double else fresh
        if self.save_actor is not None:
            self.pair = (first, other, good) if double else None
        return value

    def save(self, p, stat, dc, key, *, magic=False, important=False, con=False):
        if con and is_pc(p) and p.level("Ranger") == 13 and p.focus and p.focus[0] == MARK:
            self.event(p, "unbroken")
            return True
        self.save_actor = p
        self.pair = None
        try:
            return super().save(p, stat, dc, key, magic=magic, important=important, con=con)
        finally:
            self.save_actor = None

    def rescue_save(self, p, key, face, mod, dc, important):
        if is_pc(p) and p.inspired and self.moment() < p.inspired[1]:
            giver = self.party[p.inspired[0]]
            p.inspired = None
            mod += self.roll(key + "/inspiration", 10)
            self.event(giver, "inspireSave", p)
            if face + mod >= dc:
                self.event(giver, "turnedSave", p)
                return True
        if uses(p, "Zealot") and p.rage and not p.fanatic:
            p.fanatic = True
            self.event(p, "fanatic")
            return self.retry(key + "/fanatic") + mod + 3 >= dc
        if not important:
            return False
        if p.stock["reroll"]:
            p.debit("reroll")
            self.event(p, "indomitable")
            return self.retry(key + "/indomitable") + p.level("Fighter") + mod >= dc
        for other in self.party:
            if other.awake and other.react and other.stock["flash"] and self.sight(other, p, 30):
                other.debit("flash")
                other.react = False
                self.event(other, "flash", p)
                return face + mod + other.aid.flash >= dc
        return False

    def retry(self, key):
        value = self.roll(key)
        if self.pair is None:
            return value
        left, right, good = self.pair
        return (max if good else min)(max(left, right), value)

    def unhindered(self, p, tool):
        return is_pc(p) and p.expert and tool and tool.name == "Longbow"

    def cover(self, a, b):
        if self.frame and self.frame[0] is a and self.frame[1] is b and self.unhindered(a, self.frame[3]):
            return 0
        return super().cover(a, b)

    def contest(self, p, q, key, tool, face, crit, score, hit):
        if not hit:
            if is_pc(p) and tool and p.stock["superiority"] and face >= 6:
                # A predeclared minimum face, no access to the opponent's AC.
                p.debit("superiority")
                self.event(p, "precision", q)
                score += self.roll(key + "/precision", 10)
            return score
        if face >= crit or p.card:
            return score
        if is_pc(q) and q.awake and q.react and q.inspired and self.moment() < q.inspired[1]:
            source = self.party[q.inspired[0]]
            if uses(source, "Valor"):
                q.inspired = None
                q.react = False
                self.event(source, "valor", q)
                return score - self.roll(key + "/valor", 10)
        for b in self.party[:4]:
            if uses(b, "Lore") and b.awake and b.react and b.stock["inspire"] and self.sight(b, p, 60):
                b.debit("inspire")
                b.react = False
                self.event(b, "cutting", q)
                return score - self.roll(key + "/cutting", 10)
        return score

    def resolved(self, p, q, key, tool, face, hit):
        if uses(q, "Hunter") and hit:
            self.protected.add((p.i, q.i))
        if is_pc(p) and p.level("Fighter") >= 13:
            studies = dict(p.study)
            if hit:
                studies.pop(q.i, None)
            else:
                studies[q.i] = self.turns[p.i] + 1
            p.study = tuple(studies.items())
        if is_pc(p) and hit and tool and p.form == "Champion" and face == 19:
            self.event(p, "critical19", q)

    def energy_guard(self, q, key, dmg, rider):
        q.react = False
        self.event(q, "energy")
        reduction = self.roll(key + "/deflect", 10) + q.card.stats[1] + q.level("Monk")
        return max(0, dmg - reduction), max(0, rider - max(0, reduction - dmg))

    def mitigate(self, p, amount, kind, source):
        if uses(p, "Psi Warrior") and kind == "psychic":
            self.event(p, "guardMind")
            amount //= 2
        for b in self.party[:4]:
            if (
                amount > 0
                and uses(b, "Psi Warrior")
                and b.react
                and b.awake
                and b.stock["psi"]
                and (p is b or self.sight(b, p, 30))
            ):
                b.react = False
                b.debit("psi")
                reduction = max(1, self.roll(source + "/protect", 10) + b.card.stats[3])
                self.event(b, "protect", p, min(amount, reduction))
                return max(0, amount - reduction)
        return amount

    def aid_one(self, p, q, *, commander=False):
        if (
            uses(p, "Mercy")
            and p.awake
            and p.main
            and p.stock["focus"]
            and (self.command_reach(p, 5) if commander else self.sight(p, q, 5))
        ):
            require(self.owner == p.i, "not their action")
            p.main = False
            p.debit("focus")
            self.event(p, "mercyHeal", None if commander else q)
            self.heal(p, q, self.roll("hands", 10) + p.card.stats[4], "hands")
            if not commander:
                self.lift(q)
            return True
        return super().aid_one(p, q, commander=commander)

    def lift(self, t):
        if t.stun and t.stun[0] in ("word", "ki", "dance", "Hold Monster", "wand"):
            t.stun = None
            self.event(self.party[self.owner], "mercyLift", t)

    def aid_allies(self, p):
        super().aid_allies(p)
        if not (uses(p, "Mercy") and p.main and p.awake and p.stock["focus"]):
            return
        for q in self.party:
            if (
                q.hp
                and q.stun
                and q.stun[0] in ("word", "ki", "dance", "Hold Monster", "wand")
                and self.sight(p, q, 5)
            ):
                self.aid_one(p, q)
                return
