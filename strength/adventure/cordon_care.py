"""After the battle, use actual travel and a public deadline to schedule the last intervention."""

import json
import sys
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from unittest.mock import patch

from . import afterguard_policy as policy
from . import afterguard_report as prior
from . import afterguard_stage as stage
from .chain_catalog import require
from .station_trials import dispatch
from .validation import digest

care = stage.care
PLANS = ("standard", "tight", "early", "wait")
MODES = ("square", "alternating")


@dataclass(frozen=True)
class Aid:
    resource: str
    rank: int
    unit: int
    approach: int
    price: int

    @property
    def duration(self):
        # Hand free, treat, hand over. The runner is already at the receiver.
        return self.approach + 3


def decide(now, deadline, choices, plan, *, safe, stable):
    """Only an observed condition, known clocks, and presently available options."""
    require(plan in PLANS, "unknown policy")
    if not safe or not stable:
        return "triage", None
    if deadline is None or plan == "wait":
        return "wait", None
    feasible = [choice for choice in choices if now + choice.duration <= deadline]
    if not feasible:
        return "wait", None
    best = min(feasible, key=lambda x: (x.price, x.duration, x.unit, x.resource))
    margin = 1 if plan == "standard" else 0
    first = now if plan == "early" else max(now, deadline - best.duration - margin)
    return first, best


def wake(g, pending, at):
    require(at >= g.tick, "backwards vigil")
    for i, t in tuple(pending.items()):
        if t > at:
            continue
        p = g.party[i]
        require(not p.life.dead and p.life.stable, "changed injury")
        p.life.heal(1)
        del pending[i]
    g.tick = at


def options(g):
    return {
        Aid(name, rank, p.i, route.turns, price): route
        for p in g.party[:4]
        for price, name, rank, route in care.options(g, p)
    }


def branch(g, events, hours, plan):
    clear = care.trace.cleared_at(g)
    deadline = clear + hours * policy.HOUR if hours else None
    boss = g.party[g.boss]
    pending = {i: t for i, (_, _, t) in events.items() if g.party[i].life.stable and t > g.tick}
    before = care.finish.supplies(g)
    # New facts may justify a different assignment. Once the acting member
    # has left, finish the walk and check the patient's actual condition.
    decided = paid = -1
    chosen = None
    while boss.life.stable:
        require(g.boss in pending, "lost the commander's recovery")
        moves = options(g)
        start, job = decide(
            g.tick,
            deadline,
            moves,
            plan,
            safe=policy.inspect(g).safe(g.tick, need_observer=True),
            stable=True,
        )
        require(start != "triage", "resume live hazards first")
        event = min(pending.values())
        if start == "wait" or event <= start:
            wake(g, pending, event)
            continue
        decided = start
        g.tick = start
        healer = g.party[job.unit]
        care.path.go(g, healer, moves[job])
        wake(g, pending, g.tick + 1)
        if g.boss in pending and pending[g.boss] == g.tick + 1:
            wake(g, pending, g.tick + 1)
        if not boss.life.stable:
            break
        chosen = job
        care.spend(g, healer, boss, job.resource, job.rank)
        del pending[g.boss]
        paid = g.tick
        wake(g, pending, paid)
        break
    require(g.party[g.courier].awake and boss.awake, "no delegation")
    who, _, end, met = care.finish.deliver(g)
    require(met and who == g.courier and end == g.tick, "failed final approach")
    after = care.finish.supplies(g)
    require((before != after) == bool(chosen), "payment not conserved")
    if chosen:
        require(end == decided + chosen.duration and paid + 1 == end <= deadline, "late treatment")
    return [
        hours,
        plan,
        decided,
        paid,
        chosen.unit if chosen else -1,
        chosen.resource if chosen else "none",
        chosen.rank if chosen else 0,
        end,
        int(deadline is None or end <= deadline),
    ]


def replay(args, key, expected, cert):
    take = care.trace.before_wait
    seen = []

    def keep(z):
        g, events = take(z)
        seen.append((deepcopy(g), events))
        return g, events

    with patch.object(care.trace, "before_wait", keep):
        record, _ = care.combat.replay(args, key[1] in care.cases.trial.more.PACKAGES)
    require(
        record == expected and len(seen) == 1 and record["canWait"] and not record["out"],
        "changed rescue state",
    )
    g, events = seen[0]
    require(policy.inspect(g).safe(g.tick, need_observer=True) and g.soldiers[0].stable, "unproved waiting")
    before = care.finish.supplies(g)
    step = stage.prepare(g, events)
    require(before == care.finish.supplies(g) and bool(step) == bool(cert), "different custody")
    if not step:
        return None
    require(
        list(step) == cert[0] and g.courier == step[-1] and g.sight(g.party[g.courier], g.party[g.boss], 5),
        "no delivery position",
    )
    arms = [branch(deepcopy(g), events, h, p) for h in range(5) for p in PLANS if h or p == "standard"]
    require(arms[0][7] == cert[2] and arms[0][3] < 0 and arms[0][8] == expected["met"], "unsafe main result")
    for h, p, _, fee, actor, what, rank, at, success in arms:
        if p == "wait":
            require(at == cert[2] and fee < 0, "wait spent")
        if p == "early" and cert[3]:
            old = next(v for j, k, v in cert[3] if j == h and not k)
            require(
                (fee, actor, rank, at) == (old[5], old[2], old[3], old[7] if old[7] >= 0 else cert[2]),
                "different immediate aid",
            )
    return [step, arms]


def part(argv):
    *files, work, out = map(Path, argv[:-2])
    i, n = map(int, argv[-2:])
    raw = json.loads((work / "stage/sums.json").read_bytes())
    require(digest(raw) == prior.public()["station"]["stage"], "changed passage")
    expected = {(s, tuple(k), m): r for s, k, m, r in raw}
    rows = []
    for key, k, args, (record, _) in care.cases.available(files, work / "care-cases", i, n):
        index = key[0], k, key[2]
        if index not in expected:
            continue
        try:
            rows.append([*index, replay(args, key, record, expected[index])])
        except Exception as exc:
            raise ValueError(index) from exc
    (out / f"{i}.json").write_text(json.dumps(rows, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        part(sys.argv[2:])
    else:
        dispatch("cordon_care", sys.argv[1:-1], int(sys.argv[-1]))
