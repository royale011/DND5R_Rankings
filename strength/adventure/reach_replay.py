"""At normal range the player need not approach an enemy. No post-roll selection."""

import sys
from collections import Counter
from contextlib import contextmanager, nullcontext
from pathlib import Path
from unittest.mock import patch

from strength.adventure import spellshot_station as station
from strength.adventure import stages_report as day
from strength.adventure import volunteer_range as firing
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import extended_mission as mission
else:
    import extended_mission as mission

card = mission.companion_cards
book = mission.companion_patrol
pilot = mission.pilot
AIR = day.play.play
guard = station.SITE
VIEWS = ("rush", "hold")
CHECKS = ("possible", "held", "aim", "blocked")


@contextmanager
def stance(hero, p, arm, tally):
    require(
        arm in VIEWS and p.far.name == "Revolver" and p.far.reach == 30,
        "unspecified range",
    )
    if arm == "rush":
        yield
        return
    original = firing.goal

    def stop(g, h, q, reach, count):
        # Only extend eligibility within the designated soldier's move.
        # Do not install another approach policy on other lanes.
        with patch.object(firing, "FOCUS", (*firing.FOCUS, "Revolver")):
            return original(g, h, q, reach, count)

    with patch.object(firing, "goal", stop), firing.stop_short(hero, p, tally):
        yield


def field(args, facts):
    actor = args[1]
    first = []
    end = []
    snapshots = []
    preliminary = AIR.field
    attach = guard.attach

    def before(*a, **kwargs):
        with book.act(actor, facts, first):
            return preliminary(*a, **kwargs)

    def receipt(g, prior, *a):
        attach(g, prior, *a)
        p = g.party[actor]
        require(
            first
            and prior.party[actor].stock["ammo"]
            == p.stock["ammo"]
            == first[-1]["left"],
            "lost inventory",
        )
        snapshots.append([g.committed.elapsed, p.hp, int(p.active), list(p.used)])

    with (
        patch.object(AIR, "field", before),
        patch.object(guard, "attach", receipt),
        book.act(actor, facts, end, area=guard, arriving=first),
    ):
        raw = day.play.trial(args, "prior")
    stats = day.assess(raw[0], raw[1], actor)
    require(
        first
        and all(v == first[0] for v in first)
        and len(snapshots) == len(end)
        and bool(end) == bool(stats["arrived"])
        and all(v == snapshots[0] for v in snapshots)
        and all(v == end[0] for v in end),
        "different continuation",
    )
    return [
        raw,
        [first[0][k] for k in book.FIELDS],
        snapshots[0] if snapshots else [],
        [end[0][k] for k in book.FIELDS] if end else [],
    ]


def vault(args, leader, bag, maps):
    team, slot, seed, grid, key, cost, *_ = args
    records = []
    finish = mission.engine.base.end.full.finish

    def follow(room):
        p = room.party[slot]
        values = finish(room)
        records.append(
            [p.stock["ammo"], p.rounds_left, int(getattr(p.life, "cheated", False))]
        )
        return values

    uses = Counter()
    with (
        mission.costed(leader, slot, uses),
        patch.object(mission.engine.base.end.full, "finish", follow),
    ):
        result = mission.engine.scenario(
            (seed,), 0, key, team, slot, cost, maps, grid, bag, survey=True
        )
    require(len(records) == 2 and records[0][:2] == records[1][:2], "changed entrance")
    return [result, records, [uses[k] for k in mission.KEYS]]


def setup(source):
    rows, cfg = card.config(source)
    settings = cfg["ordinary"]
    gear = {
        (ix, h): meta
        for ix, h, _, m, _, meta in rows
        if m == "ordinary" and meta["body"] == "Gunslinger"
    }
    maps, errors = mission.engine.base.end.full.verify_geometry()
    require(not errors["quarantined"] and len(gear) == 9, "missing role or geometry")
    return settings, gear, maps


def one(config, j):
    (deck, opt, boards, cost), gear, maps = config
    case = pilot.draws()[j]
    seed = case[0]
    party, slot, bags = pilot.assign(case, opt)
    rows = []
    for ix, (key, hands) in enumerate(deck):
        h = pilot.choice(hands, seed, slot)
        if (ix, h) not in gear:
            continue
        leader, _, bags[slot] = hands[h]
        party[slot] = leader
        pack = pilot.forge.kits.provision(tuple(bags))
        fight = key[0] != station.early.NAME and gear[ix, h]["role"] != "Pistolero"
        results = []
        for g in mission.second_mission.road.GRIDS:
            args = tuple(party), slot, seed, g, key, cost, boards[g], pack, "respond"
            pairs = []
            for arm in VIEWS:
                visit = Counter()
                count = Counter()
                try:
                    with pilot.supply.charges():
                        with stance(slot, leader, arm, visit):
                            a = field(args, gear[ix, h])
                        with (
                            stance(slot, leader, arm, count) if fight else nullcontext()
                        ):
                            b = vault(args, leader, pack, maps) if fight else None
                except Exception as e:
                    raise ValueError((seed, key, g, arm)) from e
                pairs.append(
                    [a, b, [visit[k] for k in CHECKS], [count[k] for k in CHECKS]]
                )
            results.append(pairs)
        rows.append([ix, h, results])
    require(len(rows) == 8, "wrong jobs")
    return [seed, slot, rows]


def stamp():
    return [
        mission.version(),
        station.stamp(),
        sha(Path(__file__).read_bytes()),
        sha(Path(firing.__file__).read_bytes()),
    ]


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    if len(sys.argv) == 4:
        out.mkdir()
        (out / "inputs.txt").write_bytes(encode(stamp()))
        jobs = [
            Job(
                str(i),
                [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
                timeout=3800,
            )
            for i in range(n)
        ]
        errors = [
            x.stderr.decode()[-1730:]
            for x in run_jobs(jobs, n)
            if x.exitcode or x.error or x.timed_out
        ]
        require(not errors, str(errors[:1]))
    else:
        cfg = setup(src)
        for j in range(int(sys.argv[4]), 572, n):
            (out / f"{j}.json").write_bytes(encode(one(cfg, j)))
