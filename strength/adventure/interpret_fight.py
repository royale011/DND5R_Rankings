"""An understood rendezvous does not give anyone authority to accept Teleport for a patrol."""

from dataclasses import dataclass
from unittest.mock import patch

from . import lifeline_appeal as ask
from . import lifeline_play as play
from . import patrol_consent as prior
from . import relief_patrol as patrol
from .chain_catalog import require
from .field_challenges import Check
from .validation import digest

VETERANS = (4, 5)
CENTAUR = 6


@dataclass(frozen=True)
class Language:
    direct: bool = False
    speakers: tuple = ()
    introduced: bool = False
    cost: str = "brief"
    instant: bool = False
    radius: int = 60


# Conditional capabilities, never population shares. Only the first two reproduce
# the old immediate answer convention. All other replies need the recipient's turn.
ARMS = {
    "prior": Language(direct=True, instant=True),
    "instantCommon": Language(instant=True),
    "direct": Language(direct=True),
    "common": Language(),
    "yaris": Language(speakers=(4,)),
    "tilda": Language(speakers=(5,)),
    "either": Language(speakers=VETERANS),
    "known": Language(speakers=VETERANS, introduced=True),
    "extended": Language(speakers=VETERANS, cost="action"),
    "peer": Language(speakers=VETERANS, cost="peer"),
    "trusted": Language(speakers=VETERANS, cost="trusted"),
    "nearCommon": Language(radius=30),
    "nearDirect": Language(direct=True, radius=30),
    "near": Language(speakers=VETERANS, radius=30),
}
FIELDS = (*ask.SAVED, "laterSlot", "laterScroll", "roadClear")


def understands(src, dst, policy):
    if CENTAUR not in (src, dst):
        return True
    other = src if dst == CENTAUR else dst
    return other in policy.speakers or (other in range(4) and policy.direct)


class Meeting(prior.Regroup):
    """Send -> relay if required -> personal reply -> observed by the actual caster."""

    def prepare(self, *args):
        super().prepare(*args)
        self.messages = []
        self.offers_by = {}
        self.waiting = ()
        self.delivered = {}
        self.observed_answers = [set() for _ in range(4)]
        self.response = "single"

    def initialize(self, hero):
        self.hero = hero

    def contact(self, p, t, *, gesture=False):
        if not p.awake or not t.awake:
            return False
        if not gesture and (p.silenced or not understands(p.i, t.i, self.policy)):
            return False
        return self.sight(p, t, 60 if gesture else self.policy.radius)

    def log_message(self, p, kind, targets, payload=()):
        require(self.owner == p.i and p.awake and not self.committed_trip, "out of turn")
        require(targets and all(self.contact(p, t, gesture=kind == "reply") for t in targets), "unheard")
        self.messages.append(
            [
                self.tick,
                self.queue.index(p.i),
                p.i,
                kind,
                p.pos,
                [[t.i, t.pos, self.dist(p, t)] for t in targets],
                payload,
            ]
        )

    def gather(self, p):
        # Agreement is to this joint extraction. Only a PC who saw the answer may use it.
        self.yes = self.observed_answers[p.i]
        return super().gather(p)

    def road_clear_for_help(self, p):
        # An interpreter who is already helping a nearby casualty won't give up that action.
        return not any(t.life.dying and self.sight(p, t, 5) for t in self.party)

    def respondents(self, p):
        return [h for h in self.team if self.contact(p, h, gesture=True)]

    def reply(self, p):
        if p.i not in self.delivered:
            return
        # A visible nod or refusal can be repeated for a new witness, not the check.
        yes = self.delivered[p.i]
        audience = [h for h in self.respondents(p) if p.i not in self.observed_answers[h.i]]
        if audience:
            self.log_message(p, "reply", audience, [int(yes)])
            if yes:
                for h in audience:
                    self.observed_answers[h.i].add(p.i)
            else:
                del self.delivered[p.i]

    def relay(self, p):
        if p.i not in self.policy.speakers or CENTAUR in self.delivered:
            return False
        ally = self.party[CENTAUR]
        if not self.contact(p, ally):
            return False
        peer = self.policy.cost in ("peer", "trusted")
        paid = self.policy.cost != "brief"
        if (peer and CENTAUR not in self.tries) or (self.waiting and p.i in self.waiting[0]):
            if paid and not self.road_clear_for_help(p):
                return False
            if peer:
                # A veteran argues in their own words. No PC modifier, no automatic authority.
                require(CENTAUR not in self.tries, "second attempt")
                self.tries.add(CENTAUR)
                test = Check(p.card.stats[5], advantage=self.policy.cost == "trusted")
                data = self.check_request(test, CENTAUR)
                self.log_message(p, "peer", [ally], data)
            else:
                data = self.waiting[1]
                self.log_message(p, "repeat", [ally], [int(paid)])
                self.waiting = ()
            self.delivered[CENTAUR] = bool(data[-1])
            if paid:
                self.walk_after_speech(p)
            return paid
        if not self.policy.introduced and not self.waiting and CENTAUR not in self.tries:
            # No revealed languages until a veteran has had time to volunteer.
            heard = [h for h in self.team if self.contact(p, h) and h.i not in self.offers_by.get(p.i, ())]
            if heard:
                self.log_message(p, "offer", heard)
                self.offers_by.setdefault(p.i, set()).update(t.i for t in heard)
        return False

    def walk_after_speech(self, p):
        # No Dash, Disengage, attack or first aid with the action just spent.
        p.main = False
        leader = self.party[self.signal]
        if (
            not leader.awake
            or not p.can_move
            or not p.move
            or not self.sight(p, leader, 120)
            or self.sight(p, leader, 10)
        ):
            return
        route = self.route(p, leader, 10)
        if not route:
            return
        if any(
            self.sight_at(e.pos, e.size, at, p.size, e.reach)
            for e in self.live()
            if e.awake and self.sight(p, e, 120)
            for at in route[0][:-1]
        ):
            return
        before = p.move
        self.walk(p, route)
        self.logbook.update(moves=1, feet=before - p.move, interrupted=int(not p.awake))

    def player_turn(self, p):
        if (
            p.i >= 4
            and self.signal is not None
            and not self.finished
            and not self.committed_trip
            and p.awake
            and self.live()
        ):
            self.reply(p)
            if self.relay(p):
                return
        return super().player_turn(p)

    def check_request(self, test, uid):
        a = self.roll("ask/" + str(uid))
        b = self.roll("ask-edge/" + str(uid)) if test.advantage else 0
        return [list(test), a, b, int(ask.willing(test, "single", a, b))]

    def channels(self, p, target):
        if self.contact(p, target):
            return [target]
        if target.i != CENTAUR or self.policy.cost in ("peer", "trusted"):
            return []
        if not self.sight(p, target, 60):
            return []
        return [
            self.party[i]
            for i in self.policy.speakers
            if (self.policy.introduced or p.i in self.offers_by.get(i, ()))
            and self.contact(p, self.party[i])
            and self.contact(self.party[i], target)
        ]

    def appeal(self, p):
        if self.signal is None or not self.team[self.signal].awake or not self.live():
            return False
        choices = [t for t in self.men if t.i not in self.tries and t.awake and self.channels(p, t)]
        if not choices:
            return False
        target = min(choices, key=lambda t: (self.dist(p, t), t.i))
        if not self.available(p, [target]):
            return False
        candidates = [
            t
            for t in self.team
            if self.sight(p, t, 60) and self.available(t, [target]) and self.channels(t, target)
        ]
        best = max(candidates, key=lambda t: (ask.likelihood(t, "single"), t.i == p.i, -t.i))
        if best is not p:
            return False
        targets = self.channels(p, target)
        p.main = False
        self.tries.add(target.i)
        # Bind dice to the original PC's action. The result is never consulted
        # in choosing a relay, deciding to wait, moving or leaving.
        data = self.check_request(ask.check(p), target.i)
        if targets == [target]:
            self.log_message(p, "request", targets, data)
            if self.policy.instant:
                if data[-1]:
                    for a in self.observed_answers:
                        a.add(target.i)
            else:
                self.delivered[target.i] = bool(data[-1])
        else:
            self.log_message(p, "send", targets, data)
            self.waiting = ([t.i for t in targets], data)
        if p.bonus and not p.rage:
            self.aid_allies_bonus(p)
        return True


def attempt(crew, forms, hero, seed, mode, panel, cost, arm, *, battle=Meeting, extra=False):
    if extra:
        from .secure_features import Powers

        battle = type("ExtendedMeeting", (Powers, battle), {})
    g = patrol.install(battle, tuple(crew), forms, seed, mode, panel, cost, "respond")
    g.policy = ARMS[arm]
    g.initialize(hero)
    with patch.object(ask.study.sight, "hazards", ask.study.in_area):
        try:
            g.play()
        except play.Travelled:
            z = play.trip.resolve(g)
        else:
            z = play.trip.finish(g, tuple(crew), hero, seed, panel, extra)
    play.reconcile(z, g.receipt)
    if z["trip"]:
        require(
            not (z["present"] & ~sum(1 << (i - 4) for i in g.observed_answers[z["actor"] - 1])), "no witness"
        )
    return [[z[k] for k in FIELDS], g.receipt, g.messages, digest(g.begun), list(g.queue)]
