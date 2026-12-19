"""Account for the rendezvous, split duty, actual Sending Stone and limited recovery."""

from collections import Counter
from copy import copy
from dataclasses import dataclass

from .chain_catalog import require
from .fort_map import between, cells, ray
from .landro_return import Stream
from .watch_carry import carry, ledger, regroup
from .watch_recovery import Care
from .watch_support import exact_walk, muster
from .watch_trail import ZERO


@dataclass
class Departure:
    walking: tuple
    reserved: tuple
    patrol: tuple
    courier: int | None
    handoff: int
    rounds: int
    state: str

    @property
    def ready(self):
        return self.state == "march"


def approach_cost(game, q, person):
    from .fort_map import shortest

    plan = shortest(game.mode, q.pos, q.size, person.pos, person.size, 5, limit=160, floor=game.floor)
    return None if not plan else plan[1]


def destination(i):
    return ((-1, ZERO + 13), (0, ZERO + 14), (-1, ZERO + 14), (0, ZERO + 13))[i]


def depart(g, *, split=True):
    """The stone is in seat zero's pack from the briefing, never conjured at S3."""
    ready = tuple(q.i for q in g.team if q.awake)
    unable = tuple(q.i for q in g.team if not q.awake)
    stable = [q for q in g.party if q.life.stable]
    helpers = [t for t in g.men if t.awake]
    require(g.finished == "cleared" and not any(t.life.dying for t in g.party), "unsettled")

    def stop(key):
        return Departure((), (), (), None, 0, 0, key)

    if not ready:
        return stop("noWalker")
    if not split and unable:
        return stop("split")
    if any(t.hp and not t.awake for t in g.team):
        return stop("disabled")
    assigned = []
    guard_time = 0
    # One position can cover two casualties only if both are actually
    # within reach at that position. An assigned watcher cannot go ahead.
    waiting = stable or ([g.team[unable[0]]] if unable else [])
    taken = {tile for q in stable for tile in q.tiles}
    while waiting:
        people = [t for t in helpers if t.i not in assigned]
        if not people and len(ready) > 1:
            people = [g.team[k] for k in ready]
        if not people:
            return stop("unattended")
        candidates = []
        for h in people:
            q = waiting[0]
            for x in range(q.pos[0] - h.size, q.pos[0] + q.size + 1):
                for y in range(q.pos[1] - h.size, q.pos[1] + q.size + 1):
                    loc = (x, y)
                    if not set(cells(loc, h.size)) <= g.floor - taken:
                        continue
                    covered = tuple(
                        c.i
                        for c in waiting
                        if between(g.mode, loc, h.size, c.pos, c.size) <= 5
                        and any(
                            ray(here, there, g.floor) is not None
                            for here in cells(loc, h.size)
                            for there in c.tiles
                        )
                    )
                    if q.i not in covered:
                        continue
                    steps = exact_walk(g.mode, g.floor, h.pos, h.size, loc)
                    if steps is not None:
                        turns = (steps + h.speed - 1 + h.speed // 2 * int(h.life.prone)) // h.speed
                        candidates.append((-len(covered), turns, h.i, loc, covered))
        if not candidates:
            return stop("unattended")
        _, lag, person, spot, covered = min(candidates)
        taken.update(cells(spot, g.party[person].size))
        waiting = [q for q in waiting if q.i not in covered]
        assigned.append(person)
        guard_time = max(guard_time, lag)
        ready = tuple(k for k in ready if k != person)
    if not split and len(ready) != 4:
        return stop("split")
    assigned = tuple(assigned)
    patrol = tuple(h.i for h in helpers if h.i not in assigned and h.stun is None)
    # Keep physical slots fixed. No teleporting a party member from the
    # watch detail to fill a vacancy near the station.
    travel = regroup(g)
    if travel is None:
        return stop("unreachable")
    support = copy(g)
    support.men = [t if t.i in patrol else copy(t) for t in g.men]
    for t in support.men:
        if t.i not in patrol:
            t.active = False
    lag = muster(support)
    if lag is None:
        return stop("unreachable")
    courier = 0
    if courier not in ready:
        opts = []
        holder = g.team[0]
        for k in ready:
            q = g.team[k]
            outward = approach_cost(g, q, holder)
            if outward is None:
                continue
            # Visit the fallen owner and then resume the same march.
            # The round trip back to one's original spot is a paid bound.
            back = exact_walk(g.mode, g.floor, q.pos, 1, destination(k))
            if back is None:
                continue
            steps = back + outward * 2 + q.speed // 2 * int(q.life.prone)
            opts.append(((steps + q.speed - 1) // q.speed + 1, k))
        if not opts:
            return stop("missingStone")
        hand, courier = min(opts)
        travel = max(travel, hand)
    return Departure(
        ready, assigned, patrol, courier, int(courier != 0), max(travel, lag, guard_time), "march"
    )


class Rest(Care):
    def __init__(self, actors, seed):
        require(actors and all(p.awake for p in actors), "absent caster")
        self.crew = actors
        self.rng = Stream(seed)
        self.count = Counter()
        self.rounds = 0
        self.targets = set()
        self.used_by = set()
        self.hd = {q.i: len(q.profile.dice) if hasattr(q, "profile") else 13 for q in actors}

    def rest(self, q):
        if not hasattr(q, "profile"):
            return super().rest(q)
        from .relay_profile import recover

        return recover(self, q)

    def ordinary(self):
        # Six rounds at most, one paid recovery per actor per turn.
        # Protect high slots and at least five points of Lay on Hands.
        for turn in range(6):
            spent = False
            for q in self.crew:
                q.spent = False
                low = [h for h in self.crew if h.hp * 2 <= h.life.maximum]
                if not low:
                    break
                wanted = min(low, key=lambda h: (h.hp / h.life.maximum, h.i))
                if q in low and q.stock["wind"]:
                    q.debit("wind")
                    self.count["wind"] += 1
                    self.heal(q, q.level("Fighter") + self.rng.number(f"after/wind/{turn}/{q.i}", 10))
                elif q.stock["lay"] > 5:
                    paid = min(q.stock["lay"] - 5, wanted.life.maximum * 3 // 4 - wanted.hp)
                    q.debit("lay", paid)
                    self.heal(wanted, paid)
                    self.count["lay"] += paid
                else:
                    name = next((key for key in ("Cure Wounds", "Healing Word") if key in q.available), None)
                    if not name or not 0 < q.slot(1) <= 3:
                        continue
                    rank = q.pay(name, 1)
                    dice = 8 if name == "Cure Wounds" else 4
                    modifier = q.card.dc - 13 if dice == 8 else q.aid.heal
                    require(rank >= 1 and modifier is not None, "unknown healing modifier")
                    amount = self.rng.dice(f"after/{name}/{turn}/{q.i}", 2 * rank, dice)
                    self.heal(wanted, amount + modifier)
                    self.count["careSlots"] += 1
                spent = True
            if not spent:
                break
            self.rounds += 1
        for q in self.crew:
            q.spent = False
            q.check()

    def treat(self, policy):
        require(policy in ("urgent", "treat", "prayer"), "unknown plan")
        if policy == "prayer" and any(q.hp * 2 <= q.life.maximum for q in self.crew):
            priest = next((q for q in self.crew if q.divine and q.level("Cleric") == 13), None)
            if priest is not None:
                self.prayer(priest)
                priest.divine -= 1
        if policy != "urgent":
            self.ordinary()
        return self


def assemble(g, departure, seed, policy):
    require(departure.ready and departure.courier in departure.walking, "no messenger")
    team = [carry(p) for p in g.team]
    for q, old in zip(team, g.team, strict=True):
        require(ledger(q) == ledger(old), "resource drift")
        q.active = q.i in departure.walking
        q.handled = False
    service = Rest([q for q in team if q.active], seed).treat(policy)
    require(
        sum(q.divine for q in team) + g.review["divine"] + service.count["prayer"]
        == sum(q.level("Cleric") == 13 for q in team),
        "divine intervention twice",
    )
    return team, service
