"""Retain the original fort and turn order when the patrol can no longer rely on the PCs."""

from functools import lru_cache

from . import sortie_board as board
from .chain_catalog import require
from .fort_cards import Tool
from .fort_encounter import Encounter
from .fort_map import shortest
from .fort_units import Body, R
from .pyarados import NOR
from .station_hall import OFFICE
from .watch_trail import regular


@lru_cache(None)
def soldier(index):
    ordinary = regular(0)
    if index:
        return ordinary._replace(school=OFFICE[index])
    return ordinary._replace(
        stats=(5, 5, 4, 2, 3, 2),
        saves=(9, 9, 8, 2, 7, 2),
        school=NOR,
        attacks=3,
        close=Tool("Greatsword", 9, 5, 4, 6, 5, 5),
        far=Tool("Longbow", 9, 5, 3, 8, 150, 600),
    )


def bridge(g, placement, *, ammo=512):
    g.__class__ = type("ContinuedStation", (Garrison, type(g)), {})
    g.base_floor = g.floor
    g.floor = board.layout(g.base_floor, not g.room.gate.blocked)
    g.office = len(g.party)
    g.boss = g.office
    g.tracking = False
    g.witnesses = {}
    g.riposte = False
    g.sap = set()

    g.held_ammo = ammo
    g.placement = placement
    for index, where in enumerate(board.poses(g.room.position, placement)):
        q = Body(len(g.party), where, soldier(index))
        q.name = OFFICE[index]
        q.life = g.soldiers[index]
        q.ac = 17 if index else 18
        q.parry = 2 if index else 0
        q.react = bool(g.room.parry[index] if index else g.room.nor_reaction)
        q.stock["ammo"] = max(0, ammo - g.room.shots[index])
        q.ordeal = False
        g.party.append(q)
    require(sum(g.room.shots.values()) == g.room.bolts, "unassigned earlier shots")
    g.audit()


class Garrison:
    def sight_at(self, a, n, b, m, limit):
        return board.sight(self.mode, a, n, b, m, limit, self.floor)

    def cover(self, a, b):
        return board.cover(self, a, b)

    def command_reach(self, p, feet):
        # The commander now has a real square and appears once, in party.
        return False

    def check_progress(self):
        Encounter.check_progress(self)

    def turn_start(self, p):
        if p.i == self.boss:
            for uid in self.sap:
                self.enemy[uid].miss = None
            self.sap.clear()
        super().turn_start(p)

    def contest(self, p, q, key, tool, face, crit, score, hit):
        adjusted = super().contest(p, q, key, tool, face, crit, score, hit)
        if not p.card and q.i == self.boss and q.awake and q.react and hit and face < crit:
            ac = q.ac + self.cover(p, q)
            if ac <= adjusted < ac + 4:
                q.react = False
                self.riposte = True
                return adjusted - 4
        return adjusted

    def attack(self, p, q, key, *args, **kwargs):
        require(p.active and q.active and self.sight(p, q), "attack without contact")
        hit = super().attack(p, q, key, *args, **kwargs)
        if q.i == self.boss and self.riposte:
            self.riposte = False
            require(not hit and not q.react, "invalid counterattack")
            if q.awake and p.hp and self.sight(q, p, 600):
                self.fire(q, p, "counterattack", True)
        if p.i == self.boss and hit and q.hp:
            if kwargs.get("melee"):
                self.sap.add(q.i)
                q.miss = True
            else:
                q.hindered = True
        return hit

    def fire(self, p, q, key, reaction=False):
        close = self.dist(p, q) <= 5 and self.sight(p, q, 5)
        tool = p.card.close if close else p.card.far
        if not self.sight(p, q, tool.limit) or not close and not p.stock["ammo"]:
            return False
        self.record["insideBlows"] += 1
        return self.weapon(p, q, tool, key, reaction=reaction)

    def step_to(self, p, goal, reach, *, rush=False, area=None):
        if not p.can_move or not p.awake or not p.pace:
            return
        occupied = tuple(
            sorted({t for a in self.present() if a is not p for t in a.tiles} | set(self.civilians))
        )
        enemies = self.live() if p.card else self.party
        blocked = tuple(sorted(t for u in enemies if u.awake for t in u.tiles))
        # If the far end is occupied, a nearer approach to the same
        # known opening can still put the target in sight.
        route = None
        for endpoint in (goal, board.DOOR, (2, 8), (0, 3)):
            if endpoint != goal and (
                area or board.gap(self.mode, p.pos, endpoint) >= board.gap(self.mode, p.pos, goal)
            ):
                continue
            route = shortest(
                self.mode,
                p.pos,
                p.size,
                endpoint,
                1,
                reach,
                blocked,
                occupied,
                p.parity,
                self.path_limit,
                floor=area or self.floor,
            )
            if route:
                break
        if not route or not route[1]:
            return
        # Don't dash blindly past an observed target to reach a hidden one.
        if not rush and not p.card:
            path, _, _ = route
            for j, at in enumerate(path[1:], 1):
                if any(
                    t.hp and t.active and t.vanish is None and self.sight_at(at, p.size, t.pos, 1, 120)
                    for t in self.party
                ) and set(board.cells(at, p.size)).isdisjoint(occupied):
                    nodes = path[: j + 1]
                    route = nodes, *board.travel(self.mode, nodes, p.size, p.parity, floor=self.floor)
                    break
        if rush:
            p.move += p.pace
        self.walk(p, route)

    def guard_step(self, p):
        if not p.can_move or not p.move:
            return
        # Use the open doorway, not the hidden coordinates of an attacker.
        if any(self.sight(p, t, p.card.far.limit) for t in self.live()):
            return
        self.step_to(p, board.DOOR, 5, area=board.interior())

    def soldier_turn(self, p):
        if p.life.dying:
            p.life.death_save(self.roll("inside-save"), self.aura(p))
        if not p.awake or self.room.gate.blocked:
            return
        # A reachable neighbour can stop a death save. Never read future checks.
        hurt = [h for h in self.party if h.life.dying and self.sight(p, h, 5)]
        if hurt:
            patient = min(hurt, key=lambda h: (h.i != self.boss, h.i))
            if self.roll("first-aid") + p.card.stats[4] >= 10:
                patient.life.stabilize()
            self.record["insideAid"] += 1
            return
        self.guard_step(p)
        if not p.awake:
            return
        for j in range(p.card.attacks):
            targets = [
                q
                for q in self.live()
                if self.sight(p, q, p.card.far.limit) and (p.stock["ammo"] or self.sight(p, q, 5))
            ]
            if not targets:
                break
            q = min(targets, key=lambda h: (self.dist(p, h) > 5, h.i != R, self.dist(p, h), h.i))
            self.fire(p, q, "defence/" + str(j))
            if not p.awake:
                break

    def player_turn(self, p):
        if p.i >= self.office:
            self.soldier_turn(p)
            return
        super().player_turn(p)

    def open_passage(self):
        if not self.room.gate.blocked:
            self.floor = board.layout(self.base_floor, True)

    def approach(self, p, seek):
        initial = (p.pos, p.move)
        q = super().approach(p, seek)
        if (
            not q
            and (p.pos, p.move) == initial
            and p.move
            and p.awake
            and not self.room.gate.blocked
            and (t := self.target(p))
            and t.i >= self.office
        ):
            # Can see an archer but cannot stand next to them. Approach
            # the breach, even if the desired final square isn't reachable.
            self.step_to(p, board.DOOR, 5)
            if p.awake:
                return self.target(p, seek)
        return q

    def siege(self, p):
        # Keep the existing HP of the door. Once open, all attacks use the
        # same positions and rays as the defenders, also when a PC returns.
        self.room.turn += 1
        if not self.room.gate.blocked and not self.target(p, 120):
            self.step_to(p, (5, 10), 5)
        for j in (1, 2):
            if not p.awake:
                return
            q = self.target(p, 120)
            if q and (not self.room.gate.blocked or self.dist(p, q) <= 10 or q.pos[1] > 0):
                self.attack(
                    p,
                    q,
                    "hammer/" + str(j),
                    13,
                    4,
                    6,
                    7,
                    "bludgeoning",
                    special="stone",
                    melee=self.dist(p, q) <= 10,
                )
            elif self.room.gate.blocked and self.sight_at(p.pos, p.size, (2, 8), 1, 120):
                self.room.gate.blow(self.dice, self.room.turn, j)
                self.open_passage()
        if not p.awake:
            return
        if self.room.gate.blocked and self.sight_at(p.pos, p.size, (2, 8), 1, 60):
            self.room.gate.shatter(self.dice, self.room.turn, stopped=self.counter(p, "shatter"))
            self.open_passage()
        else:
            near = [q for q in self.party if q.hp and self.sight(p, q, 70)]
            if near:
                self.hostile_area(p, 6, "Shatter", near, 10, self.total("thunder", 7, 8), 19, 2, "thunder")

    def breach(self, p):
        # Once the siege demon is gone, the Mage can use her own
        # ranged attacks against an exposed object. Do not assume
        # that a sword can cut down a large stone door.
        if (
            p.i != "Omina"
            or not self.room.gate.blocked
            or self.enemy[R].hp
            or self.target(p)
            or not self.sight_at(p.pos, p.size, (2, 8), 1, 120)
        ):
            return False
        for j in range(3):
            if not self.room.gate.blocked:
                break
            face = self.roll(f"breach/{j}")
            if face >= 11:
                amount = self.total(f"breach/{j}/force", 6 if face == 20 else 3, 8) + 3
                self.room.gate.apply(amount, max(1, self.tick), "arcane-burst")
            self.record["arcaneDoor"] += 1
        self.open_passage()
        return True

    def enemy_turn(self, p):
        if self.breach(p):
            return
        if p.i != R and self.target(p) is None:
            # Return to the known attack site after the previous target vanished.
            # Reach the hall before looking into the office. No extra free Dash.
            goal = (2, 8) if self.room.gate.blocked else (5, 10)
            self.step_to(p, goal, 5)
            if not p.awake:
                return
            if self.breach(p):
                return
            if not self.target(p):
                if not self.room.gate.blocked or p.pos[1] < 5:
                    self.step_to(p, goal, 5, rush=True)
                return
        super().enemy_turn(p)

    def audit(self):
        super().audit()
        for p in self.party[self.office :]:
            require(
                p.life is self.soldiers[p.i - self.office] and 0 <= p.stock["ammo"] <= self.held_ammo,
                "office drift",
            )
