"""Re-evaluate distances before moving. The controller cannot read unmarked snares or later rolls."""

import sys
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from strength.adventure.chain_catalog import require
from strength.adventure.fort_map import between
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import priority_actions as prior
else:
    import priority_actions as prior

base = prior.base
NAME = "Monk/Warrior of the Elements/XPHB"
PLANS = ("cover", "front", "adjacent")
COLUMNS = (
    "asks",
    "risk",
    "low",
    "late",
    "noAlly",
    "advances",
    "stopped",
    "arrived",
    "struck",
    "remote",
    "paid",
    "still",
)


def decision(strategy, *, reachable, healthy, danger, needs_help):
    require(
        strategy in PLANS
        and all(type(x) is bool for x in (reachable, healthy, danger, needs_help)),
        "invalid observation",
    )
    if not reachable:
        return "late"
    if not healthy:
        return "low"
    if danger:
        return "risk"
    if not needs_help and strategy in ("cover", "adjacent"):
        return "noAlly"
    return "advances"


def visible_danger(g, p, walk):
    require(p.size == 1, "different space")
    foes = [u for u in g.live() if u.awake and g.sight(p, u)]
    for k, cell in enumerate(walk[1:], 1):
        if cell in getattr(g, "risk_tiles", ()):
            return True
        if any(
            between(g.mode, cell, 1, marked, 1) <= 10
            for marked in getattr(g, "found", ())
        ):
            return True
        # Do not assume an enemy has already spent its reaction. Use a
        # nearby threat, not a future hit or a secret map of the traps.
        for f in foes:

            def d(a, foe=f):
                return between(g.mode, a, 1, foe.pos, foe.size)

            if any(d(walk[k - 1]) <= r < d(cell) for r in (5, 10)):
                return True
    return False


def alternate(cfg, j):
    settings, maps = cfg
    deck, opt, _panels, cost = settings
    case = base.pilot.draws()[j]
    party, slot, bags = base.pilot.assign(case, opt)
    i = next(ix for ix, (k, _) in enumerate(deck) if k[0] == NAME)
    key, hands = deck[i]
    h = base.pilot.choice(hands, case[0], slot)
    party[slot], _, bags[slot] = hands[h]
    pack = base.pilot.forge.kits.provision(tuple(bags))
    trials = []
    route = prior.P.route
    road_walk = base.encounter.walk

    def room_walk(game, person, path, *, safe=False):
        # Resolve the caller's active movement policy at execution time.
        # Capturing Field.walk before lane_position.policy omits the rule
        # governing involuntary stops and the reserved escape route.
        return super(base.old, game).walk(person, path, safe=safe)

    def execute(strategy, what, log):
        def choose(g, p, q, reach, avoid=False):
            if (
                p.i != slot
                or q.card
                or reach != 5
                or not g.elements(p)
                or not g.sight(p, q)
                or g.owner != slot
            ):
                return route(g, p, q, reach, avoid)
            log["asks"] += 1
            possible = super(prior.P, g).route(p, q, 5, avoid)
            ready = bool(possible and possible[1] <= p.move and p.can_move)
            risk = bool(ready and visible_danger(g, p, possible[0]))
            exposed = any(
                t is not p
                and not t.life.dead
                and g.sight(p, t)
                and g.dist(t, q)
                <= (5 if strategy == "adjacent" else max(10, g.dist(p, q)))
                for t in g.party
            )
            k = decision(
                strategy,
                reachable=ready,
                healthy=bool(p.hp * 2 >= p.life.maximum),
                danger=risk,
                needs_help=exposed,
            )
            log[k] += 1
            if k == "advances":
                log["still"] += int(len(possible[0]) < 2)
                ahead[id(g)] = (possible, q)
                return possible
            return route(g, p, q, reach, avoid)

        def step(g, p, path, *, safe=False):
            request = ahead.pop(id(g), None) if p.i == slot else None
            walk = room_walk if isinstance(g, base.old) else road_walk
            result = walk(g, p, path, safe=safe)
            if request and request[0] == path:
                log["arrived" if g.dist(p, request[1]) <= 5 else "stopped"] += 1
            return result

        ahead = {}
        counter = Counter()
        with (
            prior.test(slot, NAME, "standard", counter),
            patch.object(prior.P, "route", choose),
            patch.object(base.encounter, "walk", step),
            patch.object(base.old, "walk", step),
        ):
            result = what()
        log.update(
            struck=counter["near"] + counter["reach"],
            remote=counter["reach"],
            paid=counter["paid"],
        )
        return result

    for strategy in PLANS:
        log = Counter()
        road = execute(
            strategy,
            lambda: base.pilot.attempt((j, i, h, False, "base"), settings),
            log,
        )
        values = [[[log[k] for k in COLUMNS], road[4]]]
        for grid in prior.FIELDS:
            c = Counter()
            with base.pilot.supply.charges():
                paths = execute(
                    strategy,
                    lambda g=grid: base.site.engine.scenario(
                        case,
                        i,
                        key,
                        tuple(party),
                        slot,
                        cost,
                        maps,
                        g,
                        pack,
                        survey=True,
                    ),
                    c,
                )
            values.append([[c[k] for k in COLUMNS], paths])
        trials.append([strategy, values])
    return [case[0], slot, trials]


def pins():
    return [sha(Path(__file__).read_bytes()), prior.pins()]


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    if len(sys.argv) == 4:
        out.mkdir()
        (out / "inputs.txt").write_bytes(encode(pins()))
        jobs = [
            Job(
                str(i),
                [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
                timeout=1800,
            )
            for i in range(n)
        ]
        errors = []
        for t in run_jobs(jobs, n):
            if t.exitcode or t.timed_out or t.error:
                errors.append(t.stderr.decode()[-1081:])
        require(not errors and len(list(out.glob("*.json"))) == 572, str(errors[:1]))
    else:
        cfg = base.setup(src)
        for j in range(int(sys.argv[4]), 572, n):
            (out / f"{j}.json").write_bytes(encode(alternate(cfg, j)))
