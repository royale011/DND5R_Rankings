"""Resolve an overt intervention from the declared point with no free attack or movement."""

from dataclasses import replace

from . import fort_trials as trial
from . import watch_signal as signal
from .chain_catalog import require
from .fort_encounter import Encounter
from .fort_units import ROOF, Control, G, M, R
from .watch_teams import evidence


def fields():
    old, accepted = trial.fields()
    _, extra = signal.verify()
    blocked = {**accepted["quarantined"], **extra["quarantined"]}
    require("alternating" not in blocked, "alternate measure failed")
    return {k: v for k, v in old.items() if k not in blocked}, {
        "primary": "alternating" if blocked else "square",
        "quarantined": blocked,
    }


class Approach(Encounter):
    def __init__(
        self, team, seed, mode, panel, route, policy="reach", *, prep=False, trace=False, move_then_step=True
    ):
        super().__init__(
            team, seed, mode, panel, Control(sight="unknown", max_rounds=60), trace=trace, floor=signal.ROAD
        )
        self.route_card = route
        self.policy = policy
        self.prepare = prep
        self.committed = None
        self.mobile_step = move_then_step
        self.friendly_first = None
        self.demon_first = None
        self.ready_at = None

    def commit(self, *, same=None):
        require(self.committed is None and not self.clock.acted, "already joined")
        route = self.route_card
        choice = signal.declare(route, self.party, self.mode, self.policy)
        if same is not None:
            require(15 <= same <= route.seen and same % 5 == 0, "not in sight")
            choice = signal.Commitment(
                same, "shared lane", None, "", 0, None, route.at(same), route.at(same) - route.at(route.seen)
            )
        require(choice is not None, "no intervention")
        self.committed = choice
        for h, pos in zip(self.party, signal.formation(choice.range_ft), strict=True):
            h.pos = pos
        # No automatic in-combat turns for hearing. The separate deadline
        # starts at the local scene, not the glimpse half a mile away.
        self.start = self.tick = choice.wait
        self.station.advance(choice.wait)
        from .fort_orders import Clock

        self.clock = Clock()
        self.clock.event("warned", 0)
        self.clock.event("intervention", choice.wait)
        self.onlookers = any(h.awake and self.sight(h, self.enemy[R], 120) for h in self.party)
        # The optional three-turn preparations must finish before reaching
        # visual contact and before the party would be audible at normal volume.
        warning = max(0, route.alarm - route.at(route.heard))
        self.rule = replace(self.rule, gap=choice.wait, prepared=self.prepare and warning >= 3)
        self.note("commit", choice.trigger, choice.actor, choice.option, choice.range_ft)
        self.audit()

    def approach(self, p, seek):
        target = super().approach(p, seek)
        # A mobile Marilith need not forfeit a bonus-action teleport
        # simply because the destination was too far before walking.
        if not target and self.mobile_step and p.i in (M, ROOF[0]) and p.awake and p.ready and p.bonus:
            dest = self.target(p, 120)
            if dest and self.teleport(p, dest):
                self.record["walkThenStep"] += 1
                return self.target(p, seek) if p.awake else None
        return target

    def mark(self, p):
        if not self.committed:
            return
        r = self.tick - self.start
        if p.card and self.friendly_first is None:
            self.friendly_first = r
            self.ready_at = p.i
        if not p.card and p.i in (M, *G) and self.demon_first is None:
            self.demon_first = r

    def attack(self, p, q, *args, **kwargs):
        self.mark(p)
        return super().attack(p, q, *args, **kwargs)

    def cast(self, p, spell, rank, key, **kwargs):
        result = super().cast(p, spell, rank, key, **kwargs)
        if result and (key in ("cantrip", "area", "ray", "missile", "radiant") or key.startswith("control/")):
            self.mark(p)
        return result

    def note(self, *args):
        if args and args[0] in ("stun", "restrain") and self.owner in (M, *G):
            self.mark(self.enemy[self.owner])
        super().note(*args)

    def play(self):
        if self.committed is None:
            self.commit()
        return super().play()

    def metrics(self, seat):
        r = evidence(self, seat)
        start = self.committed
        card = self.route_card
        contact = start.range_ft
        require(
            start.elapsed >= card.at(card.seen) and self.station.elapsed == start.wait + r["rounds"],
            "contact clock",
        )
        r.update(
            seen=card.seen,
            heard=card.heard,
            noiseFirst=int(card.noise_first > 0),
            alertFirst=int(card.alarm < card.at(card.seen)),
            leadTurns=card.noise_first,
            offered=int(start.actor is not None),
            byFocal=int(start.actor == seat),
            walkOffered=int(start.cost > 0),
            feet=contact,
            over100=int(contact > 100),
            over120=int(contact > 120),
            seenToContact=start.wait,
            journey=start.elapsed,
            readyBuff=int(self.rule.prepared),
            preSlots=self.record["preSlots"],
            fired=int(self.friendly_first == 1),
            foeAct=int(self.demon_first == 1),
            fromPlan=int(self.ready_at is not None and self.ready_at == start.actor),
            firstPair=int(self.friendly_first is not None),
            walkThenStep=self.record["walkThenStep"],
            prepSpent=int(self.record["preSlots"] > 0),
        )
        return r
