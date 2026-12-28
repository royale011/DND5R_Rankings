"""Bind before-declaration choices to the existing road, fort and colossus actions."""

from contextlib import contextmanager, nullcontext
from functools import lru_cache
from unittest.mock import patch

import decisions as policy
from decisions import BOW, LONG, SHORT, SPEAR, Menu, Target

from strength.adventure import grid_policy
from strength.adventure import spear_pair as heavy
from strength.adventure.chain_catalog import require
from strength.adventure.fort_cards import Tool

SHORT_TOOL = Tool(SHORT, 10, 5, 1, 6, 5, 5)
STEEL = Tool(policy.GREAT, 10, 5, 2, 6, 5, 5)
ONE_HAND = Tool(LONG, 5, 0, 1, 8, 5, 5)


@lru_cache(16384)
def distance(grid, x, size, y, other):
    # Independent footprint check without calling between() or gap().
    require(size > 0 and other > 0 and grid in ("square", "alternating"), "invalid grid")

    def squares(a, w):
        return [(a[0] + u, a[1] + v) for u in range(w) for v in range(w)]

    def feet(a, b):
        short, long = sorted((abs(a[0] - b[0]), abs(a[1] - b[1])))
        return 5 * long + (5 * (short // 2) if grid == "alternating" else 0)

    return min(feet(a, b) for a in squares(x, size) for b in squares(y, other))


def stamp(h):
    return (
        h.i,
        h.pos,
        h.hp,
        h.active,
        h.react,
        h.life.dead,
        h.life.stable,
        h.life.prone,
        h.stock.get("ammo"),
        h.stock.get("surge"),
        h.stock.get("wind"),
        tuple(h.slots),
        h.move,
        h.pace,
        tuple(h.study),
        getattr(h, "in_hand", None),
        getattr(h, "bow_ready", None),
        tuple(sorted(getattr(h, "ground", {}).items())),
    )


class Monitor:
    def __init__(self, build, mode, others, fast):
        self.build = build
        self.mode = mode
        self.fast = fast
        self.tables = policy.policies(build)
        self.paths = {key: [] for key in [mode, *others]}
        self.lost = {}
        self.records = []
        self.rolls = 0
        self.windows = 0
        self.footprints = 0
        self.checked = 0

    def open(self, name):
        self.records.append([name, [], []])
        for lives in self.paths.values():
            lives.append([])
        return len(self.records) - 1

    def plan(self, scene, menu):
        self.windows += 1
        active = tuple(self.paths)
        choices = {}
        available = None if self.fast else policy.candidates(menu)
        for mode in active:
            if self.fast:
                move = policy.lookup(menu, self.tables[mode])
            else:
                move = policy.decide(menu, self.tables[mode], available)
            choices[mode] = move
        selected = choices[self.mode]
        for mode, move in choices.items():
            if (move is None) != (selected is None) or move and move.physical != selected.physical:
                self.reject(scene, mode, "choice", selected, move)
        return selected, choices

    def reject(self, scene, mode, why, actual, alternative):
        require(mode != self.mode, "changed active policy")
        self.lost[mode] = [scene, len(self.paths[mode][scene]), why, actual, alternative]
        del self.paths[mode]

    def commit(self, scene, moves, hit):
        for mode in tuple(self.paths):
            decision = moves[mode]
            if hit and decision.on_hit != moves[self.mode].on_hit:
                self.reject(scene, mode, "hit", moves[self.mode], decision)
            elif not hit and decision and decision.on_miss != moves[self.mode].on_miss:
                self.reject(scene, mode, "graze", moves[self.mode], decision)
            else:
                self.paths[mode][scene].append(decision)


class Combat:
    def rolls(self):
        self.stage = getattr(self, "region", None) or self.site
        self.cursor = self.observer.open(self.stage)
        self.resolving = None
        self.sap_until = set()
        self.vex_until = {}
        u = self.party[self.slot]
        require(u.level("Fighter") == 13 and u.card.attacks == 3, "unpriced fighter")
        if not hasattr(u, "ground"):
            u.ground = {}
            u.bow_ready = self.observer.build == "dex"
            u.in_hand = (
                "" if u.bow_ready else policy.GREAT if self.observer.build == "great" else LONG
            )
        self.had_turn = 0
        super().rolls()
        self.log_control("start")

    def log_control(self, event):
        self.observer.records[self.cursor][1].append(
            (
                event,
                self.tick,
                stamp(self.party[self.slot]),
                tuple((q.i, q.hp, q.pos, q.life.dead, q.life.stable) for q in self.party),
                tuple((e.i, e.hp, e.pos, e.active) for e in self.enemy.values()),
                tuple(sorted(self.sap_until)),
                tuple(sorted(self.vex_until.items())),
            )
        )

    def round_turn(self, uid):
        if uid == self.slot:
            self.sap_until.clear()
            self.had_turn += 1
        try:
            return super().round_turn(uid)
        finally:
            u = self.party[self.slot]
            if uid == self.slot:
                # Native Studied Attacks is indexed by own turns. It must also
                # expire before reactions taken after the end of that turn.
                n = self.turns[u.i]
                u.study = tuple((k, t) for k, t in u.study if t > n)
                self.vex_until = {k: t for k, t in self.vex_until.items() if t > n}
            self.down(u)
            self.log_control(("turn", uid))

    def down(self, p):
        if not p.hp:
            for w in (p.in_hand, BOW if p.bow_ready else ""):
                if w:
                    p.ground[w] = (getattr(self, "stage", getattr(self, "site", None)), p.pos)
            p.in_hand = ""
            p.bow_ready = False

    def damage(self, p, amount, source, kind, **kw):
        before = p.hp
        value = super().damage(p, amount, source, kind, **kw)
        if p.i == self.slot and before and not p.hp and hasattr(p, "ground"):
            self.down(p)
        return value

    def checked_range(self, a, b):
        d = self.dist(a, b)
        mode = self.mode
        grid_policy.consistent(
            d == distance(mode, a.pos, a.size, b.pos, b.size), "inconsistent weapon range"
        )
        self.observer.footprints += 1
        return d

    def view(self, p, reaction=None, remaining=1):
        others = [a for a in self.party if a is not p and a.active and a.size and self.sight(p, a)]
        foes = [q for q in self.live() if self.sight(p, q, 600)]
        targets = []
        nearby = False
        known = dict(p.study)
        for q in sorted(foes, key=lambda q: q.i):
            feet = self.checked_range(p, q)
            nearby |= feet <= 5 and q.awake
            if reaction is not None and q is not reaction:
                continue
            danger = 0
            if q.awake:
                for ally in others:
                    if self.checked_range(q, ally) <= 5:
                        danger = max(danger, 2 if ally.hp * 2 <= ally.life.maximum else 1)
                        if danger == 2:
                            break
            targets.append(
                Target(
                    q.i,
                    feet,
                    q.hp * 2 <= q.life.maximum,
                    bool(q.life.prone),
                    danger,
                    bool(q.awake),
                    bool(q.stun and q.stun[0] == "Hypnotic Pattern"),
                    known.get(q.i, -1) >= self.turns[p.i],
                    self.vex_until.get(q.i, -1) >= self.turns[p.i],
                    q.i in self.sap_until,
                )
            )
        missing = tuple(sorted(w for w, loc in p.ground.items() if loc != (self.stage, p.pos)))
        return Menu(
            self.observer.build,
            p.in_hand,
            p.stock.get("ammo", 0),
            nearby,
            remaining,
            self.owner == p.i,
            "viking" in self.once,
            reaction is not None,
            tuple(targets),
            p.bow_ready,
            missing,
        )

    def approach_choice(self, p):
        if not p.can_move or p.busy or p.move <= 0:
            return
        menu = self.view(p, None, p.card.attacks)
        if menu.build != "dex" or menu.threat or not menu.ammo:
            return
        if not any(
            t.danger == 2 and t.open and not t.sapped and 5 < t.feet <= 5 + p.move
            for t in menu.targets
        ):
            return
        ob = self.observer
        moves = {}
        for arm in ob.paths:
            target = policy.intercept(menu, ob.tables[arm], p.move)
            moves[arm] = policy.Intent(
                target or "", "step" if target else "hold", "route", "", False
            )
        chosen = moves[ob.mode]
        for arm, move in moves.items():
            if chosen != move:
                ob.reject(self.cursor, arm, "approach", chosen, move)
        ob.commit(self.cursor, moves, False)
        old = stamp(p)
        clock = self.tick
        before = p.pos
        at = len(ob.records[self.cursor][2])
        ob.records[self.cursor][2].append(None)
        if chosen.target:
            # A new address is never granted. Run the paid route, its
            # reaction checks and the normal interruptions before aiming.
            self.walk(p, self.route(p, self.enemy[chosen.target], 5))
        ob.records[self.cursor][2][at] = (
            clock,
            self.owner,
            "approach",
            before,
            menu,
            (old, stamp(p)),
        )

    def strike(self, p, key):
        if p.i != self.slot:
            return super().strike(p, key)
        require(
            key.startswith(("attack/", "surge/")) and self.owner == p.i, "untracked extra attack"
        )
        if key == "attack/0":
            self.approach_choice(p)
        if not p.awake:
            return False
        remaining = p.card.attacks - int(key.split("/")[1])
        return self.declare(p, key, remaining, None)

    def opportunity(self, p, q):
        if p.i != self.slot:
            return super().opportunity(p, q)
        if p.react and p.awake and self.sight(p, q, 5):
            return self.declare(p, f"oa/{p.i}/{q.i}", 1, q)
        return None

    def declare(self, p, key, left, react):
        menu = self.view(p, react, left)
        intended, choices = self.observer.plan(self.cursor, menu)
        if intended is None:
            self.observer.commit(self.cursor, choices, False)
            self.observer.records[self.cursor][2].append(
                (self.tick, self.owner, key, p.pos, menu, None)
            )
            return False
        q = self.enemy[intended.target]
        name = intended.weapon
        use = intended.equip
        old = stamp(p)
        if react is not None:
            require(
                q is react and p.react and use == "keep" and p.in_hand == name, "unpaid reaction"
            )
            p.react = False
        if use == "draw":
            require(name not in menu.missing and not p.in_hand, "occupied hand")
            p.ground.pop(name, None)
            if name == BOW:
                p.bow_ready = True
            else:
                p.in_hand = name
        elif use == "sheathe":
            require(p.in_hand and p.bow_ready, "invalid stow")
            p.in_hand = ""
        if name == BOW:
            require(p.bow_ready and not p.in_hand, "no second hand")
        if name == SPEAR:
            require(use == "throw" and self.observer.build in ("str", "great"), "unknown spear")
        if name in (LONG, SHORT, policy.GREAT):
            require(name == p.in_hand, "blade not held")
        tool = (
            STEEL
            if name == policy.GREAT
            else SHORT_TOOL
            if name == SHORT
            else (ONE_HAND if menu.build == "dex" else heavy.SWORD)
            if name == LONG
            else p.card.far
        )
        require(tool.name == name and self.sight(p, q, tool.limit), "illegal target")
        if name in (LONG, policy.GREAT) and menu.build in ("str", "great"):
            require(not p.bow_ready, "versatile needs two hands")
        action = {
            "move": intended,
            "actor": p.i,
            "target": q.i,
            "key": key,
            "roll": None,
            "face": None,
            "debited": 0,
            "damage": 0,
            "extra": 0,
            "vex": False,
            "sap": False,
            "benefit": False,
            "faces": [],
        }
        require(not self.resolving, "nested fighter action")
        self.resolving = action
        hp = q.hp
        try:
            hit = self.weapon(p, q, tool, key, reaction=react is not None)
        finally:
            self.resolving = None
        if use == "sheathe-after" and p.hp:
            p.in_hand = ""
        action["debited"] = menu.ammo - p.stock.get("ammo", 0)
        require(
            action["debited"] == int(name in (BOW, SPEAR)) and action["face"] is not None,
            "unpaid ammunition or missing roll",
        )
        require(bool(hit) == bool(action["face"][-1]), "disputed final defense")
        if hit and hp > q.hp and intended.effect == "Vex":
            self.vex_until[q.i] = self.turns[p.i] + 1
            action["vex"] = True
        require(
            len(action["faces"]) in (1, 2) and action["face"][0] in action["faces"],
            "unregistered attack die",
        )
        require(
            hit or (not action["extra"] and not action["vex"] and not action["sap"]),
            "effect on a miss",
        )
        require(hit or dict(p.study).get(q.i) == self.turns[p.i] + 1, "lost Studied Attacks")
        self.observer.commit(self.cursor, choices, hit)
        action.pop("move")
        action["targetHP"] = [hp, q.hp]
        action["before"] = old
        action["after"] = stamp(p)
        self.observer.records[self.cursor][2].append(
            (self.tick, self.owner, key, p.pos, menu, action)
        )
        return True

    def weapon(self, h, q, tool, key, *, reaction=False):
        if h.i != self.slot:
            return super().weapon(h, q, tool, key, reaction=reaction)
        require(self.resolving and self.resolving["key"] == key, "unannounced weapon")
        require(h.awake and self.sight(h, q, tool.limit), "invalid weapon")
        ranged = tool.limit > 5
        if ranged:
            require(h.stock.get("ammo", 0) > 0, "out of ammunition")
            h.debit("ammo")
        damage = "slashing" if tool.name in (LONG, policy.GREAT) else "piercing"
        return self.attack(
            h,
            q,
            key,
            tool.hit,
            tool.count,
            tool.faces,
            tool.flat,
            damage,
            tool=tool,
            melee=not ranged,
            weak=self.dist(h, q) > tool.reach,
            crit=tool.crit,
            extra=reaction,
            edge=h.advantage and not ranged,
        )

    def roll(self, event, n=20):
        result = super().roll(event, n)
        attack = getattr(self, "resolving", None)
        if attack is not None and event in (attack["key"] + "/hit", attack["key"] + "/hit/other"):
            attack["faces"].append(result)
        return result

    def advantage(self, key, good=False, bad=False, faces=20):
        frame = self.frame
        attack = frame and key == frame[2] + "/hit"
        if attack:
            attacker, target = frame[:2]
            if attacker.i in getattr(self, "sap_until", ()):
                self.sap_until.remove(attacker.i)
                self.observer.records[self.cursor][1].append(
                    ("sap", self.tick, attacker.i, target.i, bool(bad))
                )
                bad = True
            if attacker.i == self.slot:
                require(self.resolving is not None, "unbound fighter attack")
                vex = target.i in self.vex_until
                if vex:
                    self.vex_until.pop(target.i)
                self.resolving["benefit"] = vex
                self.resolving["roll"] = [bool(good), bool(bad), vex]
                good = good or vex
                self.observer.rolls += 1
        return super().advantage(key, good, bad, faces)

    def resolved(self, p, q, key, tool, face, hit):
        super().resolved(p, q, key, tool, face, hit)
        if p.i == self.slot:
            require(self.resolving is not None and self.resolving["target"] == q.i, "wrong shooter")
            self.resolving["face"] = (face, hit)
            # Graze is a miss event, not a hit and not a damage roll.
            # Resolve it before the next decision using damage defenses.
            if not hit and self.resolving["move"].on_miss:
                require(tool == STEEL and p.card.stats[0] == 5, "not a paid heavy blade")
                self.resolving["damage"] = p.card.stats[0]
                if self.damage(q, p.card.stats[0], key, "slashing", critical=False) > 0:
                    self.notify(p, "hurt", q)

    def on_hit(self, p, q, key, tool, double, dmg, rider):
        extra = super().on_hit(p, q, key, tool, double, dmg, rider)
        if p.i != self.slot:
            return extra
        r = self.resolving
        require(r and r["target"] == q.i and r["face"][1] and r["key"] == key, "unconfirmed hit")
        move = r["move"]
        if move.effect == "Sap":
            self.sap_until.add(q.i)
            r["sap"] = True
        if move.bonus:
            require(
                p.card.school == "Viking"
                and p.i == self.owner
                and "viking" not in self.once
                and tool.name in (LONG, SPEAR),
                "unearned bonus",
            )
            self.once.add("viking")
            r["extra"] = 5
        r["damage"] = dmg + rider + extra + r["extra"]
        return extra + r["extra"]


@contextmanager
def use(slot, observer):
    class Rules(Combat):
        pass

    Rules.slot = slot
    Rules.observer = observer
    rules = heavy.rules

    class Road(Rules, rules.mission.play.talk.Mind):
        region = "trail"

    class Fort(Rules, rules.mission.FIRST.Delivery):
        region = "station"

    class Hall(Rules, rules.battle.Clash):
        pass

    with (
        patch.object(heavy, "SWORD", STEEL) if observer.build == "great" else nullcontext(),
        heavy.equip(slot) if observer.build in ("str", "great") else nullcontext(),
        patch.object(rules.mission.play.talk, "Mind", Road),
        patch.object(rules.mission.FIRST, "Delivery", Fort),
        patch.object(rules.battle, "Clash", Hall),
    ):
        yield observer
