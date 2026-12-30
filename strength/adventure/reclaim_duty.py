"""Reassignment based on observed fitness and tools, not on previous death.
All comparisons start at the same L27 decision. No per-seed winner.
"""

import json
import sys
from copy import deepcopy
from pathlib import Path

from .chain_catalog import require
from .choice_giant import finish
from .reclaim_retry import Retry
from .reclaim_scene import dead, passed
from .reclaim_trials import boards, choice_probe, people, replay
from .station_trials import dispatch
from .timely_aid import methods

PLANS = ("restDivine", "stone", "restStone")
ORDERS = ("together", "walk", "injuries", "solo", "duo", "trio", "portal")
KEYS = (
    "delivered",
    "returned",
    "acquired",
    "outside",
    "dead",
    "passed",
    "arrived",
    "totalSlots",
    "rear",
    "extra",
    "exposed",
)


def dispatch_team(ready, mode):
    """Return seats staying OUT. A rescuer is a preference, not a future success."""
    live = {p.i for p in ready}
    if mode in ("together", "walk") or len(live) < 2:
        return frozenset()
    if mode == "portal" and any(
        "Teleport" in p.available and len(p.slots) >= 7 and p.slots[6] for p in ready
    ):
        return frozenset()
    if mode == "injuries":
        return (
            frozenset(p.i for p in ready if p.hp * 2 <= p.life.maximum)
            if sum(p.hp * 2 > p.life.maximum for p in ready) >= 2
            else frozenset()
        )
    n = {"solo": 1, "duo": 2, "trio": 3, "portal": 2}[mode]
    if n >= len(live):
        return frozenset()

    def pick(p):
        healthy = p.hp * 2 > p.life.maximum
        dispel = "Dispel Magic" in p.available and p.h.entry.casting is not None and any(p.slots[2:])
        return healthy, dispel, p.saves[4] - p.aura, p.hp, p.speed, -p.i

    leader = max(ready, key=pick)

    def partner(p):
        heal = bool(tuple(methods(p, current=False, main=True, bonus=True)))
        return p.hp * 2 > p.life.maximum, heal, p.hp, p.speed, p.ac, -p.i

    active = [leader.i] + [
        p.i for p in sorted((p for p in ready if p is not leader), key=partner, reverse=True)[: n - 1]
    ]
    return frozenset(live - set(active))


def outcome(g):
    outside = sum(1 << i for i in g.out if g.party[i].hp or g.party[i].life.stable)
    for i, (hp, paid, stock) in getattr(g, "rear_vitals", {}).items():
        p = g.party[i]
        require(
            p.hp == hp and tuple(p.used) == paid and p.stock == stock and outside & (1 << i),
            "unwitnessed activity",
        )
    return [
        g.steps["delivered"],
        g.steps["returned"],
        g.steps["acquired"],
        outside,
        dead(g),
        passed(g),
        g.stats["arrived"],
        sum(len(p.used) for p in g.party),
        getattr(g, "assigned", 0),
        g.cost,
        getattr(g, "exposed", 0),
    ]


class Orders(Retry):
    rule = "slot"
    requested = None
    baseline = None

    def station(self, back):
        return super().station(self.requested)

    def start_escape(self):
        if self.requested is None:
            self.baseline = {}
            # Terms and signed geometry are immutable. Clone only the
            # mutable encounter for each distinct predeclared assignment.
            fixed = [
                self.shaft,
                self.mouth,
                *[x for p in self.party for x in (p.card, p.profile, p.aid, p.h)],
            ]
            active = [p for p in self.party if p.awake]
            computed = {}
            for tag in ORDERS[1:]:
                team = dispatch_team(active, tag)
                if tag != "walk" and (not team or not self.steps["line"]):
                    continue
                key = (tag == "walk", team)
                if key not in computed:
                    arm = deepcopy(self, {id(x): x for x in fixed})
                    arm.requested = team
                    arm.treatment = "walk" if tag == "walk" else "wait"
                    arm.baseline = None
                    finish(arm)
                    computed[key] = outcome(arm)
                self.baseline[tag] = computed[key]
        result = super().start_escape()
        self.exposed = sum(1 << t.i for t in self.party if t.active)
        return result


def study(game, plan):
    g = deepcopy(game)
    g.again = []
    replay(g, plan)
    v = outcome(g)
    return [v] + [(g.baseline or {}).get(tag, v) for tag in ORDERS[1:]]


def work(args):
    *folders, health, books, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    jobs, opts, _, price = people.load(folders, health, books)
    maps, _ = boards()
    cases = people.cases("all") + people.cases("fresh") + choice_probe.cases()
    output = []
    for seed, seats, trio in sorted(cases)[i::n]:
        team, hero = people.crew((seed, seats, trio), opts)
        result = []
        for k, body in jobs.items():
            team[hero] = body
            for m in sorted(maps):
                g = Orders(tuple(team), price, m, seed, maps[m], hero, "ordinary")
                g.cautious = True
                g.enter()
                try:
                    if not g.steps["mouth"]:
                        one = study(g, PLANS[0])
                        arms = [one] * len(PLANS)
                    else:
                        arms = [study(g, p) for p in PLANS]
                except Exception as exc:
                    raise ValueError((seed, k, m, str(exc))) from exc
                result.append([k, m, arms])
        output.append([seed, result])
    (out / f"{i}.json").write_text(json.dumps(output, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("reclaim_duty", sys.argv[1:-1], int(sys.argv[-1]))
