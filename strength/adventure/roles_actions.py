"""Trigger actual choices on the original positions and turns, including the reserve's companions."""

from collections import Counter

from . import relay_traits as traits
from .roles_defence import Defence
from .roles_loadout import MARK, is_pc, uses


class Actions(Defence, traits.Tactics):
    def moment(self):
        return self.tick - self.start + self.committed.elapsed if hasattr(self, "committed") else self.tick

    def rolls(self):
        self.turns = Counter()
        self.shouts = {}
        self.once = set()
        self.protected = set()
        self.raging = {}
        for p in self.party[:4]:
            p.study = ()
            p.challenged = None
        super().rolls()

    def round_turn(self, uid):
        self.once.clear()
        self.protected.clear()
        self.shouts.pop(uid, None)
        for p in self.party[:4]:
            p.stun_used = False
        super().round_turn(uid)

    def turn_start(self, p):
        if uses(p, "Gloom Stalker") and not self.turns[p.i]:
            p.speed += 10
            super().turn_start(p)
            p.speed -= 10
        else:
            super().turn_start(p)
        self.turns[p.i] += 1
        if not is_pc(p):
            return
        if self.finished:
            return
        if p.form == "Champion" and not p.heroic:
            p.heroic = True
            self.event(p, "warrior")
        if p.form == "World Tree" and p.awake and p.rage:
            friends = [q for q in self.party if p is not q and q.hp and self.sight(p, q, 10)]
            if friends:
                q = min(friends, key=lambda v: (v.temp, 2 * v.hp > v.life.maximum, self.dist(p, v), v.i))
                value = self.total("tree/" + str(q.i), 3, 6)
                self.event(p, "lifeForce", q, value)
                if value > q.temp:
                    q.root_owner = p.i
                    q.temp = value

    def shouted(self, p):
        return any(p.i in group for group in self.shouts.values())

    def rage_start(self, p):
        n = p.stock["rage"]
        if p.rage and self.raging.get(p.i) != n:
            p.fanatic = False
            self.raging[p.i] = n
            if p.form == "World Tree":
                if p.temp < 13:
                    p.temp = 13
                    p.root_owner = None
                self.event(p, "surgeTemp")

    def clear_roots(self, p):
        if uses(p, "World Tree") and not p.rage:
            for q in self.party:
                if getattr(q, "root_owner", None) == p.i:
                    q.temp = 0
                    q.root_owner = None

    def disable(self, p, condition):
        super().disable(p, condition)
        self.clear_roots(p)

    def turn_end(self, p):
        super().turn_end(p)
        self.clear_roots(p)

    def offensive_turn(self, p):
        # A mark only moves after the old target actually fell. Each move
        # spends the BA; it never creates a new slot or resets the timer.
        if is_pc(p) and p.bonus and p.focus and p.focus[0] == MARK:
            name, rank, targets, end = p.focus
            if (
                not targets
                or not self.enemy[targets[0]].hp
                and self.sight_at(p.pos, p.size, self.enemy[targets[0]].pos, self.enemy[targets[0]].size, 500)
            ):
                t = next((e for e in self.order_targets(p) if self.sight(p, e, 90)), None)
                if t and self.tick < end:
                    p.bonus = False
                    p.focus = (name, rank, (t.i,), end)
                    self.event(p, "retarget", t)
        result = super().offensive_turn(p)
        if is_pc(p) and p.rage:
            self.rage_start(p)
        return result

    def inspire(self, p):
        if not p.stock["inspire"]:
            return
        choices = [
            q
            for q in self.party[:4]
            if q is not p
            and q.awake
            and self.sight(q, p, 60)
            and (not q.inspired or self.moment() >= q.inspired[1])
        ]
        if not choices:
            return
        # Maintain concentration first, then assist exposed allies. No
        # access to future saving throws, their DC, or initiative values.
        t = min(choices, key=lambda q: (not q.focus, not q.hp * 2 <= q.life.maximum, self.dist(p, q), q.i))
        p.bonus = False
        p.debit("inspire")
        t.inspired = (p.i, self.moment() + 600)
        self.event(p, "inspire", t)

    def player_turn(self, p):
        if uses(p, "Open Hand") and p.awake and p.bonus and p.stock["whole"] and p.hp * 2 <= p.life.maximum:
            p.bonus = False
            p.debit("whole")
            self.heal(p, p, self.roll("whole", 10) + p.card.stats[4], "whole")
            self.event(p, "whole", p)
        super().player_turn(p)
        if not (is_pc(p) and p.awake and p.bonus):
            return
        if p.stock["inspire"]:
            self.inspire(p)
        elif p.form == "Zealot":
            if p.hp * 2 <= p.life.maximum and p.stock["zeal"]:
                p.bonus = False
                n = min(p.stock["zeal"], max(1, (p.life.maximum - p.hp) // 7))
                p.debit("zeal", n)
                self.heal(p, p, self.total("zeal", n, 12), "zeal")
                self.event(p, "zeal", p, n)
            elif p.stock["cry"]:
                group = {h.i for h in self.party if h is not p and h.awake and self.sight(p, h, 60)}
                if group:
                    p.debit("cry")
                    p.bonus = False
                    self.shouts[p.i] = group
                    self.event(p, "cry")

    def strike(self, p, key):
        if not is_pc(p):
            return super().strike(p, key)
        if p.rage:
            self.rage_start(p)
        if p.expert and p.stock["ammo"]:
            q = next((t for t in self.order_targets(p) if self.sight(p, t, p.card.far.limit)), None)
            if q:
                self.weapon(p, q, p.card.far, key)
                return True
        return super().strike(p, key)

    def before_weapon(self, p, q, key, tool):
        if self.owner != p.i or not key.startswith(("attack/", "surge/")):
            return
        if p.form == "Samurai" and p.bonus and p.stock["spirit"]:
            p.bonus = False
            p.debit("spirit")
            if p.temp < 10:
                p.temp = 10
                p.root_owner = None
            self.once.add(("spirit", p.i))
            self.event(p, "spirit")
        if key != "attack/0":
            return
        if p.form == "Vengeance" and p.stock["channel"] and self.sight(p, q, 30):
            if p.challenged and p.challenged[1] > self.tick:
                return
            p.debit("channel")
            p.challenged = (q.i, self.tick + 10)
            self.event(p, "vow", q)
        if p.form == "Devotion" and tool.limit == 5 and p.stock["channel"]:
            if p.weapon_light and p.weapon_light[1] > self.moment():
                return
            p.debit("channel")
            p.weapon_light = (tool.name, self.moment() + 100)
            self.event(p, "sacred", q)

    def attack(self, p, q, key, to_hit, number, die, flat, kind, **kw):
        tool = kw.get("tool")
        if (p.i, q.i) in self.protected:
            kw["weak"] = True
            self.event(q, "multi", p)
        if is_pc(p):
            if self.shouted(p):
                kw["edge"] = True
            if p.level("Fighter") >= 13:
                p.studied = q.i if dict(p.study).get(q.i, -1) >= self.turns[p.i] else None
            if tool:
                self.before_weapon(p, q, key, tool)
                if tool.name == "Longbow" and p.archery:
                    to_hit += 2
                    self.event(p, "archery", q)
                if p.form == "Champion":
                    kw["crit"] = 19
                if ("spirit", p.i) in self.once:
                    kw["edge"] = True
                if p.weapon_light and p.weapon_light[0] == tool.name and p.weapon_light[1] > self.moment():
                    to_hit += max(1, p.card.stats[5])
                    self.event(p, "lit", q)
                if (
                    p.expert
                    and tool.name == "Longbow"
                    and self.owner == p.i
                    and key.startswith(("attack/", "surge/"))
                ):
                    flat += 5
                if p.challenged and p.challenged[0] == q.i and p.challenged[1] > self.tick:
                    kw["edge"] = True
                    self.event(p, "vowed", q)
        hp = q.hp
        aim = self.record["aim"]
        sneak = p.sneak
        hit = super().attack(p, q, key, to_hit, number, die, flat, kind, **kw)
        if is_pc(p) and tool:
            if self.record["aim"] != aim:
                self.event(p, "aim", q)
            if not sneak and p.sneak:
                self.event(p, "sneak", q)
                if p.probe == "assassinate" and self.tick == self.start + 1:
                    self.event(p, "assassinate", q)
            if p.rage and tool.name == "Handaxe" and hit:
                self.event(p, "axe", q)
            if p.probe == "both":
                if key.startswith("retaliate/"):
                    self.event(p, "retaliate", q)
                if hit and self.owner == p.i and p.advantage and p.rage and ("frenzy", p.i) not in self.once:
                    self.once.add(("frenzy", p.i))
                    self.event(p, "frenzy", q)
        if not (is_pc(p) and hit and tool):
            return hit
        if (
            p.expert
            and tool.name == "Longbow"
            and self.owner == p.i
            and key.startswith(("attack/", "surge/"))
        ):
            self.event(p, "heavy", q)
        if (
            uses(p, "Psi Warrior")
            and q.hp
            and hp > q.hp
            and self.owner == p.i
            and p.stock["psi"]
            and ("psi", p.i) not in self.once
            and self.sight(p, q, 30)
        ):
            self.once.add(("psi", p.i))
            p.debit("psi")
            self.event(p, "psiStrike", q)
            self.damage(q, max(0, self.roll(key + "/psi", 10) + p.card.stats[3]), key + "/psi", "force")
        if ("swift", p.i, key) in self.once:
            alt = next(
                (
                    e
                    for e in self.order_targets(p)
                    if e is not q and self.dist(q, e) <= 5 and self.sight(p, e, tool.limit)
                ),
                None,
            )
            if alt and (tool.limit == 5 or p.stock["ammo"]):
                self.event(p, "swift", alt)
                self.weapon(p, alt, tool, key + "/swift")
        if not q.hp and p.challenged and p.challenged[0] == q.i and p.challenged[1] > self.tick:
            t = next((e for e in self.order_targets(p) if self.sight(p, e, 30)), None)
            if t:
                p.challenged = (t.i, p.challenged[1])
                self.event(p, "transfer", t)
        return hit

    def on_hit(self, p, q, key, tool, double, dmg, rider):
        if not is_pc(p) or not tool:
            return 0
        n = 2 if double else 1
        mine = self.owner == p.i
        amount = 0
        if (p.form == "Hunter" or p.expert) and q.hp < q.life.maximum and ("slay", p.i) not in self.once:
            self.once.add(("slay", p.i))
            amount += self.total(key + "/slay", n, 8)
            self.event(p, "slay", q)
        if p.form == "Zealot" and mine and p.rage and ("fury", p.i) not in self.once:
            self.once.add(("fury", p.i))
            amount += 6 + self.total(key + "/fury", n, 6)
            self.event(p, "fury", q)
        if p.stock["dread"] and ("dread", p.i) not in self.once:
            self.once.add(("dread", p.i))
            self.once.add(("swift", p.i, key))
            p.debit("dread")
            amount += self.total(key + "/dread", 2 * n, 8)
            self.event(p, "dread", q)
        if (
            p.form == "Mercy"
            and tool.name == "Unarmed"
            and dmg + rider
            and p.stock["focus"] > 1
            and ("harm", p.i) not in self.once
        ):
            self.once.add(("harm", p.i))
            p.debit("focus")
            self.event(p, "harm", q)
            amount += self.total(key + "/harm", n, 10) + p.card.stats[4]
        return amount

    def damage(self, p, amount, source, kind, *, critical=False, packet=None):
        if amount > 0 and p.card:
            amount = self.mitigate(p, amount, kind, source)
        lost = super().damage(p, amount, source, kind, critical=critical, packet=packet)
        if uses(p, "Devotion") and not p.hp:
            p.weapon_light = None
        self.clear_roots(p)
        if not p.card and self.frame and self.frame[1] is p and self.frame[2] == source:
            h = self.frame[0]
            if p.hp and uses(h, "Swarmkeeper") and self.owner == h.i and ("swarm", h.i) not in self.once:
                self.once.add(("swarm", h.i))
                self.event(h, "swarm", p)
                self.damage(p, self.roll(source + "/swarm", 8), source + "/swarm", "piercing")
        return lost


class Road(Actions, traits.Rescue):
    pass


class Fort(Actions, traits.Station):
    def attach(self, game, departure, order, flight):
        super().attach(game, departure, order, flight)
        for p in self.party:
            if getattr(p, "root_owner", None) is not None:
                p.temp = 0
                p.root_owner = None
        for p, prior in zip(self.party[:4], game.team, strict=True):
            if not (is_pc(p) and p.active and prior.focus and prior.focus[0] == MARK):
                continue
            name, rank, targets, end = prior.focus
            remaining = end - self.committed.elapsed
            if remaining > 0 and all(not game.enemy[t].hp for t in targets):
                p.focus = (name, rank, (), self.start + remaining)
                self.event(p, "carryMark")

    def after_battle(self):
        # The last combat round has already finished in initiative order.
        # Start the next one without replaying a turn, moving a die between
        # actors or granting off-site characters rescue actions.
        from .chain_catalog import require

        order = [uid for _, _, uid in self.order if type(uid) is int or uid in ("command", "guard")]
        require(
            len(set(order)) == len(order) and {"command", "guard"} <= set(order), "missing rescue initiative"
        )
        for turn in range(1, 13):
            self.tick += 1
            self.unplayed = {i for i in order if type(i) is int and self.party[i].active}
            for uid in order:
                self.owner = uid
                self.shouts.pop(uid, None)
                if uid in ("command", "guard"):
                    for i in (0,) if uid == "command" else range(1, len(self.soldiers)):
                        t = self.soldiers[i]
                        if t.dying:
                            t.death_save(self.roll(f"guard/{i}"))
                    continue
                self.unplayed.discard(uid)
                p = self.party[uid]
                if not p.active or p.life.dead:
                    continue
                for h in self.party:
                    h.spent = False
                self.turn_start(p)
                if p.life.dying:
                    p.life.death_save(self.roll(f"return/{p.i}"), self.aura(p))
                if p.awake:
                    p.main = True
                    self.note("relief", p.i)
                    self.aid_allies(p)
                self.turn_end(p)
            if not any(q.active and q.life.dying for q in self.party) and not any(
                t.dying for t in self.soldiers
            ):
                break
        else:
            raise ValueError("unresolved post-battle saves")
        self.record["postRounds"] = turn
        self.owner = "after"
