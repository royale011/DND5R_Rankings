"""Field resurrection in a cleared L27. Neither a free diamond nor a fresh party.

Revivify runs on initiative, not time since the encounter ended. One
declared stone is on one person's card, and can be handed over at reach.
The hour-long cast can only begin at an uninterrupted, known pause.
"""

from dataclasses import dataclass
from functools import lru_cache

from .burden_sheets import kit
from .chain_catalog import require
from .choice_battle import MOUTH
from .choice_climb import LUGGAGE
from .fort_map import between, ray, shortest, travel
from .reclaim_scene import dead, settle, stable
from .relay_rescue import Moment, Raised, penalize
from .rescue_targets import Casualty

QUICK = "Revivify"
LONG = "Raise Dead"


@dataclass(frozen=True)
class Kit:
    diamond: int = 0
    divine: bool = True
    accept: bool = True
    hour: bool = True
    reserve: bool = False

    def __post_init__(self):
        require(
            type(self.diamond) is int
            and self.diamond in (0, 300, 500)
            and all(type(v) is bool for v in (self.divine, self.accept, self.hour, self.reserve)),
            "unknown provisions",
        )


@lru_cache(None)
def wealth(name):
    sheet = kit(name, 13)
    return sheet["unissuedCp"], sheet["normal100"] - sheet["load100"]


def allocate(game, price):
    """Known before entry. An available market is a control, not granted loot."""
    if not price:
        return None
    eligible = []
    for p in game.party:
        gold, free = wealth(p.name)
        held = sum(w for w, i in zip(LUGGAGE, game.bags, strict=True) if i == p.i)
        if gold >= 100 * price and free >= held + 10:
            # A cleric can use the larger stone after the minute.
            eligible.append((not (price == 500 and p.level("Cleric") >= 9), QUICK not in p.available, p.i))
    require(eligible, "no affordable stone")
    return min(eligible)[-1]


def touch(game, p, q):
    if p is q:
        return True
    if game.regrouped:
        return game.dist(p, q) <= 5
    return between(game.mode, p.pos, 1, q.pos, 1) <= 5 and ray(p.pos, q.pos, MOUTH) is not None


def approach(game, p, target):
    if touch(game, p, target):
        return True
    blocked = tuple(t.pos for t in game.party if t not in (p, target))
    path = shortest(game.mode, p.pos, 1, target.pos, 1, 5, (), blocked, 0, 120, floor=MOUTH)
    if not path or not p.can_move:
        return False
    route = path[0]
    room = p.speed - (p.speed // 2 if p.life.prone else 0)
    p.life.prone = False
    advance = p.pos
    for j in range(1, len(route)):
        if travel(game.mode, route[: j + 1], floor=MOUTH)[0] > room:
            break
        if route[j] not in blocked:
            advance = route[j]
    p.pos = advance
    return touch(game, p, target)


def revive(q, long):
    require(q.life.dead, "not a death")
    q.life = (Raised if long else Casualty)(q.life.maximum, 1, False, character=True)
    q.life.prone = True
    q.dead_at = None
    if long:
        penalize(q)
        h = q.aid.hand
        if h.entry.casting is not None:
            h = h._replace(entry=h.entry._replace(casting=h.entry.casting - 4))
            q.aid = q.aid._replace(hand=h)
        q.h = h


def opportunities(order, last, now):
    """Finish only the unplayed suffix, then use the actual initiative."""
    for rnd in range(now, now + 15):
        for j, i in enumerate(order):
            moment = Moment(rnd, j)
            if isinstance(i, int) and moment > last:
                yield moment, i


class Aid:
    def __init__(self, game, rule):
        self.rule = rule
        self.owner = allocate(game, rule.diamond)
        self.first = self.owner
        self.claimed = None
        self.divine = {p.i for p in game.party if rule.divine and p.level("Cleric") >= 10}
        self.actions = []
        self.transfers = []
        self.walked = 0
        self.waited = 0
        self.missed = set()
        self.next = getattr(game, "previous", None)
        for p in game.party:
            if p.level("Cleric") == 13:
                # All eight signed, full preparations include it. The original
                # combat-only projection drops this hour-long spell.
                p.available.add(LONG)

    def use(self, game, p, q, now, *, quick, divine):
        require(
            p.awake
            and p.main
            and not p.rage
            and not p.spent
            and self.rule.accept
            and touch(game, p, q)
            and q.life.dead,
            "no legal touch",
        )
        loss = game.deaths[q.i]
        require(
            loss <= now and (loss.timely(now) if quick else now.rnd - loss.rnd <= 10 * 24 * 600),
            "outside window",
        )
        method = QUICK if quick else LONG
        rank = 0
        if divine:
            require(p.i in self.divine, "double intervention")
            self.divine.remove(p.i)
        else:
            require(
                self.owner == p.i
                and self.rule.diamond >= (300 if quick else 500)
                and (quick or self.rule.hour),
                "missing component",
            )
            rank = p.pay(method, 3 if quick else 5)
            require(rank > 0, "missing preparation or spell slot")
            self.owner = None
        p.main = False
        self.actions.append((now.rnd, now.order, p.i, q.i, method, rank, loss.rnd, loss.order))
        game.tick = now.rnd
        revive(q, not quick)
        p.check()

    def act(self, game, p, now, *, late):
        p.spent = False
        p.main = True
        intervention = p.i in self.divine
        can_pay = (
            self.owner is not None
            and self.claimed in (None, p.i)
            and (
                self.rule.diamond >= 500 and self.rule.hour and LONG in p.available and p.slot(5)
                if late
                else QUICK in p.available and p.slot(3)
            )
        )
        if not intervention and not can_pay:
            return False
        targets = [t for t in game.party if t.life.dead]
        if not targets:
            return False
        # Restore a second rescuer first, then the nearest expiring window.
        # No information about the next room's dice is consulted.
        targets.sort(key=lambda q: (q.i not in self.divine, game.deaths[q.i], q.i))
        q = next((t for t in targets if game.deaths[t.i].timely(now)), None)
        if not q and not (intervention or late):
            self.missed.add(p.i)
            return False
        quick = q is not None
        q = q or targets[0]
        use_divine = intervention and not (
            self.rule.reserve and can_pay and self.owner == p.i and (quick or late)
        )
        if not use_divine and self.owner != p.i:
            donor = game.party[self.owner]
            if approach(game, p, donor):
                self.transfers.append((now.rnd, now.order, donor.i, p.i))
                self.owner = p.i
                self.claimed = p.i
            # Taking it from a pack uses this action. Never double spend it.
            p.main = False
            return True
        if not approach(game, p, q):
            self.walked += 1
            return True
        if late and not use_divine:
            require(
                not quick
                and not p.focus
                and game.traps_over
                and not stable(game)
                and not any(t.life.dying for t in game.party),
                "interrupted cast",
            )
            # Ten rounds/minute. The starting turn counts, no rest or
            # simultaneous actions during concentration.
            now = Moment(now.rnd + 599, now.order)
        self.use(game, p, q, now, quick=quick, divine=use_divine)
        return True

    def turns(self, game, *, late):
        for now, i in opportunities(game.order, self.next, game.tick):
            if not dead(game):
                break
            p = game.party[i]
            if not p.awake or p.rage:
                continue
            if self.act(game, p, now, late=late):
                self.next = now
                game.tick = max(game.tick, now.rnd)
                if game.tick > now.rnd:
                    self.next = Moment(game.tick, now.order)
                    break

    def run(self, game):
        require(self.next is not None, "missing initiative checkpoint")
        if not self.rule.accept or not game.traps_over or any(p.life.dying for p in game.party):
            return
        self.turns(game, late=False)
        if stable(game) and dead(game):
            self.waited = settle(game)
        if dead(game) and (
            self.waited or (self.rule.hour and self.rule.diamond >= 500 and self.owner is not None)
        ):
            # No late action can go backwards to catch an expired window.
            game.tick = max(game.tick, max(game.deaths[i].rnd + 10 for i in game.deaths))
            self.next = Moment(game.tick, len(game.order) - 1)
            self.claimed = None
            self.turns(game, late=True)
            if self.actions and self.actions[-1][4] == LONG and self.actions[-1][5]:
                self.turns(game, late=True)
        require(
            len({a[3] for a in self.actions}) == len(self.actions)
            and sum(bool(a[5]) for a in self.actions) <= int(bool(self.rule.diamond)),
            "reused rescue",
        )
        if self.actions:
            game.advance()
