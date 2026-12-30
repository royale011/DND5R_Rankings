"""Match conditional blast follow-ups against the independent approach. Never rebuild the upper floor."""

import json
import lzma
import sys
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from strength.adventure import blast_status as track
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import carrier_outcomes as study
else:
    import carrier_outcomes as study

test = study.test


def stamp():
    return [
        track.stamp(),
        test.stamp(),
        sha(Path(__file__).read_bytes()),
        sha((study.PUBLIC / study.TAPE).read_bytes()),
    ]


def descend(g):
    # Conditional only: the occupied line still holds and the lower twenty
    # feet remain passable. Never infer this from a destroyed upper room.
    p = g.party[g.holding]
    if not (
        g.out
        and g.second == p.i
        and p.carry
        and not g.loose
        and p.active
        and p.hp
        and p.awake
        and g.line == p.i
        and g.knot
        and not p.flying
        and not p.floating
        and not p.life.prone
        and 0 < p.pos[2] <= 20
    ):
        return None
    if any(t.active and t is not p and t.i not in g.absent for t in g.party):
        return None
    lane = g.shaft[p.i]
    at = p.path
    original = g.tick
    before = track.passage.watch_carry.ledger(p)
    require(
        all(not g.sight(t, p, 10) for t in g.guards)
        and g.queue[0] == p.i
        and p.speed >= 20,
        "not an immediate move",
    )
    g.turn += 1
    g.rng.round = g.turn
    g.advance()
    g.owner = p.i
    for person in g.party:
        person.spent = False
    g.move(p)
    route = lane["cells"][at : p.path + 1]
    labels = lane["steps"][at : p.path]
    prices = lane["costs"][at : p.path]
    require(
        g.tick == original + 1
        and p.pos[2] == 0
        and p.i not in g.out
        and p.hp > 0
        and p.carry
        and set(labels) <= {"shaft", "rubble"}
        and all(x == 5 for x in prices)
        and before[6:8] == track.passage.watch_carry.ledger(p)[6:8],
        "unexpected movement or payment",
    )
    return [
        p.i,
        original,
        g.tick,
        route,
        labels,
        p.speed,
        bool(p.main),
        bool(p.bonus),
        track.last(g),
    ]


def inspect(g, summary, prior):
    before = track.last(g)
    post = deepcopy(g)
    unresolved = []
    gravity = None
    extra = None
    saves = None
    try:
        gravity = track.gravity(post, prior)
    except ValueError as ex:
        if str(ex) not in (
            "occupied landing",
            "review feasible Feather Fall",
            "unsupported timing or flight",
        ):
            raise
        unresolved.append(str(ex))
    descent = None
    if (
        gravity is not None
        and not summary["delivered"]
        and not track.passage.eligible(track.last(post))
    ):
        descent = descend(post)
    if (
        gravity is not None
        and not summary["delivered"]
        and track.passage.eligible(track.last(post))
    ):
        if post.out:
            extra = track.passage.follow(post)
        elif any(q.i not in post.absent and not q.pos[2] and q.hp for q in post.party):
            unresolved.append("unaccompanied walker")
        else:
            saves = track.uncovered(post)
    return [before, gravity, extra, saves, unresolved, descent]


@contextmanager
def audit(modes):
    events = []
    old = track.choice_giant.finish

    def check(g):
        if g.condition not in modes:
            return old(g)
        seal = track.rod.assignment_entry.entrance(g)
        previous = g.deadline
        hp = []

        def blast():
            hp.append([v.hp for v in g.party])
            return previous()

        with patch.object(g, "deadline", blast):
            result = old(g)
        summary = dict(zip(track.choice_giant.METRICS, result, strict=True))
        require(summary["acquired"] and len(hp) == 1, "missing endpoint")
        marks = track.exit_masks.census(g, summary)
        events.append([g.condition, seal, marks, *inspect(g, summary, hp[0])])
        return result

    with patch.object(track.choice_giant, "finish", check):
        yield events


def eligible(block):
    return [
        k
        for k, z in zip(
            study.OLD.JOBS, test.T.assignment_entry.outcomes(block[1]), strict=True
        )
        if z["acquired"] and (not z["delivered"] or z["blast"])
    ]


def one(cfg, j, source):
    seed, slot, rows = source
    case = test.roster()[j]
    deck, opts, _, _ = cfg[0]
    crew, k, bags = test.T.pilot.assign(case, opts)
    require(k == slot and case[0] == seed, "wrong case")
    results = []
    for name, idx, h, kit, boards in rows:
        key, cards = deck[idx]
        require(
            key[0] == name and h == test.T.pilot.choice(cards, seed, slot),
            "unpaired class",
        )
        crew[slot], _, bags[slot] = cards[h]
        ship = test.T.pilot.forge.kits.provision(tuple(bags))
        require(test.T.pilot.pack_info(ship) == tuple(kit), "loadout")
        for grid, variants in boards:
            args = cfg, case, idx, key, tuple(crew), slot, grid, ship, "reserve", 0
            for i, (block, notes) in enumerate(variants):
                modes = eligible(block)
                if not modes:
                    continue
                order, release = test.RULES[i]
                try:
                    with audit(modes) as events:
                        actual = (
                            test.grasp.try_case(args, order)
                            if release
                            else [test.base_case(args, order), {}]
                        )
                    require(
                        encode(actual) == encode([block, notes])
                        and [entry[0] for entry in events] == modes,
                        "altered prior",
                    )
                except Exception as ex:
                    raise ValueError((j, name, grid, i)) from ex
                results.append([name, grid, i, events])
    return [seed, digest(source), results]


def run(src, out, n):
    require(
        1 <= n <= 16
        and not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve()),
        "private scratch",
    )
    out.mkdir()
    (out / "inputs.txt").write_bytes(encode(stamp()))
    jobs = [
        Job(
            str(i),
            [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
            timeout=3300,
        )
        for i in range(n)
    ]
    errors = [
        t.stderr.decode()[-1244:]
        for t in run_jobs(jobs, n)
        if t.exitcode or t.timed_out or t.error
    ]
    require(not errors, str(errors[:2]))


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    if len(sys.argv) == 4:
        run(src, out, n)
    else:
        cfg = test.T.core.bridge.setup(src)
        with lzma.open(study.PUBLIC / study.TAPE) as states:
            for j, line in enumerate(states):
                if j % n == int(sys.argv[4]):
                    (out / f"{j}.json").write_bytes(
                        encode(one(cfg, j, json.loads(line)))
                    )
