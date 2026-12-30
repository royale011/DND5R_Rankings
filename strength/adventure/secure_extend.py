"""Replay every exposed lost-commander run. Others never enter that code path."""

import json
import sys
from pathlib import Path

from . import secure_station as workday
from . import secure_trials as trials
from .chain_catalog import require
from .station_trials import dispatch

day = trials.day
legacy = trials.t
CONTROLS = {k: workday.actors(k) for k in day.CONTROLLERS}
LOSS = day.STOPS.index("lost-commander")


def exposed(row):
    return row[day.FIELDS.index("stop")] == LOSS


def patch(case, records, options, jobs, panels, cost, verify):
    seed, seats, trio = case
    pos = seats.index(0)
    roll = legacy.Stream(seed)
    crew = [roll.hand(options[trio[j - 1]], i) if j else None for i, j in enumerate(seats)]
    forms = [""] * 4
    adjusted = []
    cache = {}
    for j, ((key, policy, mode), before) in enumerate(records.items()):
        if not exposed(before):
            continue
        h = crew[pos] = roll.hand(jobs[key], pos)
        forms[pos] = "" if policy == "without" else legacy.choose(key[0], h)
        identity = legacy.hand_group(h, cost, forms[pos]), mode, policy
        if identity not in cache:
            try:
                old = day.battle(tuple(crew), forms, pos, seed, mode, panels[mode], cost, policy=policy)
                require(old[0] == before, "changed checkpoint")
                after, ticks = workday.from_checkpoint(old, pos)
                if verify or not cache:
                    fresh = day.battle(
                        tuple(crew),
                        forms,
                        pos,
                        seed,
                        mode,
                        panels[mode],
                        cost,
                        policy=policy,
                        classes=CONTROLS[policy],
                    )
                    require(
                        fresh[0] == after and fresh[-1].record["continuation"] == ticks, "non-replayable exit"
                    )
                cache[identity] = after, ticks
            except Exception as exc:
                raise ValueError((seed, key, policy, mode)) from exc
        raw, dt = cache[identity]
        adjusted.append([j, raw.hex(), dt])
    return [seed, len(cache), adjusted]


def work(args):
    arm = args[0]
    *folders, health, source, out = map(Path, args[1:-2])
    i, n = map(int, args[-2:])
    cards = legacy.trials.load(folders, legacy.trials.SIGNATURE)
    jobs = dict(legacy.pick(cards, "whole"))
    maps, _ = legacy.trials.day.fields()
    cost = legacy.profile.catalogue(health, cards)
    options = legacy.trials.teams.choices(cards)
    rows = json.loads((source / "sums.json").read_bytes())
    data = []
    for idx, (case, _, packed) in enumerate(trials.parse(arm, rows, jobs, maps)):
        if idx % n == i:
            data.append(patch(case, packed, options, jobs, maps, cost, arm == "check"))
    (out / f"{i}.json").write_text(json.dumps(data, separators=(",", ":")), encoding="utf8")


def restored(records, seed, update):
    s, count, changes = update
    require(seed == s and 0 <= count <= len(changes) and bool(count) == bool(changes), "wrong case")
    indexes = [j for j, row in enumerate(records.values()) if exposed(row)]
    require([q[0] for q in changes] == indexes, "missing replay")
    result = dict(records)
    keys = list(records)
    for j, raw, elapsed in changes:
        current = bytes.fromhex(raw)
        k = keys[j]
        old = dict(zip(day.FIELDS, records[k], strict=True))
        new = dict(zip(day.FIELDS, current, strict=True))
        require(
            0 <= elapsed <= 60 and not exposed(current) and new["stationDead"] & 128 and not new["joined"],
            "revived command",
        )
        require(
            all(
                old[x] == new[x]
                for x in ("roadSafe", "roadDead", "held", "dispatch", "patrol", "minute", "revived")
            )
            and old["dead"] & ~new["dead"] == 0
            and old["slots"] <= new["slots"],
            "rewritten past",
        )
        result[k] = current
    return result


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("secure_extend", sys.argv[1:-1], int(sys.argv[-1]))
