"""Continue a paid retreat on the nineteen matched hands, preserving the party at landing."""

import sys
from contextlib import nullcontext
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from strength.adventure import continuation_audit as base
from strength.adventure import via_fork as fork
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

care = fork.aid.care
trip = fork.trip
rules = base.trial
approach = base.st
N = 8


def stamp():
    return [
        base.stamp(),
        fork.stamp(),
        *[
            sha(Path(m.__file__).read_bytes())
            for m in (
                sys.modules[__name__],
                care,
                care.check,
                care.sortie_care,
                trip,
                trip.sortie_return,
                fork.route,
            )
        ],
    ]


def entries(source):
    for name, block in zip(("original", "farmer"), source, strict=True):
        for style, actor, index, pack, plans in block[2]:
            for grid, z, _, trace, reps, _ in plans:
                if z[1] is not None:
                    continue
                require(not reps and z[0][5] + z[0][6] == 1, "not a town retreat")
                yield [name, style, actor, grid], z, trace


def evacuate(args, info, z, trace):
    _, style, actor, _grid = info
    records = []
    homes = []
    patrol = []
    before = care.travel.arrival

    def site(g):
        patrol.extend(deepcopy(g.men))
        before(g)

    def capture(args):
        landed = []
        original = care.travel.arrival
        clone = care.travel.copy

        def take(g):
            def handle(p):
                next_ = clone(p)
                if p is g:
                    homes.append(next_)
                return next_

            with patch.object(care.travel, "copy", handle):
                original(g)
            home = homes[0]
            legs = [
                [
                    care.check.character(p, i in g.passengers),
                    care.check.character(home.team[i], i in g.passengers),
                ]
                for i, p in enumerate(g.team)
            ]
            landed.append(
                [g.tick, home.tick, list(g.passengers), g.owner_scroll, g.owner, legs]
            )

        with (
            patch.object(care.travel, "arrival", take),
            rules.try_role(style, args[1], actor)
            if style != "reserve"
            else nullcontext({}) as marks,
            base.test.pilot.supply.charges(),
        ):
            result = approach.trial(args, "prior")
        require(
            encode(result) == encode(z)
            and base.test.rules.consolidate(marks)
            == {k: v for k, v in trace.items() if k == "trail"}
            and len(landed) == len(homes) == 1,
            "arrival mismatch",
        )
        records.extend(landed)
        return digest(z), landed[0]

    with (
        patch.object(care.travel, "arrival", site),
        patch.object(care.check, "capture", capture),
    ):
        origin, receipt, initial, steps = care.observe(args)
    require(
        receipt == digest(records[0]) and origin == digest(z) and len(patrol) == 3,
        "wrong evacuation",
    )
    end = steps[-1][-1] if steps else initial
    home = homes[0]
    require(end == care.moment(home), "different supplies")
    return home, patrol, [origin, records[0], initial, steps]


def eligibility(seed, grid, status, record):
    _, arrival, initial, steps = record
    trip.inventory_at_home(status, arrival)
    prior = initial
    require(
        initial[0] == arrival[1]
        and [a[:14] for a in initial[1]] == [v[1] for v in arrival[5]]
        and len(steps) <= 6,
        "not the same moment",
    )
    for actions, now in steps:
        fork.aid.charge(prior, now, actions, arrival[2])
        prior = now
    t, ro = prior
    selected = fork.operator(ro, arrival[3])
    if not selected:
        return None
    op, method = selected
    require(set(arrival[2]) == set(range(4)), "left stone")
    voucher = [arrival[0], t, *arrival[2:5], [[p[:14], p[:14]] for p in ro]]
    return [
        trip.landing(grid, voucher, op, method, seed, k) for k in fork.route.ARRIVAL
    ]


def back(args, info, z, home, men, journeys):
    if not journeys or z[0][2] != 7:
        return []
    _, style, actor, _grid = info
    op, method = journeys[0][1:3]
    paid = fork.dispatch(home, op, method)
    require(
        paid.tick == home.tick + 1 == journeys[0][0]
        and paid.owner_scroll == journeys[0][4]
        and not paid.team[op].main
        and all(x.awake for x in men),
        "bad departure",
    )
    for i, p in enumerate(paid.team):
        stock = list(home.team[i].slots)
        if i == op and method == "slot":
            stock[6] -= 1
        require(
            p.slots == stock
            and p.hp == home.team[i].hp
            and len(p.used)
            == len(home.team[i].used) + int(i == op and method == "slot"),
            "unpaid",
        )
    paid.men = men
    paid.party = list(paid.team) + men
    out = []
    contacts = {}
    for offer in journeys:
        g = deepcopy(paid)
        for j, loss in enumerate(offer[6]):
            for p in g.team:
                if not p.life.dead:
                    g.damage(p, loss, "road-teleport/" + str(j), "force")
        hp = [[p.hp, int(p.life.dead), int(p.awake), int(bool(p.burn))] for p in g.team]
        siege = []
        if offer[5] == "on" and all(t[2] and not t[3] for t in hp):
            losses = tuple(offer[6])
            if losses not in contacts:
                with (
                    rules.try_role(style, args[1], actor)
                    if style != "reserve"
                    else nullcontext({}),
                    base.test.pilot.supply.charges(),
                ):
                    contacts[losses] = fork.series(args, g, z[0])
            siege = contacts[losses]
        out.append([hp, siege])
    return out


def examine(cfg, case, x, y):
    crew = {}
    _, _, boards, cost = cfg[0]
    active = list(entries((x, y)))
    if active:
        for title, select in [
            ("original", rules.positions),
            ("farmer", base.same_origin.archers),
        ]:
            for style, actor, ix, key, people, seat, gear in select(cfg, case):
                crew[title, style, actor] = (people, seat, key, gear)
    rows = []
    for info, z, trace in active:
        people, seat, key, gear = crew[tuple(info[:3])]
        grid = info[-1]
        args = (people, seat, case[0], grid, key, cost, boards[grid], gear, "respond")
        try:
            home, men, record = evacuate(args, info, z, trace)
            journeys = eligibility(case[0], grid, z[0], record)
            result = back(args, info, z, home, men, journeys)
        except Exception as e:
            raise ValueError((case[0], info)) from e
        rows.append([info, record, journeys, result])
    return [case[0], rows]


def worker(src, out, n, k):
    cfg = base.test.bridge.setup(src)
    for j, case, x, y in base.inputs():
        if j % n == k:
            target = out / f"{j}.json"
            if target.is_file():
                continue
            value = examine(cfg, case, x, y)
            part = target.with_suffix(".part")
            part.write_bytes(encode(value))
            part.replace(target)


def begin(src, out, n):
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()),
        "private output only",
    )
    if out.exists():
        require(
            (out / "inputs.txt").read_bytes() == encode(stamp()), "different experiment"
        )
    else:
        out.mkdir()
        (out / "inputs.txt").write_bytes(encode(stamp()))
    jobs = [
        Job(
            str(k),
            [sys.executable, "-B", __file__, str(src), str(out), str(n), str(k)],
            timeout=4200,
        )
        for k in range(n)
    ]
    errors = [
        x.stderr.decode()[-1900:]
        for x in run_jobs(jobs, n)
        if x.exitcode or x.error or x.timed_out
    ]
    require(not errors, str(errors[:2]))


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    if len(sys.argv) == 4:
        begin(src, out, n)
    else:
        worker(src, out, n, int(sys.argv[4]))
