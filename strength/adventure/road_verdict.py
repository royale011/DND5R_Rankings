"""Record who was safe at the road, before orders or losses at the fort."""

import sys
from pathlib import Path
from unittest.mock import patch

from strength.adventure import volunteer_rescue as replay
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

ORDERS = ("respond", "stand")


def details(g):
    # Ids stay bound even when one group left; never enumerate a shortened roster.
    seen = sorted(g.party[4:7], key=lambda x: x.i)
    require([p.i for p in seen] == [4, 5, 6], "lost original patrol")

    def bits(test):
        return sum(1 << (p.i - 4) for p in seen if test(p))

    return [
        g.tick,
        bits(lambda p: p.hp > 0),
        bits(lambda p: p.life.stable),
        bits(lambda p: p.life.dead),
        bits(lambda p: p.life.dying),
        bits(lambda p: p.burn),
        bits(lambda p: p.active),
        bits(lambda p: p.vanish is not None),
        sum(p.hp > 0 for p in g.enemy.values()),
        sum(p.active and bool(p.hp) for p in g.enemy.values()),
    ]


def intercept(args):
    settle = replay.base.timing.study.settle
    transit = replay.trip.arrival
    after = replay.road.After.continue_guard
    original = replay.field
    home = replay.trip.travel.resolve
    ledger = []
    before = []
    receipts = []
    ends = []
    lands = []

    class Reached(Exception):
        pass

    def checkpoint(g, *a):
        before.append(details(g))
        result = settle(g, *a)
        _, s = result
        ends.append([s.finished, details(s)])
        return result

    def record_home(rng, kind):
        answer = home(rng, kind)
        lands.append([kind, *answer])
        return answer

    def transported(g):
        before.append(details(g))
        require(len(set(g.taken_out)) == len(g.taken_out), "repeated passenger")
        with patch.object(replay.trip.travel, "resolve", record_home):
            transit(g)
        arrived = sum(1 << (i - 4) for i in g.taken_out)
        roster = sum(1 << (t[0] - 4) for t in g.receipt["passengers"] if t[0] >= 4)
        require(
            roster == arrived
            and all(p.awake and p.i in g.yes for p in g.men if p.i in g.taken_out),
            "wrong travellers",
        )
        receipts.append(
            [
                arrived,
                g.book["actor"],
                g.book["trip"],
                g.book["cast"],
                g.book["scroll"],
                details(g),
            ]
        )
        if arrived == 7:
            ends.append(["away", details(g)])

    def remaining(g):
        record = after(g)
        ends.append([record[5], details(g)])
        return record

    def capture(*a, **kwargs):
        reg = kwargs["register"]
        try:
            original(*a, **kwargs)
        except replay.Departed:
            pass
        require(len(reg) == 1, "fork before verdict")
        ledger.append(reg[0])
        # The remaining day comes from the original verified run with the exact same record.
        raise Reached

    with (
        patch.object(replay.base.timing.study, "settle", checkpoint),
        patch.object(replay.trip, "arrival", transported),
        patch.object(replay.road.After, "continue_guard", remaining),
        patch.object(replay, "field", capture),
    ):
        try:
            replay.attempt(*args)
        except Reached:
            pass
    require(
        len(before) == len(ends) == len(ledger) == 1
        and len(lands) == len(receipts) <= 1,
        "incomplete evidence",
    )
    return [ledger[0], before[0], ends[0], lands, receipts]


def row(case, config, deck):
    seed = case[0]
    jobs, opt, panels, cost = config
    crew, slot = replay.base.groups.crew(case, opt)
    observations = []
    for ix, (key, hand, pack) in enumerate(replay.led.assigned(case, deck)):
        crew[slot] = jobs[key][hand][0]
        for mode, panel in sorted(panels.items()):
            for order in ORDERS:
                args = (tuple(crew), slot, seed, mode, key, cost, panel, pack, order)
                try:
                    result = intercept(args)
                except Exception as exc:
                    raise ValueError((seed, ix, mode, order)) from exc
                observations.append([ix, hand, mode, order, *result])
    return [seed, observations]


def run(folder, roles, n):
    require(
        1 <= n <= 16 and not folder.resolve().is_relative_to(ROOT.resolve()),
        "use external folder",
    )
    folder.mkdir()
    work = [
        Job(
            str(i),
            [sys.executable, "-B", __file__, str(folder), str(roles), str(n), str(i)],
            timeout=4200,
        )
        for i in range(n)
    ]
    errors = []
    for job in run_jobs(work, n):
        if job.exitcode or job.error or job.timed_out:
            errors.append([job.key, job.exitcode, job.stderr.decode()[-920:]])
    require(not errors, str(errors[:2]))
    require(len(list(folder.glob("*.json"))) == 572, "lost opening")


if __name__ == "__main__":
    dest, inputs = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    if len(sys.argv) == 4:
        run(dest, inputs, n)
    else:
        setup, _, cfg = replay.led.prepare(inputs)
        cards = replay.led.bundles(setup)
        for draw in replay.model.fresh()[int(sys.argv[4]) :: n]:
            (dest / f"{draw[0]}.json").write_bytes(encode(row(draw, cfg, cards)))
