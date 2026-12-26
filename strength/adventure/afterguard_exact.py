"""Integrate the limited recovery dice, holding the treatment prefix and all actions fixed."""

from collections import Counter
from copy import deepcopy
from itertools import product

from . import afterguard_finish as finish
from . import afterguard_policy as rules
from . import afterguard_trace as trace
from .chain_catalog import require

# Common integer denominator. One independent d4 per adventurer and commander.
UNIT = 4**5


def ready(start, boss, awake, schedule):
    """First possible action and the people awake then. No future roll used to choose a courier."""
    for t in rules.window(start, schedule.values()):
        up = frozenset(i for i, v in schedule.items() if v <= t)
        if (boss in awake or boss in up) and any(i < 4 for i in awake | up):
            return t, up
    return None


def distribution(g, events, away):
    # Other soldiers cannot deliver the stone, move the party, or change
    # their occupied squares during the vigil. Marginalize their dice away.
    onset = {i: s for i, (s, _, _) in events.items() if i < 4 or i == g.boss}
    awake = frozenset(p.i for p in g.party if p.awake)
    sums = Counter()
    cache = {}
    clear = trace.cleared_at(g)
    steps = 0
    for faces in product(range(1, 5), repeat=len(onset)):
        steps += 1
        schedule = {i: rules.due(onset[i], x) for i, x in zip(onset, faces, strict=True)}
        when = ready(g.tick, g.boss, awake, schedule)
        if away or not when:
            continue
        at, up = when
        if up not in cache:
            # The only sealed door has no sleeping parties. A new die
            # must never be substituted for a push or an access attempt.
            require(not g.room.gate.blocked or not events, "time-dependent door")
            branch = deepcopy(g)
            for i in up:
                branch.party[i].life.heal(1)
            branch.tick = at
            count = finish.opening(branch)
            require(count is not None, "missing route")
            who, _, end, met = finish.deliver(branch)
            require(met and who in range(4) and end > at, "replay actual handoff for each roster")
            cache[up] = end - at
        delay = cache[up]
        sums["all"] += 1
        for h in (1, 2, 3, 4):
            cutoff = clear + h * rules.HOUR
            sums[f"exact{h}"] += int(at + delay <= cutoff)
            sums[f"miss{h}"] += int(at <= cutoff < at + delay)
    require(UNIT % steps == 0 and sums["all"] in (0, steps), "incomplete recovery enumeration")
    return {
        "combinations": steps,
        "allDice": int(sums["all"] == steps),
        **{f"{k}{h}": sums[f"{k}{h}"] * (UNIT // steps) for h in (1, 2, 3, 4) for k in ("exact", "miss")},
    }
