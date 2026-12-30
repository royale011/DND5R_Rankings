"""A conditional second sortie to already seen ground. Does not reopen an unobserved battle."""

import json
import lzma
import sys
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from strength.adventure import fort_map, secure_day, watch_trail
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import travel_triage as test
else:
    import travel_triage as test

care = test.care
portal = care.travel
SITES = watch_trail.SLOTS
trip = test.trip
ARRIVAL = ("once", "studied", "linked")


def qualified(last):
    return (
        [i for i, b in enumerate(last) if b[9] and b[10] and trip.check(b[:14], False)]
        if all(p[6] and p[2] * 2 > p[3] for p in last)
        else []
    )


def candidates(archive):
    with lzma.open(archive / test.TAPE) as f:
        for j, case in enumerate(check_cases()):
            seed, rows = json.loads(next(f))
            require(seed == case[0], "changed home vote")
            include = []
            for i, h, g, stamp, original, initial, turns in rows:
                t, actors = turns[-1][-1] if turns else initial
                casters = qualified(actors)
                if casters:
                    include.append(
                        (
                            i,
                            h,
                            g,
                            min(casters),
                            t,
                            digest([stamp, original, initial, turns]),
                            actors,
                        )
                    )
            yield j, case, include
        require(not f.read(1), "surplus")


def check_cases():
    return care.replay.replay.model.fresh()


def split(args, at, actor):
    current = []
    moments = []
    departure = []
    send = portal.arrival

    def note(g):
        departed = sum(1 << (i - 4) for i in g.taken_out)
        spotted = sum(
            1 << (p.i - 4)
            for p in g.men
            if p.i not in g.taken_out
            and p.hp > 0
            and any(t.awake and g.sight(t, p) for t in g.team)
        )
        departure.append([g.tick, departed, spotted])
        return send(g)

    initial = care.moment
    native = portal.patrol.After.continue_guard

    def final(g):
        current[:] = [g]
        return initial(g)

    def observe(g):
        original = g.queue

        class Queue(list):
            looping = False

            def __deepcopy__(self, memo):
                return deepcopy(original, memo)

            def __iter__(self):
                if self.looping:
                    yield from super().__iter__()
                    return
                self.looping = True
                try:
                    for uid in super().__iter__():
                        yield uid
                        if g.tick == at + 1 and uid == actor and g.departed:
                            # The native loop has just expired the off-board
                            # actor's previous effects at that initiative slot.
                            require(not moments, "extra return point")
                            moments.append(deepcopy(g))
                finally:
                    self.looping = False

        g.queue = Queue(original)
        try:
            return native(g)
        finally:
            g.queue = original

    with (
        patch.object(portal.patrol.After, "continue_guard", observe),
        patch.object(care, "moment", final),
        patch.object(portal, "arrival", note),
    ):
        quote = care.observe(args)
    require(len(current) == 1 and len(moments) <= 1, "missing departure")
    require(len(departure) == 1, "not leaving the road")
    return moments[0] if moments else None, current[0], digest(quote), departure[0]


def stop(g):
    if g is None:
        return "prior"
    if not any(x.hp and x.active for x in g.enemy.values()) and not any(
        x.life.dying for x in g.men
    ):
        return "cleared"
    if not any(x.hp or x.life.dying for x in g.men):
        return "fallen"
    return "active"


def dispatch(home, operator):
    # The whole original team explicitly elects to travel in this branch.
    require(set(home.passengers) == set(range(4)), "not together")
    s = deepcopy(home)
    s.tick += 1
    for i in s.queue:
        if i not in range(4):
            continue
        s.owner = i
        p = s.party[i]
        s.turn_start(p)
        if i == operator:
            require(
                p.awake
                and not p.rage
                and not p.silenced
                and all(h.awake and s.sight(p, h, 10) for h in s.party),
                "missing consent or sight",
            )
            p.spent = False
            p.main = True
            stock = p.slots[6]
            rank = p.pay("Teleport", 7)
            require(rank == 7 and p.slots[6] == stock - 1, "unfunded seventh level")
            p.main = False
            s.turn_end(p)
            return s
        s.turn_end(p)
    raise ValueError("cannot act")


def engage(g, home, leader):
    cells = set(SITES)
    require(len(cells) == 4 and cells <= g.floor, "unrecognized coordinates")
    # Re-entry boundary: do not select a new point by observing the post-exit fight.
    if any(not cells.isdisjoint(x.tiles) for x in g.present()):
        return ["occupied"]
    g.departed = False
    g.delay = None
    g.locked = False
    g.team = home.team
    g.party[:4] = home.team
    g.owner = leader
    g.clock.claim(leader, g.tick)
    g.unplayed.update(v for v in g.queue[g.queue.index(leader) + 1 :] if v in range(4))
    g.signal = None
    g.held_spell = None
    for i, p in enumerate(g.team):
        p.pos = SITES[i]
        p.active = True
        p.check()
    require(
        g.team[leader].spent and g.committed_trip,
        "free turn",
    )
    g.audit()
    start = g.tick
    end = "window"
    for tick in range(start, 61):
        if tick == start:
            queue = g.queue[g.queue.index(leader) + 1 :]
        else:
            g.tick = tick
            g.assigned.clear()
            g.unplayed = set(range(7))
            queue = g.queue
        for uid in queue:
            if uid in g.taken_out:
                continue
            g.round_turn(uid)
            if not any(x.hp and x.active for x in g.enemy.values()):
                end = "cleared"
                break
        g.audit()
        if end == "cleared":
            break
        if not any(x.hp or x.life.dying for x in (*g.team, *g.men)):
            end = "fallen"
            break
    battle = g.tick
    if end == "cleared":
        g.finished = "cleared"
        watch_trail.Ambush.rescue(g)
    # Keep the original civilian IDs. Only living, stable people on a cleared
    # field are newly accepted, with ongoing harm and pursuit checked separately.
    sent = sum(1 << (j - 4) for j in g.taken_out)
    released = secure_day.observe(g.party[4:7], 7 if end == "cleared" else sent)
    party = secure_day.observe(g.team, 15 if end == "cleared" else 0)
    return [
        "resumed",
        start,
        battle,
        g.tick,
        end,
        sent,
        released.safe,
        released.dead,
        party.safe,
        party.dead,
        sum(len(h.used) for h in g.team),
    ]


def examine(args, expect, actor, at, roster):
    field, home, stamp, leaving = split(args, at, actor)
    require(stamp == expect and home.tick == at, "different care")
    # Known original marching positions. All four began on this footprint.
    require(
        all(fort_map.gap(args[3], SITES[actor], p) <= 10 for p in SITES),
        "not a recognized landmark",
    )
    paid = dispatch(home, actor)
    receipt = [
        at,
        home.tick,
        list(range(4)),
        home.owner_scroll,
        home.owner,
        [[a[:14], a[:14]] for a in roster],
    ]
    options = [
        trip.landing(args[3], receipt, actor, "slot", args[2], k) for k in ARRIVAL
    ]
    require(
        all(t[0] == at + 1 and t[3] == paid.party[actor].slots[6] for t in options),
        "payment discrepancy",
    )
    reason = stop(field)
    prefix = (
        [reason, None, None, None]
        if field is None
        else [
            reason,
            field.tick,
            sum(e.hp for e in field.enemy.values()),
            care.replay.details(field),
        ]
    )
    cases = []
    alternate = {}
    for option in options:
        losses = tuple(option[6])
        if losses not in alternate:
            travelers = deepcopy(paid)
            harms = []
            for i, harm in enumerate(losses):
                for h in travelers.team:
                    if not h.life.dead:
                        travelers.damage(h, harm, "road-teleport/" + str(i), "force")
                harms.append(
                    [
                        [h.hp, int(h.life.dead), int(h.life.dying)]
                        for h in travelers.team
                    ]
                )
            alternate[losses] = travelers, harms
        arrived, harm_log = alternate[losses]
        result = None
        if reason == "active" and option[5] == "on":
            result = engage(deepcopy(field), deepcopy(arrived), actor)
        cases.append([harm_log, result])
    return [stamp, actor, at, options, prefix, leaving, cases]


def worker(src, archive, folder, n, i):
    linked = care.replay.replay.led
    start, _, cfg = linked.prepare(src)
    jobs, opt, panels, cost = cfg
    deck = linked.bundles(start)
    for j, case, active in candidates(archive):
        if j % n != i:
            continue
        crew, slot = care.replay.replay.base.groups.crew(case, opt)
        assigned = list(linked.assigned(case, deck))
        result = []
        for ix, h, g, op, at, before_pin, roster in active:
            key, k, pack = assigned[ix]
            require(h == k, "changed hand")
            crew[slot] = jobs[key][h][0]
            args = (
                tuple(crew),
                slot,
                case[0],
                g,
                key,
                cost,
                panels[g],
                pack,
                "respond",
            )
            try:
                record = examine(args, before_pin, op, at, roster)
            except Exception as ex:
                raise ValueError((case[0], ix, g, str(ex))) from ex
            result.append([ix, h, g, *record])
        (folder / f"{j}.json").write_bytes(encode([case[0], result]))


def run(src, archive, out, n):
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    out.mkdir()
    jobs = [
        Job(
            str(i),
            [
                sys.executable,
                "-B",
                __file__,
                str(src),
                str(archive),
                str(out),
                str(n),
                str(i),
            ],
            timeout=2400,
        )
        for i in range(n)
    ]
    errors = []
    for a in run_jobs(jobs, n):
        if a.exitcode or a.error or a.timed_out:
            errors.append([a.key, a.stderr.decode()[-1200:]])
    require(not errors, str(errors[:2]))


if __name__ == "__main__":
    src, archive, out = map(Path, sys.argv[1:4])
    n = int(sys.argv[4])
    if len(sys.argv) == 5:
        run(src, archive, out, n)
    else:
        worker(src, archive, out, n, int(sys.argv[5]))
