"""Sensitivity to all d4 results for Nor and the party. Keep each opening's total mass exactly one."""

import json
import sys
from copy import deepcopy
from itertools import product
from pathlib import Path
from unittest.mock import patch

from . import cordon_care as live
from .afterguard_exact import UNIT
from .chain_catalog import require
from .station_trials import dispatch
from .validation import digest

care = live.care


def follow(g, events):
    base = care.finish.supplies(g)
    held = live.stage.prepare(g, events)
    require(base == care.finish.supplies(g), "free consumables")
    if not held:
        # Nor got up first. Resume with the actual stone, no remote hand-off.
        rest = {i: t for i, (_, _, t) in events.items() if t > g.tick}
        while not any(p.awake for p in g.party[:4]) and rest:
            live.wake(g, rest, min(rest.values()))
        if any(p.awake for p in g.party[:4]):
            speaker, _, at, met = care.finish.deliver(g)
            require(met and speaker in range(4), "no actual arrival")
        else:
            at = -1
        for h in range(1, 5):
            ok = int(0 <= at <= care.trace.cleared_at(g) + live.policy.HOUR * h)
            for p in live.PLANS:
                yield h, p, ok, 0, 0, 0
        return
    for h in range(1, 5):
        for p in live.PLANS:
            _, _, _, fee, _, _, rank, _, ok = live.branch(deepcopy(g), events, h, p)
            yield h, p, ok, int(fee >= 0), int(rank > 0), rank


def census(args, key, expected):
    take = care.trace.before_wait
    seen = []

    def keep(z):
        g, e = take(z)
        seen.append((deepcopy(g), e))
        return g, e

    with patch.object(care.trace, "before_wait", keep):
        record, _ = care.combat.replay(args, key[1] in care.cases.trial.more.PACKAGES)
    require(
        record == expected and len(seen) == 1 and record["canWait"] and not record["out"], "changed prefix"
    )
    g, events = seen[0]
    require(
        g.soldiers[0].stable and live.policy.inspect(g).safe(g.tick, need_observer=True), "unstable watch"
    )
    slots = [k for k in events if k == g.boss or k < 4]
    n = 4 ** len(slots)
    require(n <= UNIT, "too many recoveries")
    counters = {(h, p): [0] * 4 for h in range(1, 5) for p in live.PLANS}
    for dice in product((1, 2, 3, 4), repeat=len(slots)):
        times = events.copy()
        for i, v in zip(slots, dice, strict=True):
            t = events[i][0]
            times[i] = (t, v, live.policy.due(t, v))
        for h, p, *values in follow(deepcopy(g), times):
            for j, x in enumerate(values):
                counters[h, p][j] += x * (UNIT // n)
    return n, [[h, p, *values] for (h, p), values in counters.items()]


def part(argv):
    *files, work, out = map(Path, argv[:-2])
    i, n = map(int, argv[-2:])
    raw = json.loads((work / "stage/sums.json").read_bytes())
    require(digest(raw) == live.prior.public()["station"]["stage"], "different stage")
    expected = {(s, tuple(k), m) for s, k, m, _ in raw}
    result = []
    for key, k, args, (record, _) in care.cases.available(files, work / "care-cases", i, n):
        index = key[0], k, key[2]
        if index in expected:
            try:
                result.append([*index, *census(args, key, record)])
            except Exception as exc:
                raise ValueError(index) from exc
    (out / f"{i}.json").write_text(json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        part(sys.argv[2:])
    else:
        dispatch("cordon_clock", sys.argv[1:-1], int(sys.argv[-1]))
