"""Predeclare all routes, trios, supplies and companion actions before any encounter."""

import json
import sys
from base64 import b64decode, b64encode
from collections import Counter
from pathlib import Path

from . import relay_all as census
from . import relay_profile as profile
from . import relay_trials as trials
from .chain_catalog import require
from .landro_return import Stream
from .roles_day import execute
from .roles_loadout import BUILDS, SUBS, choose
from .station_trials import dispatch
from .validation import digest

HOLD = (859211, 859223)
SAMPLE = (7627130000, 7627130114, 7627130239, 7627210048, 7627210101, 7627210180)
FIELDS = (
    "road",
    "pending",
    "originalDead",
    "stable",
    "stopped",
    "deployed",
    "returned",
    "lost",
    "yard",
    "only",
    "both",
    "alone",
    "trail",
    "continued",
    "court",
    "roof",
    "joined",
    "trailWindow",
    "window",
    "prayer",
    "dead",
    "dying",
    "up",
    "liveHero",
    "deadHero",
    "early",
    "slots",
    "ownSlots",
    "legacy",
)


def encode(row):
    require(row.keys() == set(FIELDS), "unexpected outcome")
    return bytes(row[x] for x in FIELDS)


def decode(raw):
    require(len(raw) == len(FIELDS), "partial outcome")
    return dict(zip(FIELDS, raw, strict=True))


def cases(arm):
    if arm in ("check", "whole"):
        return [s for s in trials.schedule("fresh") if arm == "whole" or s[0] in SAMPLE]
    require(arm == "compare", "wrong batch")
    return list(independent())


def independent():
    for b in HOLD:
        for j, trio in enumerate(trials.cycle.sequence(b)):
            if j % 24 == 0:
                order = trials.cycle.panels.cycle(trials.teams.POSITIONS, b, f"independent/{j}")
            yield b * 10000 + j, order[j % 24], trio


def pick(cards, arm):
    jobs = census.jobs(cards)
    if arm == "compare":
        jobs = [r for r in jobs if r[0][0] in (*trials.teams.OPTIONS, *SUBS, *BUILDS)]
    require(jobs[0][0] == ("Ref", "replacement", ""), "reserve missing")
    return jobs


def variants(arm, identity):
    yield "cover"
    if arm == "compare":
        yield "assist"
        if identity in SUBS or identity in BUILDS:
            yield "without"


def hand_group(h, cost, form):
    return census.unique(h, cost[profile.key(h)]), form


def run(case, choices, panels, jobs, cost, arm):
    seed, order, trio = case
    random = Stream(seed)
    seat = order.index(0)
    fixed = [random.hand(choices[trio[n - 1]], j) if n else None for j, n in enumerate(order)]
    forms = [""] * 4
    cache = {}
    data = []
    for (identity, _, _), options in jobs:
        h = random.hand(options, seat)
        fixed[seat] = h
        for tag in variants(arm, identity):
            form = "" if tag == "without" else choose(identity, h)
            forms[seat] = form
            role = "assist" if tag == "assist" else "cover"
            code = hand_group(h, cost, form), role
            if arm == "check" or code not in cache:
                values = []
                for m, panel in sorted(panels.items()):
                    try:
                        r, record, _, _ = execute(tuple(fixed), forms, seat, seed, m, panel, cost, order=role)
                    except Exception as ex:
                        raise ValueError((identity, seed, order, trio, m, tag)) from ex
                    values.append((encode(r), record))
                cache[code] = values
            data.extend(cache[code])
    return (
        seed,
        len(cache) if arm != "check" else len(jobs),
        b64encode(b"".join(p for p, _ in data)).decode(),
        [dict(sorted(q.items())) for _, q in data],
    )


def rows(data, arm, keys, modes):
    header = [(tuple(k), tag, m) for k in keys for tag in variants(arm, k[0]) for m in sorted(modes)]
    require(len(set(header)) == len(header) and "alternating" in modes, "invalid opening")
    plan = sorted(cases(arm))
    for (seed, n, raw, ledger), (expected, order, trio) in zip(data, plan, strict=True):
        packed = b64decode(raw, validate=True)
        size = len(FIELDS)
        require(
            seed == expected and 1 <= n <= len(header) // len(modes) and len(packed) == size * len(header),
            "missing seat",
        )
        yield (
            (seed, order, trio),
            n,
            {
                k: (decode(packed[i * size : i * size + size]), Counter(v))
                for i, (k, v) in enumerate(zip(header, ledger, strict=True))
            },
        )


def work(args):
    arm = args[0]
    *paths, health, out = map(Path, args[1:-2])
    i, n = map(int, args[-2:])
    cards = trials.load(paths, trials.SIGNATURE)
    opts = trials.teams.choices(cards)
    jobs = pick(cards, arm)
    cost = profile.catalogue(health, cards)
    maps, _ = trials.day.fields()
    batch = []
    for case in cases(arm)[i::n]:
        batch.append(run(case, opts, maps, jobs, cost, arm))
    (out / f"{i}.json").write_text(json.dumps(batch, separators=(",", ":")), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("roles_trials", sys.argv[1:-1], int(sys.argv[-1]))
        print(digest(json.loads((Path(sys.argv[-2]) / "sums.json").read_bytes())))
