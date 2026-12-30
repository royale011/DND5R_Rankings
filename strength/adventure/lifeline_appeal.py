"""A paid request to a hesitant patrol, never an automatic attitude change."""

import json
import sys
from fractions import Fraction as F
from pathlib import Path
from unittest.mock import patch

from . import lifeline_fresh as study
from . import relief_patrol as patrol
from . import timely_aid
from .chain_catalog import require
from .field_challenges import probability
from .station_trials import dispatch
from .validation import digest

ARMS = ("single", "common", "advantage", "urgent", "delegate", "easy")
ROSTER = (4, 5, 6)
SAVED = (
    "safe",
    "dead",
    "patrol",
    "patrolDead",
    "joined",
    "trip",
    "present",
    "slots",
    "cast",
    "scroll",
    "station",
    "signal",
    "moves",
    "actor",
    "multi",
)


def check(person):
    return person.aid.hand.entry.seat.actor["Persuasion"]


def likelihood(person, style):
    if style == "easy":
        return F(1)
    return probability(check(person), 15, attitude="friendly" if style == "advantage" else "plain")


def willing(test, style, first, second):
    if style == "easy":
        require(first == second == 0, "free consent check")
        return True
    require(
        1 <= first <= 20
        and (
            (style == "advantage" or test.advantage)
            and 1 <= second <= 20
            or not (style == "advantage" or test.advantage)
            and not second
        ),
        "wrong check",
    )
    return max(test.floor, first, second) + test.modifier >= 15


class Talk(study.play.Battle):
    def prepare(self, *a):
        super().prepare(*a)
        self.tries = set()
        self.conversation = []
        self.begun = None

    def ask(self, p):
        if self.signal is not None:
            return
        super().ask(p)
        if self.signal is not None:
            # The short call identifies a gathering point. It does not
            # make a previously undecided soldier follow it.
            self.yes.clear()
            self.begun = [
                self.tick,
                p.i,
                [h.hp for h in self.team],
                [q.pos for q in self.party],
                [tuple(q.slots) for q in self.team],
                self.owner_scroll,
            ]

    def available(self, h, addressees):
        if not h.awake or h.silenced or not self.sight(h, self.team[self.signal], 60):
            return False
        if not all(self.sight(h, t, 60) for t in addressees):
            return False
        # Do not abandon a currently available treatment. One main
        # action for the request, no free attack, Dash or spell as well.
        return not any(
            not q.hp
            and self.sight(h, q, 60)
            and any(
                self.sight(h, q, reach)
                for _, reach in timely_aid.methods(
                    h, current=h.i == self.owner, main=True, bonus=h.i != self.owner or h.bonus
                )
            )
            for q in self.team
        )

    def appeal(self, p):
        if self.signal is None or not self.team[self.signal].awake or not self.live():
            return False
        choices = [
            h
            for h in self.men
            if h.i not in self.tries
            and h.awake
            and self.sight(p, h, 60)
            and (h.i != 6 or self.response != "common")
        ]
        if not choices:
            return False
        if self.response == "delegate":
            if self.tries or len(choices) != 3:
                return False
            # Only a separate appointment scenario establishes an envoy.
            target = self.men[0]
            group = self.men
        else:
            target = min(choices, key=lambda q: (self.dist(p, q), q.i))
            group = [target]
        if not self.available(p, group):
            return False
        if self.response != "urgent":
            candidates = [t for t in self.team if self.sight(p, t, 60) and self.available(t, group)]
            best = max(candidates, key=lambda h: (likelihood(h, self.response), h.i == p.i, -h.i))
            if best is not p:
                return False
        require(
            p.i == self.owner and all(t.i not in self.tries and t.awake for t in group), "duplicate speech"
        )
        p.main = False
        test = check(p)
        a = b = 0
        if self.response != "easy":
            a = self.roll("ask/" + str(target.i))
            if test.advantage or self.response == "advantage":
                b = self.roll("ask-edge/" + str(target.i))
        accept = willing(test, self.response, a, b)
        for t in group:
            self.tries.add(t.i)
            if accept:
                self.yes.add(t.i)
        self.conversation.append(
            [
                self.tick,
                p.i,
                target.i,
                [q.i for q in group],
                list(test),
                a,
                b,
                int(accept),
                [self.dist(p, t) for t in group],
            ]
        )
        if p.bonus and not p.rage:
            self.aid_allies_bonus(p)
        return True

    def player_turn(self, p):
        if self.finished or self.committed_trip:
            return super().player_turn(p)
        if p.i >= 4:
            if p.i not in self.yes:
                return super(patrol.Call, self).player_turn(p)
            return super().player_turn(p)
        if p.awake and self.option(p) and (self.gather(p) or not p.awake):
            return
        if p.awake and self.appeal(p):
            return
        return super(patrol.road.FirstLeg, self).player_turn(p)


def attempt(crew, forms, hero, seed, mode, panel, cost, arm):
    g = patrol.install(Talk, tuple(crew), forms, seed, mode, panel, cost, "respond")
    g.response = arm
    with patch.object(study.sight, "hazards", study.in_area):
        try:
            g.play()
        except study.play.Travelled:
            z = study.play.trip.resolve(g)
        else:
            z = study.play.trip.finish(g, tuple(crew), hero, seed, panel, False)
    study.play.reconcile(z, g.receipt)
    require(not (z["present"] & ~sum(1 << (i - 4) for i in g.yes)), "passenger without permission")
    return [z[k] for k in SAVED], g.receipt, g.conversation, digest(g.begun)


def run(case, records, jobs, options, panels, cost):
    seed, seats, trio = case
    hero = seats.index(0)
    require(records[:2] == [seed, hero], "wrong party")
    rng = study.experiment.trial.base.Stream(seed)
    crew = [rng.hand(options[trio[k - 1]], i) if k else None for i, k in enumerate(seats)]
    forms = [""] * 4
    out = []
    for key, deck in jobs:
        name = key[0]
        card = crew[hero] = rng.hand(deck, hero)
        forms[hero] = study.experiment.trial.choose(name, card)
        for who, m, values, notes in records[2]:
            if name != who:
                continue
            active = "call" in notes.get("scene", {})
            if not active and seed % 10000 not in (2, 73, 188):
                continue
            trials = []
            for v in ARMS:
                result = attempt(crew, forms, hero, seed, m, panels[m], cost, v)
                if not active:
                    old = dict(zip(study.experiment.FIELDS, values[2][:-1], strict=True))
                    require(result[0] == [old[k] for k in SAVED] and not result[2], "anticipated meeting")
                trials.append(result)
            require(len({v[3] for v in trials}) == 1, "changed approach before request")
            if active:
                out.append([name, m, trials])
    return seed, out


def part(args):
    *folders, health, prior, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    inputs = study.experiment.trial.load(folders, health, "old")
    results = []
    for c in list(study.schedule())[i::n]:
        try:
            row = run(c, json.loads((prior / f"{c[0]}.done").read_bytes()), *inputs)
        except Exception as exc:
            raise ValueError((c[0], c[1])) from exc
        results.append(row)
        (out / f"{c[0]}.done").write_text(json.dumps(row, separators=(",", ":")))
    (out / f"{i}.json").write_text(json.dumps(results, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        part(sys.argv[2:])
    else:
        dispatch("lifeline_appeal", sys.argv[1:-1], int(sys.argv[-1]))
