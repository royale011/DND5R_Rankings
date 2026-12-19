"""A conditional evacuation from the station. No one predicts the commander's fate."""

from collections import Counter
from dataclasses import dataclass
from heapq import heappop, heappush
from types import SimpleNamespace

from .chain_catalog import require
from .fort_map import neighbours, travel
from .roles_rescue import controllers
from .secure_day import NORMAL, observe, positions
from .secure_station import Finish


@dataclass(frozen=True)
class Escape:
    # All walking PCs prearrange one destination and agree on the signal.
    # Any scroll is requested and retained from the departure briefing.
    scroll: bool = False
    spells: bool = True
    gather: bool = False
    familiar: str = "linked"
    trigger: str = "two"
    permit: bool = True
    verbal: bool = True
    retry: bool = False

    def __post_init__(self):
        require(
            self.trigger in ("two", "one", "last", "wounded")
            and self.familiar in ("linked", "familiar", "once"),
            "unspecified return",
        )


PLANS = {
    "stay": Escape(spells=False),
    "keep": Escape(gather=True),
    "keepStay": Escape(spells=False),
    "keepBoth": Escape(gather=True, scroll=True),
    "stationary": Escape(),
    "step": Escape(gather=True),
    "decline": Escape(gather=True, permit=False),
    "read": Escape(scroll=True, gather=True, spells=False),
    "both": Escape(scroll=True, gather=True),
    "quiet": Escape(scroll=True, gather=True, verbal=False),
    "retry": Escape(scroll=True, gather=True, retry=True),
    "quietFirst": Escape(scroll=True, gather=True, verbal=False, trigger="one"),
    "keepQuiet": Escape(scroll=True, gather=True, verbal=False),
    "known": Escape(scroll=True, gather=True, permit=False),
    "familiar": Escape(scroll=True, gather=True, familiar="familiar"),
    "once": Escape(scroll=True, gather=True, familiar="once"),
    "last": Escape(scroll=True, gather=True, trigger="last"),
    "first": Escape(scroll=True, gather=True, trigger="one"),
    "hurt": Escape(scroll=True, gather=True, trigger="wounded"),
}
TELEPORT = "Teleport"
SCROLL_CLASSES = ("Bard", "Sorcerer", "Wizard")
ARRIVAL = ((0, 2), (1, 2), (0, 3), (1, 3))


def resolve(rng, kind):
    # XPHB Teleport: repeated mishaps precede the actual arrival.
    bad, near, far = {"linked": (0, 0, 0), "familiar": (5, 13, 24), "once": (43, 53, 73)}[kind]
    losses = []
    for j in range(128):
        v = rng.number(f"home/arrival/{j}", 100)
        if v <= bad:
            losses.append(rng.dice(f"home/mishap/{j}", 3, 10))
            continue
        if v <= near:
            return "similar", losses, 0, 0
        if v <= far:
            return "off", losses, rng.dice("home/offset", 2, 12), rng.number("home/compass", 8)
        return "home", losses, 0, 0
    raise ValueError("unresolved Teleport roll")


def reader(crew):
    """Use only positively identified full 13th-level native spell lists in this control."""
    qualified = [i for i, p in enumerate(crew) if any(p.level(c) == 13 for c in SCROLL_CLASSES)]
    # Pick before seeing the road; retain the selected person even if left behind.
    # Put the scroll with a qualified ally who has no paid Teleport first.
    return min(qualified, key=lambda i: (TELEPORT in crew[i].available, -crew[i].saves[2], i), default=None)


def trigger(policy, group):
    down = sum(not p.hp for p in group)
    half = sum(p.hp * 2 <= p.life.maximum for p in group)
    return {
        "one": down >= 1,
        "two": down >= 2,
        "wounded": down >= 2 or down >= 1 and half >= 3,
        "last": down >= 1 and sum(bool(p.hp) for p in group) == 1,
    }[policy.trigger]


class Travelled(Exception):
    """Terminal event for the combat branch, not a free second initiative."""


class Retreat(Finish, controllers(NORMAL)[1]):
    def attach(self, game, departure, order, flight):
        self.owner_scroll = reader(game.team) if self.plan.scroll else None
        self.logbook = Counter(
            scrollOffered=int(self.plan.scroll),
            issued=int(self.owner_scroll is not None),
            carrierTravels=int(self.owner_scroll in departure.walking),
        )
        self.committed_trip = False
        super().attach(game, departure, order, flight)
        self.logbook["arrivedWithSeven"] = int(
            any(t.active and TELEPORT in t.available and t.slot(7) for t in self.party[:4])
        )
        self.logbook["canCast"] = int(any(self.option(t) for t in self.party[:4]))

    def option(self, p):
        if not p.awake or p.rage or p.silenced or p.i >= 4 or self.committed_trip:
            return None
        if self.plan.spells and TELEPORT in p.available and p.slot(7):
            return "spell"
        if self.owner_scroll == p.i:
            return "scroll"

    def location(self, p, group):
        if all(self.sight(p, t, 10) for t in group):
            return (p.pos,), 0, p.parity
        if not self.plan.gather or not p.can_move or p.move < 5:
            return None
        visible = [e for e in self.live() if e.awake and self.sight(p, e)]
        reserved = tuple(
            sorted(set(self.civilians) | {c for q in self.present() if q is not p for c in q.tiles})
        )
        blocked = {t for q in visible for t in q.tiles}
        # Only positions within ten feet of every known companion and within
        # currently visible floor. Never route through an observed enemy.
        queue = [(0, p.pos, p.parity, (p.pos,))]
        costs = {(p.pos, p.parity): 0}
        while queue:
            spent, at, parity, path = heappop(queue)
            if spent != costs[at, parity]:
                continue
            if at not in reserved and all(t is p or self.sight_at(at, 1, t.pos, 1, 10) for t in group):
                require(
                    travel(self.mode, path, 1, p.parity, floor=self.floor) == (spent, parity),
                    "unpriced approach",
                )
                return path, spent, parity
            for q, _, _, swept in neighbours(at, 1, self.floor):
                if not blocked.isdisjoint(swept) or not self.sight_at(p.pos, 1, q, 1, p.move):
                    continue
                dc, phase = travel(self.mode, (at, q), 1, parity, floor=self.floor)
                value = spent + dc
                if value <= p.move and value < costs.get((q, phase), p.move + 1):
                    costs[q, phase] = value
                    heappush(queue, (value, q, phase, path + (q,)))
        return None

    def proposal(self, p):
        option = self.option(p)
        if not option:
            return None
        crew = [t for t in self.party[:4] if t.active]
        if not (self.live() and trigger(self.plan, crew)):
            return None
        if not all(self.sight_at(p.pos, 1, t.pos, 1, 120) and t.vanish is None for t in crew):
            return None
        if not any(q.awake and self.sight(p, q, 120) for q in self.live()):
            return None
        self.logbook["pressure"] += 1
        group = [t for t in crew if not t.life.dead]
        if not self.plan.permit and any(not t.awake for t in group):
            return None
        route = self.location(p, group)
        if not route:
            self.logbook["position"] += 1
            return None
        if route[1]:
            self.logbook["approach"] += 1
            self.walk(p, route)
        # A reaction during movement may exhaust this turn's one slotted
        # casting. Reprice the actual source, not just its truth value.
        now = self.option(p)
        if not now or any(not self.sight(p, t, 10) for t in group):
            self.logbook["stopped"] += 1
            return None
        if option != now:
            require((option, now) == ("spell", "scroll") and p.spent, "unexpected source swap")
            self.logbook["switched"] = 1
        return now, tuple(q.i for q in group)

    def player_turn(self, p):
        began = p.awake
        offer = self.proposal(p) if p.i < 4 and began else None
        if began and not p.awake:
            return
        if offer:
            source, ids = offer
            self.committed_trip = True
            self.logbook["previouslyDown"] = sum(not self.party[i].hp for i in ids)
            self.logbook["attempt"] += 1
            self.logbook["travellers"] = len(ids)
            self.logbook["actor"] = p.i + 1
            self.logbook["when"] = self.tick - self.start
            p.main = False
            if source == "spell":
                charge = self.cast(p, TELEPORT, 7, "evacuate")
                require(charge in (-1, 7), "unpaid exit")
                self.logbook["slot"] = int(charge == 7)
            else:
                require(p.i == self.owner_scroll and not p.handled, "unowned scroll")
                p.handled = True
                charge = 1
                if self.plan.verbal:
                    self.notify(p, "cast")
                    charge = -1 if self.counter(p, "read-scroll") else 1
                self.logbook["spentScroll"] = int(charge == 1)
            if charge > 0:
                self.passengers = ids
                raise Travelled(self)
            self.logbook["interrupted"] += 1
            if self.plan.retry and self.logbook["attempt"] == 1:
                self.committed_trip = False
            if p.awake and p.bonus:
                self.aid_allies_bonus(p)
            return
        return super().player_turn(p)

    def landing(self):
        # This landing is a condition: four clear adjacent cells and a
        # quiet return site if on target. Do not infer safety when off course.
        place, packets, miles, compass = resolve(self.dice.rng, self.plan.familiar)
        self.logbook.update({place: 1, "miles": miles, "direction": compass, "mishaps": len(packets)})
        crew = self.party[:4]
        self.party = crew
        self.room = SimpleNamespace(guards=[SimpleNamespace(hp=1)])
        self.enemy = {}
        self.pending = []
        self.force = None
        self.civilians = []
        self.finished = "home"
        for p in crew:
            if p.i not in self.passengers:
                continue
            p.held.clear()
            p.pinned = p.stopped_by = None
            p.pos = ARRIVAL[p.i]
            if p.focus and p.focus[0] != "Bless":
                p.focus = None
        for j, n in enumerate(packets):
            for i in self.passengers:
                p = crew[i]
                if not p.life.dead:
                    self.damage(p, n, f"transit/{j}/{i}", "force")
        if place == "home":
            self.care()
        for q in crew:
            q.check()
        return place

    def care(self):
        # Complete the caster's turn and then continue the visible cyclic
        # initiative. Treatment is restricted to the actual arrivals.
        order = [uid for _, _, uid in self.order if uid in self.passengers]
        require(
            len(order) == len(set(order)) == len(self.passengers) and self.owner in order, "lost passenger"
        )
        self.turn_end(self.party[self.owner])
        suffix = order[order.index(self.owner) + 1 :]
        for j in range(13):
            self.tick += int(j > 0)
            lineup = order if j else suffix
            self.unplayed = set(lineup)
            for i in lineup:
                self.unplayed.discard(i)
                p = self.party[i]
                if p.life.dead:
                    continue
                self.owner = i
                for q in self.party:
                    q.spent = False
                self.turn_start(p)
                if p.life.dying:
                    p.life.death_save(self.roll("arrival-save"), self.aura(p))
                    self.logbook["saves"] += 1
                if p.awake:
                    p.main = True
                    self.aid_allies(p)
                self.turn_end(p)
            if not any(self.party[i].life.dying for i in order):
                return
        raise ValueError("unresolved arrival")


def frame(f, game, arrived=False):
    if f:
        party = f.party[:4]
        delay = positions(party, lambda p: not p.active)
        safe = 15 if f.finished == "cleared" else delay
        if arrived:
            safe |= sum(1 << p for p in f.passengers)
        last = observe(party, safe)
    else:
        party = game.team
        last = observe(party, 15 if game.finished == "cleared" else 0)
    return last, sum(len(t.used) for t in party)


def run(game, crew, hero, seed, panel, departure, method, *, behaviour=Retreat):
    from .relay_station import resume

    rule = PLANS[method]
    controller = type("Journey", (behaviour,), {"plan": rule})
    try:
        r, f = resume(game, crew, hero, seed, panel, departure, controller=controller)
        fate, slots = frame(f, game)
        joined = r["joined"]
    except Travelled as trip:
        f = trip.args[0]
        f.logbook["pendingAtDeparture"] = sum(t.life.dying for t in f.party[:4])
        land = f.landing()
        fate, slots = frame(f, game, land == "home")
        joined = 0
    book = f.logbook
    require(
        book["slot"] + book["spentScroll"] == book["home"] + book["similar"] + book["off"]
        and book["attempt"] == book["interrupted"] + book["slot"] + book["spentScroll"]
        and book["attempt"] <= 1 + int(rule.retry)
        and book["spentScroll"] <= book["carrierTravels"]
        and not (joined and book["home"]),
        "invalid passage",
    )
    book.update(
        safe=fate.safe,
        dead=fate.dead,
        joined=joined,
        slots=slots,
        active=1,
        ownSlot=int(book["actor"] == hero + 1 and book["slot"]),
        ownScroll=int(book["actor"] == hero + 1 and book["spentScroll"]),
    )
    return book
