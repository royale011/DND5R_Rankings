"""One initiative and one ledger for abilities that compete across S1/S2."""

from dataclasses import dataclass, replace

from .abveku import Contact, initiative_load
from .chain_catalog import require
from .militia_aid import Response, Triage
from .militia_hands import COUNTER
from .militia_saves import reserve
from .station_cards import HOLD, PATTERN, WALL, Kit
from .trail_cards import Supply


@dataclass(frozen=True)
class Entry:
    span: str = "55"
    clear: bool = True
    observed: bool = True
    adept: bool = True
    ward: bool = True
    delay: bool = False
    counter: bool = True
    silence: bool = False
    wait_once: bool = False
    disrupt: bool = True
    dome: bool = True
    charged: bool = True
    first_blade: bool = False
    edge: bool = False
    conditional: bool = False
    initial_front: bool = False
    prior: str = "fresh"

    def __post_init__(self):
        require(
            self.span in ("55", "60", "65", "95") and self.prior in ("fresh", "limited", "depleted"),
            "unpriced approach",
        )
        require(
            all(type(v) is bool for k, v in vars(self).items() if k not in ("span", "prior")), "not a switch"
        )


def methods():
    e = Entry()
    return {
        "sight": e,
        "nearLimit": replace(e, span="60"),
        "stepNeed": replace(e, span="60", edge=True, conditional=True),
        "step": replace(e, span="60", edge=True),
        "forward": replace(e, span="60", initial_front=True),
        "blind": replace(e, clear=False),
        "unwarned": replace(e, observed=False),
        "noGrantedWall": replace(e, adept=False),
        "noWall": replace(e, dome=False),
        "reactOnly": replace(e, ward=False),
        "noCounter": replace(e, counter=False),
        "waitOnce": replace(e, wait_once=True),
        "holdReaction": replace(e, silence=True),
        "noDispel": replace(e, disrupt=False),
        "outside": replace(e, span="65"),
        "far": replace(e, span="95"),
        "spent": replace(e, charged=False),
        "limited": replace(e, prior="limited"),
        "depleted": replace(e, prior="depleted"),
        "afterBlades": replace(e, first_blade=True),
        "staged": replace(e, delay=True),
    }


def lineup(team):
    a, g, v, b = team
    return a, Kit(Supply(g), 3, ()), Kit(Supply(v), 1, ()), b


def sequence(kit, dice):
    order = []
    for j, c in enumerate(kit):
        r = dice.d(f"yard/init/{j}")
        if c.origin.advantage:
            r = max(r, dice.d(f"yard/adv/{j}"))
        order.append((-(r + c.origin.aid.hand.dex + c.origin.boost), 1, j))
    # One shared roll for the Glabrezus and one for the seven veterans.
    for j, b in ((4, 10), (5, 6), (6, 7), (7, 9), (8, 3)):
        order.append((-(dice.d(f"yard/init/{j}") + b), 0, j))
    return tuple(j for _, _, j in sorted(order))


class Casts:
    def __init__(self, kit, links, dice, options, order):
        self.opt = options
        self.kit = kit
        self.cards = tuple(c.apply() for c in kit)
        self.hands = tuple(a.hand for a in self.cards)
        self.dice = dice
        people = initiative_load(self.hands, True)
        for p in people:
            if options.prior == "limited":
                p.slots = [int(bool(v) and i < 4) for i, v in enumerate(p.slots)]
                p.pact = 0
            if options.prior == "depleted":
                p.slots = [0] * len(p.slots)
                p.pact = 0
        self.opening = [(len(p.uses), sum(p.slots) + p.pact) for p in people]
        self.s = Contact(people, 0, 0, 0, False)
        self.s.reserve = reserve(self.cards, "normal")
        self.t = Triage(
            self.s, self.cards, {"links": links}, dice, Response(order=tuple(j for j in order if j < 4))
        )
        self.ward = self.author = None
        self.rank = self.dc = 0
        self.attempts = self.held = self.released = self.resisted = self.hits = self.lost = self.stripped = 0
        self.countered = self.tried = self.extra = self.observed = 0
        self.free = set()
        self.stone_answers = self.stone_stops = 0
        self.stone_source = None
        self.consequences = 0
        self.enemy_casts = 0

    def fall(self):
        if self.ward:
            self.ward = self.author = None
            self.lost += 1

    def wound(self, i, damage, key):
        p = self.s.people[i]
        p.harm(damage)
        if not damage or i != self.author:
            return
        if not p.hp:
            self.fall()
            return
        dc = min(30, max(10, damage // 2))
        self.hits += 1
        if self.dice.d(key + "/maintain") + self.t.save(i, "con_save") < dc:
            self.fall()

    def ready(self, i):
        c = self.cards[i]
        p = self.s.people[i]
        if not p.reaction or self.t.disabled() >> i & 1 or c.counter is None:
            return False
        if c.price == "slot":
            return p.price(3) is not None
        if self.opt.prior == "depleted" or i in self.free:
            return False
        return c.price == "leyline" or c.price == "fragments" and c.fragments >= 2

    def stop(self, key, range_, bonus, *, siege=False):
        # A limited alternative: observe one visible courtyard casting.
        # No knowledge of the spell, its victim or any future casting.
        if not siege:
            self.enemy_casts += 1
            if self.opt.wait_once and self.enemy_casts == 1:
                return False
        if not self.opt.counter or (siege and not self.opt.clear) or (not siege and self.opt.silence):
            return False
        for i, c in enumerate(self.cards):
            p = self.s.people[i]
            if c.counter is None or range_[i] > 60 or not p.reaction or self.t.disabled() >> i & 1:
                continue
            if c.price == "slot":
                if not p.spend(COUNTER, 3, reaction=True):
                    continue
            else:
                if c.price == "rage" or i in self.free or self.opt.prior == "depleted":
                    continue
                if c.price == "fragments" and c.fragments < 2:
                    continue
                require(c.price in ("leyline", "fragments"), "unverified counter")
                p.reaction = False
                self.free.add(i)
                self.extra += 1
            self.observed |= 1 << i
            self.tried += 1
            prevented = (
                max(self.dice.d(key + "/counter/a"), self.dice.d(key + "/counter/b")) + bonus < 13 + c.counter
            )
            self.countered += prevented
            # A visible gesture coinciding with a spell cut short. Only
            # the explicit consequence-control panel reads this signal.
            if prevented:
                self.consequences |= 1 << i
            if siege:
                self.stone_source = i
                self.stone_answers += 1
                self.stone_stops += prevented
            return prevented
        return False

    def control(self, i, reach):
        if self.ward or not (self.opt.observed and self.opt.clear and self.opt.ward) or self.opt.delay:
            return
        p = self.s.people[i]
        known = dict(self.kit[i].controls)
        for spell, minimum, distance in ((WALL, 5, 120), (PATTERN, 3, 120), (HOLD, 5, 90)):
            if spell not in known or reach > distance:
                continue
            if spell == WALL and (not self.opt.dome or self.kit[i].adept and not self.opt.adept):
                continue
            if not p.spend(spell, minimum):
                continue
            self.attempts += 1
            self.observed |= 1 << i
            dc = known[spell]
            if spell != WALL and max(self.dice.d(f"yard/control/{i}/{j}") for j in (0, 1)) + 9 >= dc:
                self.resisted += 1
                return
            self.ward, self.author, self.rank, self.dc = spell, i, p.uses[-1][1], dc
            self.held += 1
            if spell in (HOLD, PATTERN):
                self.consequences |= 1 << i
            return

    def dispel(self, wing, reach):
        if not self.opt.disrupt or self.ward not in (HOLD, PATTERN):
            return False
        key = f"yard/dispel/{wing}"
        if not self.stop(key, reach, 9) and (
            self.rank <= 3 or self.dice.d(key + "/check") + 4 >= 10 + self.rank
        ):
            self.ward = self.author = None
            self.stripped += 1
        return True

    def slots(self):
        amount = 0
        for p, (before, left) in zip(self.s.people, self.opening, strict=True):
            used = len(p.uses) - before
            require(p.pact + sum(p.slots) == left - used, "unpaid slot")
            amount += used
        return amount
