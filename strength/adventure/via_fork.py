"""A paid trip to the named fork, never a free teleport to the target.
An uncontested approach to a *newly starting* siege is an explicit control.
"""

import json
import lzma
import sys
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from strength.adventure import back_on_trail as route
from strength.adventure import (
    intervention_trials,
    relay_march,
    relay_stock,
    secure_portal,
    watch_carry,
    watch_signal,
)
from strength.adventure import stages_report as audit
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

play = audit.play
vr = play.play
aid = route.test
trip = route.trip
road = trip.road
FIRST_LEG = (
    900  # 4.5 miles @ 3 miles per hour. The approach handles the last half mile.
)


def operator(actor, scroll):
    # Four willing adults in the same space, each above half HP.
    if not all(p[6] and p[2] * 2 > p[3] for p in actor):
        return None
    casters = route.qualified(actor)
    if casters:
        return min(casters), "slot"
    if (
        scroll is not None
        and actor[scroll][13]
        and trip.check(actor[scroll][:14], False)
    ):
        return scroll, "scroll"
    return None


def cohorts():
    with (
        lzma.open(aid.PUBLIC / aid.TAPE) as f,
        lzma.open(trip.PUBLIC / trip.TAPE) as a,
        lzma.open(road.PUBLIC / road.TAPE) as b,
    ):
        for j, c in enumerate(route.check_cases()):
            seed, cs = json.loads(next(f))
            v, ac = json.loads(next(a))
            v2, cs2 = json.loads(next(b))
            require(seed == v == v2 == c[0], "new opening")
            field = {
                (row[0], row[2]): row
                for row in cs2
                if row[3] == "respond" and sum(row[4][5:7])
            }
            arms = []
            for (i, h, g, sig, ref, initial, steps), (ix, which, m, flag, prior) in zip(
                cs, ac, strict=True
            ):
                raw = field.pop((i, g))
                require(
                    (i, h, g, sig, ref) == (ix, which, m, flag, digest(prior))
                    and sig == digest(raw[4:])
                    and raw[1] == h,
                    "unmatched return",
                )
                t, ro = steps[-1][-1] if steps else initial
                select = operator(ro, prior[3])
                if not select:
                    continue
                op, kind = select
                status = raw[4]
                record = [
                    prior[0],
                    t,
                    prior[2],
                    prior[3],
                    prior[4],
                    [[p[:14], p[:14]] for p in ro],
                ]
                options = [
                    trip.landing(g, record, op, kind, seed, k) for k in route.ARRIVAL
                ]
                remaining = [
                    (p[10] - int(kind == "slot" and n == op)) * p[9]
                    for n, p in enumerate(ro)
                ]
                reserve = sum(remaining) + int(options[0][4] is not None)
                require(
                    min(remaining) >= 0
                    and prior[2] == [0, 1, 2, 3]
                    and all(x[:5] == options[0][:5] for x in options),
                    "payment or stone",
                )
                arms.append(
                    [
                        i,
                        h,
                        g,
                        op,
                        kind,
                        t,
                        digest([sig, ref, initial, steps]),
                        status,
                        options,
                        reserve,
                        prior[3],
                        ro,
                    ]
                )
            require(not field, "lost departure")
            yield j, c, arms
        require(not f.read(1) and not a.read(1) and not b.read(1), "more openings")


def dispatch(home, op, kind):
    require(
        set(home.passengers) == set(range(4)) and not hasattr(home, "fork_paid"),
        "missing or duplicate traveller",
    )
    home.fork_paid = True
    if kind == "slot":
        return route.dispatch(home, op)
    require(kind == "scroll" and home.owner_scroll == op, "not the reader")
    s = deepcopy(home)
    s.tick += 1
    for uid in s.queue:
        if uid not in range(4):
            continue
        p = s.team[uid]
        s.owner = uid
        s.turn_start(p)
        if uid == op:
            require(
                p.awake
                and not p.rage
                and not p.silenced
                and not p.handled
                and any(p.level(k) == 13 for k in secure_portal.SCROLL_CLASSES)
                and all(t.awake and s.sight(p, t, 10) for t in s.team),
                "cannot read here",
            )
            p.main = False
            p.handled = True
            s.owner_scroll = None
            s.turn_end(p)
            return s
        s.turn_end(p)
    raise ValueError("no turn")


def transfer(args, arm):
    _, _, _, op, kind, t, pin, status, options, _reserve, holder, ro = arm
    men = []
    prior = route.portal.arrival

    def register(g):
        require(
            set(g.taken_out) == {4, 5, 6} and status[0] == status[2] == 7,
            "other people still on trail",
        )
        men.extend(deepcopy(g.men))
        return prior(g)

    with patch.object(route.portal, "arrival", register):
        _, home, stamp, leaving = route.split(args, t, op)
    require(
        stamp == pin
        and leaving[1:] == [7, 0]
        and home.tick == t
        and home.owner_scroll == holder
        and [v.i for v in men] == [4, 5, 6]
        and all(v.awake for v in men),
        "different treatment",
    )
    paid = dispatch(home, op, kind)
    require(
        paid.tick == t + 1 == options[0][0]
        and paid.owner_scroll == options[0][4]
        and not paid.team[op].main,
        "missing second trip",
    )
    for i, p in enumerate(paid.team):
        before = ro[i]
        slots = list(before[16])
        if i == op and kind == "slot":
            slots[6] -= 1
        require(
            p.slots == slots
            and p.hp == before[2]
            and len(p.used) == before[12] + int(i == op and kind == "slot"),
            "unearned payment",
        )
    paid.men = men
    paid.party = list(paid.team) + men
    return paid


def siege(args, paid, status):
    # Three people in town. None is an escort, a watcher or a second courier.
    require(all(p.awake and not p.burn for p in paid.team), "missing handoff")
    holder = paid.owner_scroll
    native = play.relay_station.observe
    notes = []
    start = play.FIRST.Delivery.attach
    finish = play.FIRST.finish

    def march(seed, terrain, *, turns, progress):
        require(progress == 70 and turns >= paid.tick + FIRST_LEG, "skipped the road")
        return native(seed, terrain, turns=turns, progress=0)

    def reader(team):
        require(tuple(p.i for p in team) == tuple(range(4)), "missing owner")
        return holder

    def attach(s, g, d, *a):
        start(s, g, d, *a)
        require(
            s.owner_scroll == holder
            and s.keeper == 0
            and not s.escorts
            and s.committed.elapsed >= paid.tick + FIRST_LEG,
            "changed inventory",
        )
        notes.append(
            [
                s.committed.elapsed,
                [p.hp for p in s.party[:4]],
                [sum(p.slots[6:]) for p in s.party[:4]],
                s.owner_scroll,
                digest(
                    [
                        [watch_carry.ledger(p) for p in s.party[:4]],
                        s.keeper,
                        list(s.goods.bottles),
                    ]
                ),
            ]
        )

    def bypass(*v, register, method):
        # No new mountain encounter is invented in this favorable branch.
        # A live obstruction on the trail makes this control inapplicable.
        require(method == "respond", "different plan")
        g = deepcopy(paid)
        for p in g.men:
            p.active = False
        if not hasattr(g, "goods"):
            g.goods = relay_stock.Satchels(g.team, relay_stock.STOCK["ordinary"])
        require(not g.review["divine"], "prior intervention")
        for p in g.party:
            p.divine = int(p.level("Cleric") >= 10)
            p.ordeal = p.handled = p.boosted = False
        g.finished = "bypass"
        register.append(status)
        d = relay_march.Departure(tuple(range(4)), (), (), 0, 0, FIRST_LEG, "march")
        return g, d

    def arrive(g, *values, **kw):
        outcome = finish(g, *values, **kw)
        require(
            g.finished == "bypass"
            and not outcome["patrol"]
            and status[2] == 7
            and all(not t.active and t.hp and not t.life.dead for t in g.men),
            "lost evacuees",
        )
        outcome["patrol"] = status[2].bit_count()
        return outcome

    with (
        patch.object(play.FIRST, "finish", arrive),
        patch.object(vr, "field", bypass),
        patch.object(secure_portal, "reader", reader),
        patch.object(play.relay_station, "observe", march),
        patch.object(play.FIRST.Delivery, "attach", attach),
    ):
        result = play.trial(args, "prior")
    require(
        notes
        and all(v == notes[0] for v in notes)
        and result[2] == [0, 7, 0, 0]
        and result[0] == status[:11],
        "militia left town",
    )
    # status[10] is the earlier patrol's actual clearance. This branch
    # has a separate path, so the old "cleared before arrival" audit
    # must not validate it by changing the historical flag.
    details = play.archived.checks.terms.details(result[1][0])
    delivered = result[1][1][play.RESULT.index("delivery")]
    require(
        details["arrived"] == 1
        and details["task"] <= delivered == int(bool(result[3])),
        "missing handoff",
    )
    return [notes[0], result]


def series(args, g, status):
    original = play.FIRST.Delivery.address

    def shift(room, event):
        key = original(room, event)
        require(key.startswith("fort/"), "other address")
        return key if not rep else f"{key}/station-repeat/{rep}"

    observations = []
    with patch.object(play.FIRST.Delivery, "address", shift):
        for rep in range(intervention_trials.STEPS[-1]):
            value = siege(args, g, status)
            require(
                not observations or observations[0][0] == value[0], "repeated travel"
            )
            observations.append(value)
    return observations


def examine(args, arm):
    paid = transfer(args, arm)
    attempts = []
    outcomes = {}
    for outcome in arm[8]:
        key = tuple(outcome[6])
        if key not in outcomes:
            g = deepcopy(paid)
            for j, loss in enumerate(key):
                for p in g.team:
                    if not p.life.dead:
                        g.damage(p, loss, "road-teleport/" + str(j), "force")
            hp = [
                [p.hp, int(p.life.dead), int(p.awake), int(bool(p.burn))]
                for p in g.team
            ]
            outcomes[key] = [g, hp, None]
        g, hp, stored = outcomes[key]
        if outcome[5] == "on" and all(t[2] and not t[3] for t in hp):
            if stored is None:
                stored = series(args, g, arm[7])
                outcomes[key][2] = stored
        else:
            stored = None
        attempts.append([hp, stored])
    return [*arm[:3], digest(arm), attempts]


def worker(src, folder, n, i):
    cards, _, cfg = vr.led.prepare(src)
    deck = vr.led.bundles(cards)
    jobs, opt, boards, cost = cfg
    for j, c, arms in cohorts():
        if j % n != i:
            continue
        crew, slot = vr.base.groups.crew(c, opt)
        poses = list(vr.led.assigned(c, deck))
        rows = []
        for arm in arms:
            ix, h, grid = arm[:3]
            if arm[7][2] != 7:
                continue
            key, hand, pack = poses[ix]
            require(h == hand, "wrong career")
            crew[slot] = jobs[key][hand][0]
            args = (
                tuple(crew),
                slot,
                c[0],
                grid,
                key,
                cost,
                boards[grid],
                pack,
                "respond",
            )
            try:
                rows.append(examine(args, arm))
            except Exception as e:
                raise ValueError((j, c[0], ix, grid)) from e
        (folder / f"{j}.json").write_bytes(encode([c[0], rows]))


def stamp():
    return [
        sha(Path(__file__).read_bytes()),
        list(intervention_trials.STEPS),
        audit.metadata(),
        *[sha((x.PUBLIC / x.TAPE).read_bytes()) for x in (road, trip, aid)],
        *[
            sha(Path(x.__file__).read_bytes())
            for x in (
                route,
                aid,
                trip,
                route.care,
                trip.sortie_return,
                relay_march,
                watch_signal,
            )
        ],
    ]


def run(src, out, n):
    require(
        not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve())
        and 1 <= n <= 16,
        "invalid output",
    )
    out.mkdir()
    (out / "inputs.txt").write_bytes(encode(stamp()))
    jobs = [
        Job(
            str(i),
            [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
            timeout=3200,
        )
        for i in range(n)
    ]
    errors = [
        x.stderr.decode()[-1580:]
        for x in run_jobs(jobs, n)
        if x.exitcode or x.timed_out or x.error
    ]
    require(not errors, str(errors[:1]))


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    if len(sys.argv) == 4:
        run(src, out, n)
    else:
        worker(src, out, n, int(sys.argv[4]))
