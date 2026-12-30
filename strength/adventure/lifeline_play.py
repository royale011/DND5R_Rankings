"""The same choice boundary is reused for deciding and for testing a missed opportunity."""

from dataclasses import astuple, dataclass

from . import lifeline_choice as policy
from . import lifeline_map as board
from . import lifeline_sight as sight
from . import lifeline_trip as trip
from . import relief_patrol as patrol
from . import relief_road as road
from . import timely_station as station
from .chain_catalog import require
from .secure_portal import Travelled
from .validation import digest


@dataclass(frozen=True)
class Plan:
    style: str = "measured"
    agreement: bool = True
    prepare_spell: bool = False
    proactive: bool = False
    test: str = ""
    partial: bool = True


PLANS = {
    "stand": Plan(test="stand", agreement=False),
    "unanswered": Plan(agreement=False),
    "waitAlone": Plan(agreement=False, test="postpone"),
    "last": Plan(style="fixed", agreement=False),
    "respond": Plan(),
    "wait": Plan(test="postpone"),
    "early": Plan(style="early"),
    "late": Plan(style="late"),
    "declared": Plan(style="public"),
    "unseen": Plan(style="noOrder"),
    "harm": Plan(style="impact"),
    "single": Plan(style="noBackup"),
    "noCare": Plan(style="noAid"),
    "all": Plan(partial=False),
    "ready": Plan(prepare_spell=True),
    "prepay": Plan(prepare_spell=True, proactive=True),
}

TRIGGERS = ("damage", "control", "last", "narrow", "crossing", "together", "wait", "care", "handoff", "ready")
CHECKS = ("closed", "operator", "person", "split", "recovered", "cleared", "unsettled")


def event(g, p, view, leg, helping, joining):
    # Retain the exact resources and observations. No later roll appears here.
    return [
        g.tick,
        p.i,
        [t.hp for t in g.team],
        list(p.slots),
        p.move,
        p.parity,
        leg.route,
        list(leg.escort),
        astuple(view),
        helping,
        joining,
        [h.pos for h in g.team],
        g.owner_scroll,
    ]


class Battle(sight.Watch, patrol.Call, patrol.After):
    def sight_at(self, a, n, b, m, limit):
        if self.floor == board.TRACK:
            return board.view(self.mode, a, n, b, m, limit)
        return super().sight_at(a, n, b, m, limit)

    def prepare(self, method):
        self.rules = PLANS[method]
        self.style = self.rules.style
        self.prepare_spell = self.rules.prepare_spell
        self.proactive = self.rules.proactive
        self.yes = set()
        self.held_spell = None
        self.record_sight()
        super().prepare("standard")
        self.book = self.logbook
        self.book["capable"] = self.book.pop("ready")
        self.receipt = {}
        self.signal = None
        self.probe = None
        self.delay = None
        self.locked = False

    def turn_start(self, p):
        if self.held_spell and p.i == self.held_spell[0]:
            trip.clear_pending(self, "expired")
        super().turn_start(p)

    def round_turn(self, uid):
        trip.check_focus(self)
        if self.delay and uid == self.delay[1]:
            self.locked = True
        super().round_turn(uid)
        if self.locked and self.delay:
            self.delay = None
            self.locked = False
            if not self.book["retry"]:
                self.receipt["later"] = "operator"
        trip.check_focus(self)

    def walk(self, p, *a, **kw):
        start = p.pos
        result = super().walk(p, *a, **kw)
        if self.held_spell and p.pos != start and p.i == self.owner:
            trip.release_on_move(self, p)
        return result

    def player_turn(self, p):
        if p.i >= 4:
            return super().player_turn(p)
        if self.finished or self.committed_trip:
            return super(road.FirstLeg, self).player_turn(p)
        if self.delay and not p.awake and self.locked:
            self.receipt["readerDown"] = True
        if p.awake and self.option(p) and (self.gather(p) or not p.awake):
            return
        return super(road.FirstLeg, self).player_turn(p)

    def ask(self, p):
        if self.signal is not None or not self.rules.agreement:
            return
        if p.silenced or not all(h.awake and self.sight(p, h, 60) for h in self.men):
            return
        self.signal = p.i
        self.yes = {t.i for t in self.men}
        self.book["signal"] = self.tick
        self.receipt["call"] = [self.tick, p.i, p.pos, [h.pos for h in self.men]]

    def gather(self, p):
        if self.rules.test == "stand":
            return False
        if self.held_spell:
            return False
        crisis = (
            any(not t.awake for t in self.team) or sum(t.hp * 2 <= t.life.maximum for t in self.team) >= 2
        )
        # The whole roster has to be located before counting its condition.
        if not station.visible(self, p, self.team):
            return False
        foes = [e for e in self.live() if e.awake and self.sight(p, e, 120)]
        if not foes:
            return False
        if (
            not crisis
            and not self.delay
            and not (p.hp * 2 <= p.life.maximum and any((p.i, e.i) in self.loss for e in foes))
        ):
            return False
        self.book["opportunity"] += 1
        self.ask(p)
        volunteers = [h for h in self.men if h.i in self.yes and h.awake and self.sight(p, h, 120)]
        leg = board.search(self, p, p, self.team, volunteers)
        if leg is None:
            self.book["apart"] += 1
            if self.delay:
                self.receipt["apart"] = True
            return False
        if not self.rules.partial and len(leg.escort) < 3:
            leg = board.search(self, p, p, self.team, ())
        if self.delay:
            self.book["retry"] = 1
            self.receipt["retryAt"] = [self.tick, p.i]
            self.receipt["later"] = (
                "person" if any(self.team[i].life.dead for i in self.delay[2]) else "recovered"
            )
            self.delay = None
            self.locked = False
            trip.move_and_go(self, p, leg)
            self.receipt["later"] = "split"
            return False
        view, act, helping, joining = sight.forecast(self, p, foes, volunteers, leg)
        self.book[act] += 1
        self.book["offers"] += 1
        if helping:
            self.book["aidAvailable"] += 1
        if joining:
            self.book["near"] += 1
        if joining and all(z[-1] for z in joining):
            self.book["before"] += 1
        if len(view.exits) > 1:
            self.book["backups"] += 1
        self.book["active" + str(view.active)] += 1
        if act not in policy.LEAVE and act != "ready":
            return False
        packet = event(self, p, view, leg, helping, joining)
        if self.probe is None:
            self.probe = packet
            self.receipt["first"] = packet
            self.receipt["choice"] = act
            self.book["multi"] = int(view.active >= 2 and act != "together")
            if self.rules.test == "postpone" and act != "together":
                self.book["deferred"] = 1
                self.delay = (self.tick, p.i, tuple(t.i for t in self.team if not t.life.dead))
                return False
        if act == "ready":
            self.receipt["prepare"] = packet
            trip.pay(self, p, True)
            return True
        trip.move_and_go(self, p, leg)
        return False


def play(crew, forms, hero, seed, mode, panel, cost, label, *, extra=False):
    cls = Battle
    if extra:
        from .secure_features import Powers

        cls = type("Extended", (Powers, Battle), {})
    g = patrol.install(cls, crew, forms, seed, mode, panel, cost, label)
    try:
        g.play()
    except Travelled:
        book = trip.resolve(g)
    else:
        book = trip.finish(g, crew, hero, seed, panel, extra)
    r = g.receipt
    if book["deferred"]:
        if not book["retry"]:
            if book["roadClear"]:
                r["later"] = "cleared"
            elif g.delay:
                r["later"] = "unsettled"
            elif r.get("apart"):
                r["later"] = "split"
        if r.get("later") == "recovered" and (book["afterDeath"] or not book["trip"]):
            r["later"] = "person"
        require(r.get("later") in CHECKS, "unchecked alternative")
    require(
        book["start"]
        == sum(book[k] for k in ("released", "broken", "reactionLost", "expired", "ended"))
        <= 1,
        "missing spell",
    )
    reconcile(book, r)
    return book, r


def reconcile(book, r):
    used = set()
    for actor, method, before, after, held in r.get("payments", ()):
        require(
            actor in range(4) and before - after == int(method == "spell") and after >= 0, "invalid payment"
        )
        if method == "spell":
            require(actor not in used, "duplicate seventh-level slot")
            used.add(actor)
    require(
        len(used) == book["cast"] and book["scroll"] + book["laterScroll"] <= 1,
        "duplicate scroll or unpaid slot",
    )
    if book["laterSlot"]:
        who, kind = r["stationPayment"]
        require(kind == "spell" and who in range(4) and who not in used, "reused seventh-level slot")
    require(book["start"] + book["trip"] - book["released"] == book["cast"] + book["scroll"], "unpaid return")


def shared(left, right):
    return digest(left.get("first")) == digest(right.get("first")) and left.get("choice") == right.get(
        "choice"
    )
