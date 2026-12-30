"""Map 4.3. A declared contact at L14 and the printed final stand at L27.

Use the existing action and damage clocks on separate local floors.
Coordinates are five-foot squares; the offset keeps the old gate and
courtyard terrain out of both rooms. No U-turn to the tax station.
"""

from collections import Counter
from functools import lru_cache
from itertools import pairwise, product
from types import SimpleNamespace

from . import grid_policy
from .abveku import Dice
from .chain_catalog import read, require
from .fort_encounter import Encounter
from .fort_map import between, cells, shortest, travel
from .fort_orders import Clock, Evidence
from .fort_units import Body, Control
from .rescue_targets import Casualty
from .roles_actions import Actions

HUNTER = "Glaive"
BEAST = "Blazebear"
SCOUTS = ("Rack", "Crunch")
INDEX = {BEAST: 5, HUNTER: 18, **dict.fromkeys(SCOUTS, 4)}
DEN = frozenset(product(range(7), range(40, 45)))
# Four by seven. The two-by-two opening cannot be used as a standing cell.
MOUTH = frozenset(product(range(4), range(40, 47))) - set(product((1, 2), (40, 41)))
SITES = {
    "den": (DEN, ((1, 41), (1, 42), (0, 41), (0, 42)), {BEAST: (5, 41)}),
    "mouth": (
        MOUTH,
        ((0, 41), (3, 41), (1, 42), (2, 42)),
        {HUNTER: (1, 44), SCOUTS[0]: (0, 45), SCOUTS[1]: (3, 45)},
    ),
}


@lru_cache(None)
def monster(name):
    r = read("bestiary/bestiary-veor.json", f"/monster/{INDEX[name]}")
    require(r["name"] == ("Blade Scout" if name in SCOUTS else name), "different monster")
    return r


def body(name, pos):
    src = monster(name)
    # Initialize only common physical state. Clear every creature-specific resource.
    p = Body("Garos", pos)
    p.i = name
    p.name = src["name"]
    p.life = Casualty(src["hp"]["average"], src["hp"]["average"], False)
    p.ac = src["ac"][0]["ac"]
    p.size = 2 if name == BEAST else 1
    p.speed = 30
    p.reach = 10 if name == HUNTER else 5
    p.saves = tuple(
        int(src.get("save", {}).get(k, (src[k] - 10) // 2))
        for k in ("str", "dex", "con", "int", "wis", "cha")
    )
    p.init = (src["dex"] - 10) // 2
    p.stock = {"snare": int(name in SCOUTS)}
    p.drive = 0
    p.driven = False
    return p


def check_map(mode, name, zones):
    floor, party, foes = zones
    positions = [(k, 1) for k in party] + [(p, 2 if n == BEAST else 1) for n, p in foes.items()]
    used = [c for p, n in positions for c in cells(p, n)]
    require(set(used) <= floor and len(set(used)) == len(used), "overlapping contact")
    for a, n in positions:
        for b, m in positions:
            expected = min(
                5
                * (
                    max(abs(x - u), abs(y - v))
                    + (min(abs(x - u), abs(y - v)) // 2 if mode == "alternating" else 0)
                )
                for x, y in cells(a, n)
                for u, v in cells(b, m)
            )
            grid_policy.consistent(between(mode, a, n, b, m) == expected, "incorrect reach " + name)
    for start in party:
        for pt, n in positions[4:]:
            path = shortest(mode, start, 1, pt, n, 5, limit=90, floor=floor)
            require(path is not None, "unconnected approach")
            route, price, carry = path
            diagonals = sum(a != x and b != y for (a, b), (x, y) in pairwise(route))
            alternate = mode == "alternating"
            wanted = 5 * (len(route) - 1 + (diagonals // 2 if alternate else 0))
            grid_policy.consistent(
                (price, carry) == (wanted, diagonals % 2 if alternate else 0)
                and (price, carry) == travel(mode, route, floor=floor),
                "local movement " + name,
            )


def verify_maps():
    return grid_policy.choose({m: SITES for m in grid_policy.MODES}, check_map)


class Clash(Actions, Encounter):
    """Same PCs across both fights, including defense and remaining slots."""

    def __init__(self, party, seed, mode, site, start):
        self.party = party
        self.mode = mode
        self.site = site
        self.floor, party_coords, foes = SITES[site]
        self.path_limit = 130
        self.record = Counter()
        self.nonces = Counter()
        self.dice = Dice(seed)
        self.enemy = {k: body(k, at) for k, at in foes.items()}
        self.rule = Control(sight="unknown", max_rounds=60)
        self.clock = Clock(arrived=start)
        self.clock.event("intervention", start)
        self.tick = self.start = start
        self.owner = "entry"
        self.room = SimpleNamespace(guards=[SimpleNamespace(hp=1)])
        self.soldiers = self.room.guards
        self.sign = {k: Evidence() for k in foes}
        self.log = None
        self.force = None
        self.civilians = []
        self.finished = None
        self.attempted = set()
        self.traps = {}
        self.risk_tiles = set()
        self.found = set()
        self.wait_in_place = False
        self.caught = set()
        self.smite_rank = 0
        self.pack = False
        self.turns = Counter()
        self.shouts = {}
        self.once = set()
        self.protected = set()
        self.raging = {}
        self.taken = set()
        self.attacking = set()
        self.triggered = set()
        self.starts = {}
        self.pulsed = set()
        self.hallLive = False
        for p, pt in zip(party, party_coords, strict=True):
            require(p.awake, "did not enter")
            p.pos = pt
            p.study = ()
            p.challenged = None
            p.life.prone = False
            p.studied = None
            p.sorcery = 0
            p.shield = False
            p.held.clear()
            p.bonus = p.react = True
            p.spent = p.dodge = p.advantage = p.miss = False
            p.pinned = p.grant = p.stopped_by = p.slow = p.chill = None
        self.audit()

    def address(self, event):
        return self.site + "/" + super().address(event)

    def rolls(self):
        order = []
        for p in self.party:
            v = self.advantage(f"init/{p.i}", p.card.kit.origin.advantage)
            order.append((-(v + p.init), 1, p.i))
            monk = p.level("Monk")
            if monk >= 2 and p.stock["focus"] < monk and not getattr(p, "used_metabolism", False):
                p.used_metabolism = True
                p.stock["focus"] = monk
                p.life.heal(self.roll(f"renew/{p.i}", 10) + monk)
        for p in self.enemy.values():
            k = "pair" if p.i in SCOUTS else p.i
            if p.i == SCOUTS[1]:
                continue
            order.append((-(self.roll(f"init/{k}") + p.init), 0, k))
        self.order = [i for _, _, k in sorted(order) for i in (SCOUTS if k == "pair" else (k,))]

    def save(self, p, stat, dc, key, **kw):
        self.resistant = bool(p.i == BEAST and kw.get("magic"))
        try:
            return super().save(p, stat, dc, key, **kw)
        finally:
            self.resistant = False

    def advantage(self, key, good=False, bad=False, faces=20):
        if self.frame and key == self.frame[2] + "/hit":
            self.pack = bool(good and not bad)
        return super().advantage(key, good or getattr(self, "resistant", False), bad, faces)

    def total(self, key, n, faces):
        if key.endswith("/smite"):
            # No extra die for a Construct or Monstrosity.
            rank = self.smite_rank
            require(rank and n in (rank + 2, 2 * (rank + 2)), "wrong smite dice")
            n = n // (rank + 2) * (rank + 1)
        return super().total(key, n, faces)

    def on_hit(self, p, q, key, tool, double, dmg, rider):
        if p.i == BEAST:
            return self.total(key + "/force", 4 if double else 2, 10)
        return super().on_hit(p, q, key, tool, double, dmg, rider)

    def attack(self, p, q, key, *a, **kw):
        previous = self.smite_rank
        self.smite_rank = (1 if p.stock.get("smite") else p.slot(1, up=True)) if p.card else 0
        self.pack = False
        try:
            hit = super().attack(p, q, key, *a, **kw)
            if (
                hit
                and p.i == HUNTER
                and "bolt" in key
                and self.pack
                and q.hp
                and not getattr(q, "bolt", False)
            ):
                q.bolt = True
                q.speed = max(0, q.speed - 10)
                self.record["bolts"] += 1
            return hit
        finally:
            self.smite_rank = previous

    def damage(self, p, amount, source, kind, **kw):
        lost = super().damage(p, amount, source, kind, **kw)
        if lost and p.i == HUNTER and kind == "cold":
            p.driven = False
        if p.i == HUNTER and not p.hp:
            for t in SCOUTS:
                self.enemy[t].active = False
        return lost

    def disable(self, p, condition):
        if p.i == HUNTER:
            p.drive = 0
        super().disable(p, condition)

    def order_targets(self, p):
        visible = [t for t in self.live() if self.sight(p, t)]
        return sorted(visible, key=lambda q: (q.i != HUNTER, self.dist(p, q), q.i))

    def command_reach(self, *a):
        return False

    def aid_allies(self, p):
        # No tax station commander. Base triage for the visible party only.
        waiting = self.unplayed
        self.unplayed = set()
        try:
            super().aid_allies(p)
        finally:
            self.unplayed = waiting

    def seek(self, p, dash=False):
        if dash:
            p.move += p.pace
        targets = self.order_targets(p)
        if p.can_move and targets:
            self.walk(p, self.route(p, targets[0], 5))
        elif self.force and p.focus and p.focus[0] == "Wall of Force" and len(self.live()) == 1:
            self.release(p)

    def counter(self, source, key):
        # None of these three printed enemies has Counterspell.
        require(bool(source.card), "unregistered opposing spell")
        return False

    def turn_start(self, p):
        if p.i == BEAST:
            for q in self.party:
                if q.stun and q.stun[:2] == ("ki", BEAST):
                    q.stun = None
            if not p.ready and self.roll("recharge", 6) >= 5:
                p.ready = True
        if p.i == HUNTER:
            p.speed = 50 if p.drive > self.tick else 30
            if p.drive <= self.tick and not p.driven and p.awake:
                p.drive = self.tick + 10
                p.speed = 50
                p.driven = True
                self.record["drive"] += 1
        super().turn_start(p)
        if p.i == HUNTER and p.drive == self.tick + 10:
            p.bonus = False
        if p.card:
            # XPHB simultaneous effects: first resolve an already pending
            # death save, then a start-of-turn snare. Never roll twice.
            if p.life.dying:
                p.life.death_save(self.roll("death"), self.aura(p))
            self.trap(p)
            if p.life.prone and p.can_move and p.awake and p.move >= p.pace // 2:
                p.move -= p.pace // 2
                p.life.prone = False

    def trap(self, p):
        if (self.tick, self.owner, p.i) in self.caught or p.life.dead:
            return
        if not any(
            self.tick < until and between(self.mode, p.pos, 1, at, 1) <= 10
            for at, until in self.traps.items()
        ):
            return
        self.caught.add((self.tick, self.owner, p.i))
        if p.hp or any(h.awake and self.sight(h, p) for h in self.party):
            self.risk_tiles.add(p.pos)
        self.record["trapDown"] += int(not p.hp)
        self.record["trigger"] += 1
        if not self.save(p, 1, 16, "snare/save"):
            p.life.prone = True
            self.damage(p, self.total("snare", 6, 6), "snare", "piercing")

    def at_risk(self, p):
        return bool(self.risk_tiles) and (
            p.pos in self.risk_tiles
            or any(between(self.mode, p.pos, 1, known, 1) <= 10 for known in self.found)
        )

    def relocate(self, p, *, quiet):
        # The team sees where the snare struck. Do not disclose the trap's
        # exact tile or its footprint without a successful Investigation.
        if not p.can_move or not p.awake or not self.at_risk(p) or self.wait_in_place:
            return
        if quiet and p.main:
            self.inspect_trap(p)
            if not self.at_risk(p):
                return
        if p.life.prone:
            if p.move < p.pace // 2:
                return
            p.move -= p.pace // 2
            p.life.prone = False
        if p.move < 5:
            return
        from heapq import heappop, heappush

        from .fort_map import neighbours

        actors = [t for t in self.present() if t is not p and self.sight(p, t)]
        taken = {q for t in actors for q in t.tiles}
        threats = [t for t in actors if not t.card and t.awake]
        blocked = {q for t in actors if not t.card for q in t.tiles}
        start = p.pos
        steps = {(start, p.parity): 0}
        todo = [(0, start, p.parity, (start,))]
        best = None
        while todo:
            cost, point, k, path = heappop(todo)
            if cost != steps[point, k]:
                continue
            if (
                point not in taken
                and point not in self.risk_tiles
                and all(between(self.mode, point, 1, t, 1) > 10 for t in self.found)
            ):
                margin = min(between(self.mode, point, 1, t, 1) for t in self.risk_tiles)
                rating = (margin, -cost)
                if best is None or rating > best[0]:
                    best = rating, (path, cost, k)
            if cost + 5 > p.move:
                continue
            for spot, diag, _, swept in neighbours(point, 1, self.floor):
                if not blocked.isdisjoint(swept):
                    continue
                if any(
                    between(self.mode, point, 1, t.pos, t.size)
                    <= t.reach
                    < between(self.mode, spot, 1, t.pos, t.size)
                    for t in threats
                ):
                    continue
                extra = diag and self.mode == "alternating"
                price = cost + 5 + 5 * int(extra and k)
                phase = k ^ int(extra)
                if price <= p.move and price < steps.get((spot, phase), p.move + 1):
                    steps[spot, phase] = price
                    heappush(todo, (price, spot, phase, path + (spot,)))
        if best:
            path = best[1]
            require(travel(self.mode, path[0], 1, p.parity, floor=self.floor) == path[1:], "unpriced retreat")
            if self.walk(p, path):
                self.record["relocated"] += 1

    def inspect_trap(self, p):
        check = p.h.entry.seat.actor["Investigation"]
        if not self.found and not getattr(p, "inspected", False):
            p.main = False
            p.inspected = True
            self.record["searched"] += 1
            if max(check.floor, self.roll("trap/search")) + check.modifier >= 17:
                # Only one local device is located by this action.
                options = [
                    at for at, t in self.traps.items() if t > self.tick and self.sight_at(p.pos, 1, at, 1, 10)
                ]
                if options:
                    self.found.add(min(options, key=lambda v: (between(self.mode, v, 1, p.pos, 1), v)))
                    self.record["found"] += 1
        elif self.found and p.name == "Rogue":
            # Standard rogue starting kit and proficiency only.
            skill = p.h.entry.seat.lock()
            near = sorted(t for t in self.found if between(self.mode, p.pos, 1, t, 1) <= 5)
            if near and skill:
                p.main = False
                if max(skill.floor, self.roll("trap/tools")) + skill.modifier >= 15:
                    self.found.remove(near[0])
                    self.traps.pop(near[0])
                    self.record["removed"] += 1
                    # Retire evidence explained by this one known trap.
                    # The resolver may still fire a hidden second device.
                    self.risk_tiles = {
                        t for t in self.risk_tiles if between(self.mode, t, 1, near[0], 1) > 10
                    }

    def player_turn(self, p):
        # The death save and a start-of-turn hazard are already settled.
        if not p.awake:
            return
        super().player_turn(p)
        self.relocate(p, quiet=False)

    def entry_effects(self, p, n, previous=None):
        super().entry_effects(p, n, previous)
        if p.card:
            self.trap(p)

    def select(self, p, reach, focus=None):
        options = [h for h in self.party if h.hp and self.sight(p, h, reach)]

        def rank(q):
            near = self.dist(p, q) <= p.reach
            pack = any(u is not p and u.awake and self.dist(u, q) <= 5 for u in self.live())
            return (
                self.sign[p.i].rank(
                    q.i,
                    self.tick,
                    focus=q == focus,
                    gripped=False,
                    near=near,
                    clear=not self.cover(p, q),
                    immediate=near and q.awake,
                    distance=self.dist(p, q),
                    position=q.pos,
                    policy=self.rule.threat,
                ),
                pack,
                -q.i,
            )

        return max(options, key=rank, default=None)

    def close(self, p, q, key):
        if p.i == BEAST:
            return self.attack(p, q, key, 11, 2, 12, 7, "piercing", melee=True)
        edge = any(t is not p and t.awake and self.dist(t, q) <= 5 for t in self.live())
        if p.i in SCOUTS:
            return self.attack(p, q, key, 8, 2, 6, 5, "slashing", melee=True, edge=edge)
        return self.attack(
            p, q, key, 9, 1, 10, 9 if p.drive > self.tick else 5, "slashing", melee=True, edge=edge
        )

    def opportunity(self, p, q):
        if p.card:
            return super().opportunity(p, q)
        p.react = False
        self.close(p, q, f"oa/{p.i}/{q.i}")

    def approach_enemy(self, p):
        q = self.select(p, 120)
        if q and not self.select(p, p.reach) and p.can_move:
            self.walk(p, self.route(p, q, p.reach))
        return self.select(p, p.reach) if p.awake else None

    def enemy_turn(self, p):
        if p.i == BEAST:
            targets = sorted(
                (q for q in self.party if q.awake and self.sight(p, q, 120)),
                key=lambda q: (self.dist(p, q), q.i),
            )
            use = p.ready and bool(targets)
            if use:
                self.record["gaze"] += 1
                p.ready = False
                for q in targets[:2]:
                    if not self.save(q, 4, 15, f"glare/{q.i}", important=True):
                        self.disable(q, ("ki", p.i, 15))
            q = self.approach_enemy(p)
            for j in range(1 if use else 2):
                if not q or not p.awake:
                    break
                self.close(p, q, f"bite/{j}")
                q = self.select(p, 5, q)
            return
        scout = p.i in SCOUTS
        if scout:
            q = self.approach_enemy(p)
            start = 0
            if p.awake and self.use_traps and p.stock["snare"]:
                at = [
                    c for c in self.floor if c not in self.traps and between(self.mode, p.pos, 1, c, 1) <= 5
                ]
                exposed = [q for q in self.party if q.hp and self.sight(p, q)]
                if exposed and at:
                    effect = lambda t: sum(between(self.mode, t, 1, q.pos, 1) <= 10 for q in exposed)
                    where = max(at, key=lambda t: (effect(t), t))
                    if effect(where) > 0:
                        self.traps[where] = self.tick + 10
                        self.record["trap"] += 1
                        p.debit("snare")
                        start = 1
            for j in range(start, 3):
                if not p.awake:
                    return
                q = self.select(p, 5, q)
                if q:
                    self.close(p, q, f"arm/{j}")
                elif t := self.select(p, 80):
                    self.attack(
                        p,
                        t,
                        f"launcher/{j}",
                        8,
                        1,
                        8,
                        5,
                        "piercing",
                        edge=any(h is not p and h.awake and self.dist(h, t) <= 5 for h in self.live()),
                    )
            return
        # Fire while the ranged attack is still unimpeded, then close.
        focus = None
        for j in range(2):
            target = self.select(p, 60, focus)
            if not target or not p.awake:
                break
            edge = any(t is not p and t.awake and self.dist(t, target) <= 5 for t in self.live())
            self.attack(p, target, f"bolt/{j}", 7, 3, 6, 3, "piercing", edge=edge)
            focus = target
        q = self.approach_enemy(p)
        for j in range(2):
            if not q or not p.awake:
                break
            self.close(p, q, f"blade/{j}")
            q = self.select(p, 10, q)

    def fight(self, traps):
        self.use_traps = traps
        self.rolls()
        for tick in range(self.start + 1, self.start + 61):
            self.tick = tick
            self.unplayed = set(range(4))
            for k, uid in enumerate(self.order):
                p = self.party[uid] if isinstance(uid, int) else self.enemy[uid]
                if not p.active or p.life.dead:
                    continue
                self.round_turn(uid)
                if not self.live():
                    self.last = k
                    self.finished = "cleared"
                    return True
            if not any(q.hp or q.life.dying for q in self.party):
                self.finished = "down"
                return False
        self.finished = "pending"
        return False
