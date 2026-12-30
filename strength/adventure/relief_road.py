"""The return scroll is already in the pack on the Eastern Pyarados Trail."""

from collections import Counter
from heapq import heappop, heappush
from types import SimpleNamespace

from . import secure_day as day
from . import secure_portal as source
from . import timely_station as timing
from . import timely_trials as trials
from .chain_catalog import require
from .fort_map import FLOOR, neighbours, travel
from .roles_loadout import Member
from .timely_order import Order

PLANS = ("stay", "last", "standard", "first", "together", "reserve")
FIELDS = (
    "safe",
    "dead",
    "joined",
    "slots",
    "home",
    "spentScroll",
    "slot",
    "dispatch",
    "stayed",
    "walk",
    "intercepted",
    "when",
    "actor",
    "roadTrip",
    "carried",
    "dying",
    "saves",
    "militia",
    "militiaDead",
    "agreedInRange",
    "seen",
    "failed",
    "awake",
    "stable",
    "allDown",
    "cost",
    "ready",
    "screened",
)


def trigger(tag, down, standing, hurt, window):
    require(tag in PLANS, "unknown departure")
    if not down or tag == "stay":
        return False
    if tag == "first":
        return True
    if tag == "last":
        return standing == 1
    return down >= 2 or (hurt and timing.leave("standard", False, window))


class FirstLeg(day.CONTROLLERS[day.NORMAL][0]):
    # Only actions observed on the trail may establish an order here.
    plan = source.PLANS["first"]
    tendency = "standard"
    seen = timing.Timing.seen
    option = source.Retreat.option

    def location(self, p, group):
        if all(t.size == 1 for t in group):
            return source.Retreat.location(self, p, group)
        # Map 4.1 includes a Large centaur. The ordinary four-PC
        # assembly search assumed all passengers occupied one square.
        # The same visible part of a footprint must satisfy both tests.
        require(p.size == 1, "unexpected reader")
        if not p.can_move or p.move < 5:
            return None
        occupied = {cell for t in self.present() if t is not p and self.sight(p, t, 120) for cell in t.tiles}
        enemies = {c for e in self.live() if self.sight(p, e, 120) for c in e.tiles}
        queue = [(0, p.pos, p.parity, (p.pos,))]
        costs = {(p.pos, p.parity): 0}
        while queue:
            spent, at, parity, path = heappop(queue)
            if costs[at, parity] != spent:
                continue
            if at not in occupied and all(t is p or self.sight_at(at, 1, t.pos, t.size, 10) for t in group):
                require(
                    travel(self.mode, path, 1, p.parity, floor=self.floor) == (spent, parity),
                    "bad collection",
                )
                return path, spent, parity
            for q, _, _, swept in neighbours(at, 1, self.floor):
                if not enemies.isdisjoint(swept) or not self.sight_at(p.pos, 1, q, 1, p.move):
                    continue
                fee, k = travel(self.mode, (at, q), 1, parity, floor=self.floor)
                if spent + fee <= p.move and spent + fee < costs.get((q, k), p.move + 1):
                    costs[q, k] = spent + fee
                    heappush(queue, (spent + fee, q, k, path + (q,)))
        return None

    def prepare(self, method):
        self.look = method
        self.committed_trip = False
        self.logbook = Counter()
        self.owner_scroll = None if method in ("reserve", "stay") else source.reader(self.team)
        self.witnesses = {
            p.i: Order(p.i) for p in self.team if p.i == self.owner_scroll or source.TELEPORT in p.available
        }
        self.logbook["ready"] = int(bool(self.witnesses))
        self.proof = None

    def turn_start(self, p):
        if p.i in self.witnesses and not self.finished:
            self.witnesses[p.i].start()
        super().turn_start(p)

    def notify(self, p, kind, *a):
        if kind == "cast":
            self.seen(p)
        return super().notify(p, kind, *a)

    def cast(self, p, *a, **kw):
        v = super().cast(p, *a, **kw)
        if v:
            self.seen(p)
        return v

    def walk(self, p, *a, **kw):
        pos = p.pos
        v = super().walk(p, *a, **kw)
        if p.pos != pos:
            self.seen(p)
        return v

    def heal(self, p, *a, **kw):
        self.seen(p)
        return super().heal(p, *a, **kw)

    def attack(self, p, q, *a, **kw):
        self.seen(p, q)
        return super().attack(p, q, *a, **kw)

    def gather(self, p):
        if self.finished or self.look == "stay" or not self.option(p):
            return
        down = [q for q in self.team if not q.hp]
        if (
            not down
            or not timing.visible(self, p, self.team)
            or not any(e.awake and self.sight(p, e, 120) for e in self.live())
        ):
            return
        hurt = timing.severe(self.team)
        window = "none"
        if len(down) == 1 and hurt and self.look not in ("first", "last"):
            window, _ = timing.assess(self, p, down[0], self.team)
        if not trigger(self.look, len(down), 4 - len(down), hurt, window):
            return
        book = self.logbook
        book["seen"] += 1
        # Even an unresponsive companion must be located. Never read
        # a death save to remove a distant member from the planned area.
        if self.look == "together" and not all(h.awake and self.sight(p, h, 120) for h in self.men):
            return
        group = self.team + (self.men if self.look == "together" else [])
        route = (
            ((p.pos,), 0, p.parity)
            if all(self.sight_at(p.pos, 1, q.pos, q.size, 10) for q in group)
            else self.location(p, group)
        )
        if not route:
            book["failed"] += 1
            return
        before = p.move
        carry = p.parity
        planned = [self.tick, p.i, [q.hp for q in self.team], list(p.slots), before, carry, route, window]
        if route[1]:
            book["walk"] += 1
            self.walk(p, route)
        # An intercepted attempt can change HP, visibility and payment.
        spell = self.option(p)
        if not spell or not all(self.sight_at(p.pos, 1, q.pos, q.size, 10) for q in group):
            book["intercepted"] += 1
            return
        require(p.awake and self.owner == p.i and not p.handled, "wrong action")
        participants = [q for q in self.team if not q.life.dead]
        local = [q for q in self.men if q.awake and self.sight(p, q, 10)]
        book["agreedInRange"] = sum(1 << (q.i - 4) for q in local)
        if self.look == "together":
            require(len(local) == 3, "missing volunteer")
            book["militia"] = 7
        self.committed_trip = True
        p.main = False
        book["cost"] += before - p.move
        if spell == "spell":
            require(self.cast(p, source.TELEPORT, 7, "road-exit") == 7, "failed transport")
            book["slot"] = 1
        else:
            require(
                p.i == self.owner_scroll and not self.counter(p, "read-scroll"), "wrong reader or interrupted"
            )
            p.handled = True
            self.notify(p, "cast")
            book["spentScroll"] = 1
        self.passengers = tuple(t.i for t in participants)
        book["dying"] = sum(q.life.dying for q in participants)
        book.update(roadTrip=1, when=self.tick, actor=p.i + 1, carried=len(participants), screened=len(down))
        self.proof = [*planned, p.pos, [q.pos for q in group], self.passengers]
        raise source.Travelled(self)

    def player_turn(self, p):
        if p.i < 4 and p.awake and p.i in self.witnesses:
            self.gather(p)
            if not p.awake:
                return
        super().player_turn(p)

    def home(self):
        require(self.committed_trip and self.owner in self.passengers, "missing operator")
        # Same associated object and agreed safe return as at the fort.
        require(source.resolve(self.dice.rng, "linked") == ("home", [], 0, 0), "unverified target")
        book = self.logbook
        book["militiaDead"] = day.positions(self.men, lambda h: h.life.dead)
        self.party = self.team
        self.room = SimpleNamespace(guards=[SimpleNamespace(hp=1)])
        self.enemy = {}
        self.force = None
        self.floor = FLOOR
        self.finished = "home"
        for i in self.passengers:
            h = self.team[i]
            h.held.clear()
            h.pinned = h.stopped_by = None
            h.pos = source.ARRIVAL[i]
            if h.focus and h.focus[0] != "Bless":
                h.focus = None
        source.Retreat.care(self)
        end = day.observe(self.party, sum(1 << i for i in self.passengers))
        require(not end.open, "unresolved landing")
        for h in self.party:
            h.check()
        book.update(safe=end.safe, dead=end.dead, slots=sum(len(q.used) for q in self.team), home=1)
        return book


def run(method, crew, forms, seed, hero, mode, panel, cost):
    game = FirstLeg(crew, seed, mode, panel)
    for j, card in enumerate(crew):
        game.party[j] = Member(j, game.party[j].pos, card, cost[trials.base.profile.key(card)], forms[j])
    game.team = game.party[:4]
    game.prepare(method)
    try:
        game.play()
    except source.Travelled:
        return game.home(), game.proof
    book = game.logbook
    _, settled = trials.study.settle(game, trials.study.BASE, hero)
    route = trials.study.depart(settled) if settled.finished == "cleared" else None
    book.update(
        stayed=int(settled.finished == "cleared"),
        militia=day.observe(settled.men, 7 if settled.finished == "cleared" else 0).safe,
        militiaDead=day.positions(settled.men, lambda q: q.life.dead),
        awake=sum(p.awake for p in settled.team),
        stable=sum(p.life.stable for p in settled.team),
        allDown=int(settled.finished == "incapacitated"),
    )
    # A reserved scroll is still available at the station.
    after = trials.transfer(settled, crew, hero, seed, panel, route, "standard", False)
    for k in ("safe", "dead", "joined", "slots", "home", "slot", "spentScroll"):
        book[k] = after[k]
    book["dispatch"] = after["active"]
    return book, None
