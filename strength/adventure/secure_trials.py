"""Same four original actors, same independent rolls. No assignment of a score."""

import json
import sys
from base64 import b64decode, b64encode
from pathlib import Path

from . import roles_rescue as mercy
from . import roles_trials as t
from . import secure_day as day
from .chain_catalog import require
from .station_trials import dispatch

REF = ("Ref", "replacement", "")


def series(arm):
    if arm == "aid":
        return list(mercy.plans())
    if arm in ("all", "check"):
        return t.cases("whole" if arm == "all" else arm)
    raise ValueError("unregistered sample")


def menu(arm, jobs):
    if arm == "aid":
        return [
            (REF, "flurry"),
            (mercy.SUB, "without"),
            (mercy.SUB, "full"),
            (mercy.SUB, "flurry"),
            (mercy.SUB, "steady"),
        ]
    return [(k, "flurry") for k in jobs]


def sample(case, options, panels, jobs, table, cost, arm):
    seed, seats, trio = case
    rng = t.Stream(seed)
    j = seats.index(0)
    crew = [rng.hand(options[trio[i - 1]], k) if i else None for k, i in enumerate(seats)]
    forms = [""] * 4
    cache = {}
    data = []
    for k, policy in table:
        h = crew[j] = rng.hand(jobs[k], j)
        forms[j] = "" if policy == "without" else t.choose(k[0], h)
        label = t.hand_group(h, cost, forms[j]), policy
        if label not in cache or arm == "check":
            outcome = []
            for mode, panel in sorted(panels.items()):
                try:
                    result = day.battle(crew, forms, j, seed, mode, panel, cost, policy=policy)
                    outcome.append(result[0])
                except Exception as e:
                    raise ValueError((seed, k, policy, mode, seats, trio)) from e
            cache[label] = outcome
        data.extend(cache[label])
    return [seed, len(cache) if arm != "check" else len(table), b64encode(b"".join(data)).decode()]


def work(args):
    arm = args[0]
    *folders, health, out = map(Path, args[1:-2])
    i, n = map(int, args[-2:])
    cards = t.trials.load(folders, t.trials.SIGNATURE)
    jobs = dict(t.pick(cards, "whole"))
    menu_ = menu(arm, jobs)
    panels, _ = t.trials.day.fields()
    choices = t.trials.teams.choices(cards)
    cost = t.profile.catalogue(health, cards)
    result = []
    for case in series(arm)[i::n]:
        row = sample(case, choices, panels, jobs, menu_, cost, arm)
        result.append(row)
        if arm == "all":
            # A crash can only leave a partial file within this new run.
            tmp = out / f"{case[0]}.pending"
            tmp.write_text(json.dumps(row), encoding="utf8")
            tmp.rename(tmp.with_suffix(".done"))
    (out / f"{i}.json").write_text(json.dumps(result, separators=(",", ":")), encoding="utf8")


def parse(arm, data, keys, modes):
    table = menu(arm, keys)
    header = [(k, t, m) for k, t in table for m in sorted(modes)]
    width = len(day.FIELDS)
    for (seed, seats, trio), (s, n, txt) in zip(sorted(series(arm)), data, strict=True):
        raw = b64decode(txt, validate=True)
        require(s == seed and 1 <= n <= len(table) and len(raw) == width * len(header), "lost actor")
        yield (
            (seed, seats, trio),
            n * len(modes),
            dict(zip(header, (raw[j : j + width] for j in range(0, len(raw), width)), strict=True)),
        )


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("secure_trials", sys.argv[1:-1], int(sys.argv[-1]))
