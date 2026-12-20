"""Move the stone while the commander still cannot talk. No overlapping destinations or free turns."""

import json
import sys
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from strength.storage import ROOT

from . import afterguard_care as care
from .chain_catalog import require
from .station_trials import dispatch
from .timely_review import identity
from .validation import digest


def prepare(g, events):
    carrier = g.party[g.courier]
    boss = g.party[g.boss]
    require(boss.life.stable and not g.room.gate.blocked and carrier.active, "no stage")
    horizon = events[g.boss][2]
    for t in sorted({g.tick, *[v[2] for v in events.values()]}):
        g.tick = t
        for i, (_, _, due) in events.items():
            if due == t:
                g.party[i].life.heal(1)
        if t >= horizon:
            return None
        if carrier.awake:
            actor = carrier
        else:
            pick = care.path.first(g, g.party[:4], carrier.pos)
            if not pick:
                continue
            actor, trip = pick
            care.path.go(g, actor, trip)
            require(g.sight_at(actor.pos, 1, carrier.pos, 1, 5), "unreachable carrier")
            g.tick += 1
            g.courier = actor.i
        second = care.path.route(g, actor, boss.pos)
        care.path.go(g, actor, second)
        require(g.sight(actor, boss, 5), "no staging contact")
        for i, (_, _, due) in events.items():
            if t < due <= g.tick:
                g.party[i].life.heal(1)
        return t, g.tick, actor.i


def episode(args, key, r):
    take = care.trace.before_wait
    states = []

    def keep(z):
        g, e = take(z)
        states.append((deepcopy(g), e))
        return g, e

    with patch.object(care.trace, "before_wait", keep):
        expected, _ = care.combat.replay(args, key[1] in care.cases.trial.more.PACKAGES)
    require(expected == r and len(states) == 1, "changed prefix")
    g, events = states[0]
    base = care.finish.supplies(g)
    start = g.tick
    stage = prepare(g, events)
    require(base == care.finish.supplies(g), "resource creation")
    if not stage:
        return None
    require(start <= stage[0] <= stage[1], "impossible transfer")
    boss_wake = events[g.boss][2]
    pending = {i: v for i, v in events.items() if v[2] > g.tick}
    natural = deepcopy(g)
    natural.tick = max(boss_wake, g.tick)
    if not natural.soldiers[0].hp:
        natural.soldiers[0].heal(1)
    who, _, done, ok = care.finish.deliver(natural)
    require(who == stage[-1] and ok and done == natural.tick, "no handoff")
    # The courier finishes a walk first. A healer waking later has their
    # own move and action and must stand on a different square.
    records = []
    if g.tick < boss_wake:
        for h in range(1, 5):
            deadline = care.trace.cleared_at(g) + h * 600
            for n in (0, 10, 20):
                pay = care.proof(deepcopy(g), pending, deadline - n if n else None, deadline)
                require(pay and (pay[-1] < 0 or pay[-2] == who), "wrong runner")
                records.append([h, n, pay])
    return [stage, boss_wake, done, records]


def part(argv):
    *files, work, out = map(Path, argv[:-2])
    i, n = map(int, argv[-2:])
    keep = {(s, tuple(k), m) for s, k, m, data in json.loads((work / "care/sums.json").read_bytes()) if data}
    results = []
    for key, tag, inputs, (r, _) in care.cases.available(files, work / "care-cases", i, n):
        if (key[0], tag, key[2]) in keep:
            try:
                info = episode(inputs, key, r)
            except Exception as e:
                raise ValueError((key, tag)) from e
            results.append([key[0], tag, key[2], info])
    (out / f"{i}.json").write_text(json.dumps(results, separators=(",", ":")))


def report(work, tables):
    data = json.loads((work / "stage/sums.json").read_bytes())
    indices = {
        (r["seed"], r["identity"], r["variant"], r["mode"]): r for r in tables["care"] if not r["hours"]
    }
    for s, k, m, info in data:
        line = indices.pop((s, k[0], k[2], m))
        if not info:
            continue
        (started, reached, runner), wake, natural, actions = info
        require(started < wake and reached >= started and natural == max(reached, wake) + 1, "moved clock")
        for h, lead, payment in actions or [
            [h, l, [0, "wait", -1, 0, 0, -1, -1, -1]] for h in range(1, 5) for l in (0, 10, 20)
        ]:
            tables["stage"].append(
                {
                    "seed": s,
                    **identity(k),
                    "mode": m,
                    "clear": line["clear"],
                    "start": started,
                    "reached": reached,
                    "runner": runner,
                    "wake": wake,
                    "without": line["without"],
                    "natural": natural,
                    "hours": h,
                    "lead": lead,
                    "resource": payment[1],
                    "medic": payment[2],
                    "rank": payment[3],
                    "cast": payment[5],
                    "handed": natural if payment[7] < 0 else payment[7],
                }
            )
    require(not indices, "unmeasured active commander")
    return digest(data)


if __name__ == "__main__":
    if sys.argv[1] == "part":
        part(sys.argv[2:])
    else:
        *files, work = map(Path, sys.argv[1:-1])
        require(not work.resolve().is_relative_to(ROOT), "external cases")
        dispatch("afterguard_stage", [*map(str, files), str(work), str(work / "stage")], int(sys.argv[-1]))
