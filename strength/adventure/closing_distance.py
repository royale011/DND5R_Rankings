"""Which moving opponents can reach a waiting spellcaster before the rendezvous?"""

import json
import sys
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from . import lifeline_choice as decision
from . import lifeline_fresh as check
from . import lifeline_grid as linear
from . import lifeline_play as play
from . import lifeline_sight as sight
from .chain_catalog import require
from .fort_map import shortest
from .station_trials import dispatch
from .validation import digest

PLANS = ("still", "step", "seen", "thirty")
original = sight.forecast


class Pursuers(check.log.Observe):
    def prepare(self, *a):
        super().prepare(*a)
        self.distance = {}
        self.alerts = []
        self.hit = None

    def walk(self, p, *a, **kw):
        before = p.pos
        watching = [
            i
            for i in self.witnesses
            if self.owner == p.i
            and not p.card
            and not self.finished
            and self.party[i].awake
            and self.sight(self.party[i], p, 120)
        ]
        val = super().walk(p, *a, **kw)
        if p.pos != before:
            for i in watching:
                if self.party[i].awake and self.sight(self.party[i], p, 120):
                    k = (i, p.i)
                    # Endpoint displacement is a witnessed lower bound.
                    self.distance[k] = max(self.distance.get(k, 0), self.distances(before, p.pos))
        return val

    def distances(self, x, y):
        return linear.feet(self.mode, x, y)

    def damage(self, p, amount, source, kind, **kw):
        casting = self.held_spell and self.held_spell[0] == p.i and bool(p.focus)
        hp = p.hp
        outcome = super().damage(p, amount, source, kind, **kw)
        if casting and not p.focus and self.hit is None:
            self.hit = [self.tick, self.owner, source, hp, p.hp]
        return outcome


def nearby(g, p, foes):
    # No hidden speed, future movement, remaining recharge or attack rolls.
    targets = []
    visible = [q for q in g.present() if g.sight(p, q, 120)]
    for e in foes:
        seen = g.distance.get((p.i, e.i), 0)
        reach = max(5, g.witnesses[p.i].ranges.get(e.i, 0))
        if g.sight(p, e, reach):
            targets.append((e.i, seen, reach, 0, [e.pos]))
            continue
        blocked = tuple(sorted(t for q in visible if q.card and q.awake and q is not p for t in q.tiles))
        taken = tuple(sorted(t for q in visible if q is not e for t in q.tiles))
        route = shortest(
            g.mode, e.pos, e.size, p.pos, p.size, reach, blocked, taken, 0, max(30, seen), floor=g.floor
        )
        if not route:
            continue
        path, cost, _phase = route
        if not all(g.sight_at(p.pos, 1, v, e.size, 120) for v in path):
            continue
        if not g.sight_at(path[-1], e.size, p.pos, 1, reach):
            continue
        targets.append((e.i, seen, reach, cost, path))
    return targets


def estimate(g, p, foes, guards, leg):
    facts, act, helping, join = original(g, p, foes, guards, leg)
    if act != "ready":
        return facts, act, helping, join
    order = g.witnesses[p.i]
    options = nearby(g, p, foes)
    evidence = []
    refuse = False
    for target, shown, reach, cost, path in options:
        threshold = {"step": 5, "seen": max(5, shown), "thirty": 30, "still": -1}[g.approach_rule]
        ahead = all(order.before(i, target) is True for i, fee, ok in join)
        evidence.append([target, shown, reach, cost, path, ahead])
        if cost <= threshold and not ahead:
            refuse = True
    g.alerts.append([g.tick, p.i, p.pos, join, evidence, refuse])
    if refuse:
        facts = replace(facts, group_soon=False)
        act = decision.decide(facts, g.style)
    return facts, act, helping, join


def run(case, archive, jobs, options, panels, cost):
    seed, seats, trio = case
    slot = seats.index(0)
    require(archive[:2] == [seed, slot], "different opening")
    rng = check.experiment.trial.base.Stream(seed)
    crew = [rng.hand(options[trio[k - 1]], i) if k else None for i, k in enumerate(seats)]
    forms = [""] * 4
    rows = []
    for key, deck in jobs:
        name = key[0]
        h = crew[slot] = rng.hand(deck, slot)
        forms[slot] = check.experiment.trial.choose(name, h)
        for who, m, raw, notes in archive[2]:
            if name != who or "prepare" not in notes.get("hold", {}):
                continue
            arms = []
            for plan in PLANS:
                cached = []

                class Capture(Pursuers):
                    def prepare(self, *args, rule=plan, result=cached):
                        super().prepare(*args)
                        self.approach_rule = rule
                        result.append(self)

                with (
                    patch.object(sight, "hazards", check.in_area),
                    patch.object(sight, "forecast", estimate),
                    patch.object(play, "Battle", Capture),
                ):
                    z, proof = play.play(tuple(crew), forms, slot, seed, m, panels[m], cost, "ready")
                (g,) = cached
                require(g.alerts, "missing approach")
                summary = [z[k] for k in check.experiment.FIELDS]
                if plan == "still":
                    require(
                        digest(notes["hold"]) == digest(proof) and raw[8][:-1] == summary, "baseline drift"
                    )
                else:
                    require(g.alerts[0][:-1] == arms[0][2][0][:-1], "different information")
                arms.append([summary, proof, g.alerts, g.hit])
            rows.append([name, m, arms])
    return seed, rows


def part(args):
    *folders, health, base, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    inputs = check.experiment.trial.load(folders, health, "old")
    results = []
    for c in list(check.schedule())[i::n]:
        results.append(run(c, json.loads((base / f"{c[0]}.done").read_bytes()), *inputs))
    (out / f"{i}.json").write_text(json.dumps(results, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        part(sys.argv[2:])
    else:
        dispatch("closing_distance", sys.argv[1:-1], int(sys.argv[-1]))
