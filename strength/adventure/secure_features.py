"""Specific clauses for previously indistinguishable level 13 cards. Selection precedes the fight."""

from functools import lru_cache

from . import secure_station
from .chain_catalog import read, require
from .fort_cards import Tool
from .fort_units import DANCER, MONSTERS, R
from .roles_loadout import is_pc, uses

PACKAGES = {
    "Barbarian/Path of the Wild Heart/XPHB": "Wild Heart",
    "Barbarian/Path of the Storm Herald/XGE": "Storm Herald",
    "Barbarian/Path of the Beast/TCE": "Beast",
    "Monk/Warrior of the Elements/XPHB": "Elements",
    "Monk/Way of the Long Death/SCAG": "Long Death",
    "Monk/Way of the Kensei/XGE": "Kensei",
    "Monk/Way of the Sun Soul/XGE": "Sun Soul",
    "Rogue/Inquisitive/XGE": "Inquisitive",
    "Rogue/Mastermind/XGE": "Mastermind",
    "Rogue/Soulknife/XPHB": "Soulknife",
    "Paladin/Oath of Conquest/XGE": "Conquest",
}


def prepared(name, h):
    wanted = PACKAGES[name]
    require(h.training == ((name.split("/")[0], 13),) and h.school == wanted, "not this printing")
    return wanted


@lru_cache(None)
def deception(uid):
    k = "aud" if uid in (R, DANCER) else "xmm"
    src = read("bestiary/bestiary-" + k + ".json", "/monster/" + str(MONSTERS[uid]))
    return int(src.get("skill", {}).get("deception", (src["cha"] - 10) // 2))


def vanish_guard(p):
    if getattr(p, "parrying", False):
        p.ac -= 2
        p.parrying = False


class Powers:
    def rolls(self):
        self.distracted = {}
        self.facts = {}
        for p in self.party[:4]:
            p.pattern = None
            p.vex = {}
            if not hasattr(p, "attuned"):
                p.attuned = 0
                p.stock["soul"] = 10 if uses(p, "Soulknife") else 0
                if uses(p, "Conquest"):
                    p.stock["channel"] = 3
            vanish_guard(p)
        super().rolls()

    def attach(self, game, departure, order, flight):
        super().attach(game, departure, order, flight)
        # The cleric already paid Prayer of Healing if the per-actor right
        # changed in assembly. All active participants were actual targets.
        rested = any(
            p.active and old.divine > p.divine for p, old in zip(self.party[:4], game.team, strict=True)
        )
        for p in self.party[:4]:
            vanish_guard(p)
            if rested and p.active:
                for label, name, maximum in (("Soulknife", "soul", 10), ("Conquest", "channel", 3)):
                    if uses(p, label) and p.stock[name] < maximum:
                        p.stock[name] += 1
                        self.event(p, "shortRest")

    def turn_start(self, p):
        vanish_guard(p)
        self.distracted = {u: v for u, v in self.distracted.items() if v.i != p.i}
        super().turn_start(p)
        if (
            uses(p, "Elements")
            and p.awake
            and not self.finished
            and p.stock["focus"]
            and self.moment() >= p.attuned
        ):
            p.debit("focus")
            p.attuned = self.moment() + 100
            self.event(p, "attune")

    def disable(self, p, condition):
        super().disable(p, condition)
        vanish_guard(p)
        if uses(p, "Elements"):
            p.attuned = 0

    def rage_start(self, p):
        fresh = p.rage and self.raging.get(p.i) != p.stock["rage"]
        super().rage_start(p)
        if fresh and uses(p, "Storm Herald"):
            self.tundra(p)

    def tundra(self, p):
        self.event(p, "tundra")
        for t in self.party:
            if self.sight(p, t, 10) and t.temp < 4:
                t.temp = 4
                t.root_owner = None
                self.event(p, "buffer", t)

    def player_turn(self, p):
        super().player_turn(p)
        if not p.awake or not p.bonus or self.finished:
            return
        if (
            uses(p, "Storm Herald")
            and p.rage
            and any(t.temp < 4 and self.sight(p, t, 10) for t in self.party)
        ):
            p.bonus = False
            self.tundra(p)
            return
        if uses(p, "Mastermind"):
            t = next((q for q in self.order_targets(p) if self.sight(p, q, 30)), None)
            if t and any(q is not p and q.awake for q in self.party):
                p.bonus = False
                self.distracted[t.i] = p
                self.event(p, "help", t)

    def elements(self, p):
        return uses(p, "Elements") and p.attuned > self.moment() and p.awake

    def route(self, p, q, reach, avoid=False):
        if self.elements(p) and not q.card and reach == 5:
            reach = 15
        return super().route(p, q, reach, avoid)

    def pick(self, p, feet):
        return next((e for e in self.order_targets(p) if self.sight(p, e, feet)), None)

    def palm(self, p, q, key):
        tool = p.card.close
        require(tool.name == "Unarmed" and self.sight(p, q, 15) and self.elements(p), "reach")
        self.event(p, "elementStrike", q, self.dist(p, q))
        self.attack(p, q, key, tool.hit, 1, 10, tool.flat, "thunder", melee=True, tool=tool)

    def bolt(self, p, q, key):
        require(self.sight(p, q, 30), "sun range")
        self.event(p, "ray", q)
        self.attack(p, q, key, p.card.stats[1] + 5, 1, 10, p.card.stats[1], "radiant")

    def psychic(self, p, q, key, reaction=False):
        # The Soulknife plan keeps both hands empty. No item, ammunition
        # or third thrown attack is created when the blade vanishes.
        d = self.dist(p, q)
        require(d <= (5 if reaction else 120), "blade range")
        die = 4 if key == "secondBlade" else 6
        tool = Tool("Psychic Blade", 5 + p.card.stats[1], p.card.stats[1], 1, die, 60, 120)
        self.event(p, "blade", q, die)
        self.attack(
            p,
            q,
            key,
            tool.hit,
            1,
            die,
            tool.flat,
            "psychic",
            melee=d <= 5,
            weak=d > 60,
            tool=tool,
            extra=reaction,
        )

    def opportunity(self, p, q):
        if uses(p, "Soulknife"):
            p.react = False
            return self.psychic(p, q, "psychicOA", True)
        return super().opportunity(p, q)

    def read_foe(self, p, q):
        if p.pattern and p.pattern[0] == q.i and p.pattern[1] > self.tick:
            return
        if not (p.bonus and q.awake and p.pos != self.starts.get(p.i) and self.sight(p, q)):
            return
        p.bonus = False
        sense = p.aid.hand.entry.seat.actor["Insight"]
        score = max(sense.floor, self.roll("insight")) + sense.modifier
        if score > self.roll("deceive/" + q.i) + deception(q.i):
            p.pattern = q.i, self.tick + 10
            self.event(p, "read", q)
        self.event(p, "insight", q)

    def strike(self, p, key):
        if uses(p, "Soulknife") and (q := self.pick(p, 120)):
            self.psychic(p, q, key)
            self.once.add(("blade", p.i))
            return True
        if uses(p, "Mastermind") or uses(p, "Inquisitive"):
            q = self.pick(p, p.card.far.limit if p.stock["ammo"] else 5)
            if q and uses(p, "Inquisitive"):
                self.read_foe(p, q)
        if self.elements(p) and (q := self.pick(p, 15)):
            self.palm(p, q, key)
            self.once.add(("element", p.i))
            return True
        if uses(p, "Sun Soul") and (q := self.pick(p, 30)) and self.dist(p, q) > 5 and not self.pick(p, 5):
            self.bolt(p, q, key)
            self.once.add(("sun", p.i))
            return True
        if uses(p, "Beast") and p.rage and key == "attack/0" and (q := self.pick(p, 5)):
            # One empty hand. Keep the other on the greataxe until the
            # second normal attack. The extra claw need not hit first.
            tool = Tool("Claw", 5 + p.card.stats[0], p.card.stats[0], 1, 6, 5, 5)
            self.weapon(p, q, tool, key)
            if p.awake and p.rage and (target := self.pick(p, 5)):
                self.weapon(p, target, tool, "claw")
                self.event(p, "claw", target)
            return True
        return super().strike(p, key)

    def offensive_turn(self, p):
        done = super().offensive_turn(p)
        if p.awake and p.bonus:
            if ("blade", p.i) in self.once and (target := self.pick(p, 120)):
                p.bonus = False
                self.psychic(p, target, "secondBlade")
            elif ("element", p.i) in self.once and self.elements(p) and self.pick(p, 15):
                p.bonus = False
                n = 1
                if p.stock["focus"]:
                    p.debit("focus")
                    n = 3
                for j in range(n):
                    target = self.pick(p, 15)
                    if not target:
                        break
                    self.palm(p, target, f"flurry/{j}")
            elif ("sun", p.i) in self.once and p.stock["focus"] and self.pick(p, 30):
                p.debit("focus")
                p.bonus = False
                for j in range(2):
                    target = self.pick(p, 30)
                    if not target:
                        break
                    self.bolt(p, target, f"sun/{j}")
        return done

    def attack(self, p, q, key, *args, **kw):
        tool = kw.get("tool")
        if p.card:
            helper = self.distracted.get(q.i)
            if helper and helper is not p:
                self.distracted.pop(q.i)
                self.event(helper, "assisted", p)
                kw["edge"] = True
            for ally in self.party[:4]:
                if (
                    ally is not p
                    and uses(ally, "Wild Heart")
                    and ally.rage
                    and ally.awake
                    and self.sight(ally, q, 5)
                ):
                    kw["edge"] = True
                    self.event(ally, "wolf", p)
                    break
        if is_pc(p):
            if p.vex.pop(q.i, -1) >= self.turns[p.i]:
                kw["edge"] = True
                self.event(p, "vex", q)
            if (
                p.form == "Kensei"
                and tool
                and tool.name == "Unarmed"
                and key.startswith("attack/")
                and p.stock.get("ammo")
                and not getattr(p, "parrying", False)
            ):
                p.parrying = True
                p.ac += 2
                self.event(p, "agile", q)
            if tool and tool.name == "Psychic Blade":
                p.homing = False
        before = q.hp
        hit = super().attack(p, q, key, *args, **kw)
        if uses(p, "Soulknife") and tool and tool.name == "Psychic Blade" and hit and q.hp < before and q.hp:
            p.vex[q.i] = self.turns[p.i] + 1
        if uses(p, "Long Death") and before and not q.hp and self.dist(p, q) <= 5 and p.hp:
            p.temp = max(p.temp, p.card.stats[4] + 13)
            self.event(p, "touchDeath", q)
        return hit

    def advantage(self, key, good=False, bad=False, faces=20):
        if self.frame and key == self.frame[2] + "/hit":
            p = self.frame[0]
            self.facts[p.i, key] = (bool(good), bool(bad))
        return super().advantage(key, good, bad, faces)

    def contest(self, p, q, key, tool, face, crit, score, hit):
        # The choice uses only the d20, never the target number or the
        # announced outcome. Pay even when the attack would have hit.
        if (
            uses(p, "Conquest")
            and 4 <= face <= 10
            and p.stock["channel"]
            and (p.i, key, "guided") not in self.once
        ):
            self.once.add((p.i, key, "guided"))
            p.debit("channel")
            self.event(p, "guided", q)
            score += 10
        if (
            uses(p, "Soulknife")
            and tool
            and tool.name == "Psychic Blade"
            and not hit
            and face != 1
            and p.stock["soul"]
        ):
            p.homing = True
            self.event(p, "homing", q)
            score += self.roll(key + "/homing", 10)
        return super().contest(p, q, key, tool, face, crit, score, hit)

    def resolved(self, p, q, key, tool, face, hit):
        if hit and uses(p, "Soulknife") and tool and tool.name == "Psychic Blade" and p.homing:
            p.debit("soul")
            self.event(p, "spentPsi", q)
        super().resolved(p, q, key, tool, face, hit)

    def on_hit(self, p, q, key, tool, double, dmg, rider):
        extra = super().on_hit(p, q, key, tool, double, dmg, rider)
        if not is_pc(p) or not tool:
            return extra
        if (
            p.form == "Kensei"
            and p.stock["focus"]
            and tool.name == "Dagger"
            and self.owner == p.i
            and ("deft", p.i) not in self.once
        ):
            self.once.add(("deft", p.i))
            p.debit("focus")
            extra += self.total(key + "/deft", 2 if double else 1, 10)
            self.event(p, "deft", q)
        if p.form in ("Soulknife", "Inquisitive") and not p.sneak:
            # The legacy weapon list excludes the manifested finesse
            # blade. Use the actual advantage pair after cancellation.
            up, down = self.facts[p.i, key + "/hit"]
            flank = any(h is not p and h.awake and self.dist(h, q) <= 5 for h in self.party)
            read_target = p.pattern and p.pattern[0] == q.i and p.pattern[1] > self.tick
            usual = tool.name == "Psychic Blade" and ((up and not down) or flank)
            if (usual or read_target) and not (down and not up):
                p.sneak = True
                extra += self.total(key + "/sneak", 14 if double else 7, 6)
                self.event(p, "newSneak", q)
        return extra

    def damage(self, p, amount, source, kind, *, critical=False, packet=None):
        # This seat has no Rage, Ward or separate incoming mitigation in
        # this L13 comparison. Replacing a reduction to zero costs Focus.
        if (
            uses(p, "Long Death")
            and p.hp
            and p.stock["focus"]
            and not p.death_ward
            and not p.stock["nine"]
            and amount >= p.hp + p.temp
        ):
            require(
                not p.focus and not any(uses(q, "Psi Warrior") for q in self.party), "unpriced prevention"
            )
            p.debit("focus")
            amount = p.temp + p.hp - 1
            self.event(p, "mastery")
        value = super().damage(p, amount, source, kind, critical=critical, packet=packet)
        if not p.hp:
            vanish_guard(p)
            if uses(p, "Elements"):
                p.attuned = 0
        return value


class Trail(Powers, secure_station.actors()[0]):
    pass


class Keep(Powers, secure_station.actors()[1]):
    pass
