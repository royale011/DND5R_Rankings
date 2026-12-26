"""Reconstruct fresh patrol and station stops without substituting a different opening."""

import json
import lzma
import sys
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

from strength.adventure import (
    interrupted_patrol,
    range_exercise,
    same_origin,
)
from strength.adventure import remaining_party as former
from strength.adventure import style_trials as trial
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

test = trial.test
st = test.day.play
AREA = trial.station.SITE
BATTLE = st.AIR
TRIAL = st.trial


def stamp():
    return [
        sha(Path(__file__).read_bytes()),
        same_origin.stamp(),
        trial.stamp(),
        *[
            sha(p.read_bytes())
            for p in (
                range_exercise.FIRST,
                range_exercise.SECOND,
                Path(interrupted_patrol.__file__),
                Path(former.__file__),
                Path(st.__file__),
            )
        ],
    ]


def inputs():
    with lzma.open(range_exercise.FIRST) as a, lzma.open(range_exercise.SECOND) as b:
        for j, (case, row, v) in enumerate(zip(trial.cases(), a, b, strict=True)):
            yield j, case, json.loads(row), json.loads(v)


def verify(args, condition, events):
    first = BATTLE.play
    original = st.play.attempt
    arrive = AREA.attach
    tail = st.POST.trial.tally
    marks = []
    site = []
    guard = []
    capture = []

    def stop(g):
        result = first(g)
        marks.append(
            [result, interrupted_patrol.point(g) if result == "incapacitated" else None]
        )
        return result

    def visit(g, game, departure, *a, **kw):
        arrive(g, game, departure, *a, **kw)
        site.append(
            [
                list(departure.walking),
                list(departure.reserved),
                [former.person(p) for p in game.party],
                g.committed.elapsed,
            ]
        )

    def status(g, split, v, met):
        receipt = tail(g, split, v, met)
        if (
            v is None
            and not split.evacuated
            and not met
            and receipt["stop"] == "fallen"
        ):
            require(not g.departed_ids, "lost participant")
            guard.append(
                [
                    [former.person(p) for p in g.party],
                    sorted(str(q.i) for q in g.live() if q.awake),
                    sorted(g.station.withdrawn),
                    g.tick,
                    g.station.aid_at,
                    g.boss,
                    sorted(g.station.defeated),
                    bool(g.pending),
                    g.courier,
                ]
            )
        return receipt

    def outcome(*a, **kw):
        out = original(*a, **kw)
        capture.append(None if out[1] is None else out[1][2])
        return out

    with (
        patch.object(BATTLE, "play", stop),
        patch.object(AREA, "attach", visit),
        patch.object(st.play, "attempt", outcome),
        patch.object(st.POST.trial, "tally", status),
    ):
        z = TRIAL(args, condition)
    require(
        condition == "prior"
        and len(capture) == 1
        and len(guard) <= 1
        and all(t == site[0] for t in site)
        and all(t == marks[0] for t in marks),
        "inconsistent recreation",
    )
    require(marks or z[1] is None, "uncaptured battle")
    history = capture[0]
    destination = None
    if history:
        _, where, detail = history
        active = detail.get("fork", detail.get("wait"))
        names = (
            "stop",
            "tick",
            "met",
            "norHP",
            "norDead",
            "norStable",
            "norDying",
            "guardDead",
            "otherAlive",
            "remaining",
            "up",
            "present",
            "safe",
            "dead",
            "away",
            "courier",
            "back",
            "blocked",
            "woke",
            "deliveredBy",
        )
        destination = [where, None if not active else {k: active[k] for k in names}]
    events.append(
        [
            marks[0] if marks else ["away", None],
            site[0] if guard else None,
            guard,
            destination,
        ]
    )
    return z


def observe(role, tag, grid, params, prior):
    g, z, _, book, repeats, _ = prior
    group = []

    def inspect(*args):
        return verify(*args, group)

    require(grid == g, "different distance")
    with patch.object(st, "trial", inspect):
        if repeats:
            with patch.object(test.rules, "measure", trial.try_role):
                saved = trial.station.repeat(params, role, tag, z, book)
            require(encode(saved) == encode(repeats), "changed repeats")
        else:
            with (
                (
                    trial.try_role(role, params[1], tag)
                    if role != "reserve"
                    else nullcontext({})
                ) as messages,
                test.pilot.supply.charges(),
            ):
                prior = st.trial(params, "prior")
            require(
                encode(prior) == encode(z)
                and test.rules.consolidate(messages)
                == {k: v for k, v in book.items() if k == "trail"},
                "changed original approach",
            )
    require(
        len(group) == (8 if repeats else 1) and all(r[0] == group[0][0] for r in group),
        "terminal mismatch",
    )
    return [g, digest([z, repeats]), group[0][0], [r[1:] for r in group]]


def probe(cfg, case, x, y):
    _, _, boards, cost = cfg[0]
    results = []
    for (label, selection), raw in zip(
        (("original", trial.positions), ("farmer", same_origin.archers)),
        (x, y),
        strict=True,
    ):
        for pair, match in zip(selection(cfg, case), raw[2], strict=True):
            role, tag, index, key, crew, seat, gear = pair
            require(
                (case[0], seat) == tuple(raw[:2])
                and [role, tag, index] == match[:3]
                and encode(test.pilot.pack_info(gear)) == encode(match[3]),
                "other role",
            )
            ops = []
            for grid, prior in zip(test.GRIDS, match[4], strict=True):
                args = (
                    crew,
                    seat,
                    case[0],
                    grid,
                    key,
                    cost,
                    boards[grid],
                    gear,
                    "respond",
                )
                try:
                    ops.append(observe(role, tag, grid, args, prior))
                except Exception as e:
                    raise ValueError((case[0], label, role, tag, grid)) from e
            results.append([label, role, tag, ops])
    return [case[0], case[1].index(0), results]


def assign(n):
    # Balance by the existing number of station repeats. Do not select
    # by outcome, or give a frequently replayed opening more weight.
    minutes = [0] * n
    slots = []
    for j, case, x, y in inputs():
        load = sum(1 + len(v[4]) for t in (x, y) for *_, grid in t[2] for v in grid)
        i = min(range(n), key=minutes.__getitem__)
        minutes[i] += load
        require(j == len(slots), "missing opening")
        slots.append(i)
    return slots


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    if len(sys.argv) == 4:
        out.mkdir()
        (out / "inputs.txt").write_bytes(encode(stamp()))
        jobs = [
            Job(
                str(i),
                [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
                timeout=6000,
            )
            for i in range(n)
        ]
        errors = [
            x.stderr.decode()[-1554:]
            for x in run_jobs(jobs, n)
            if x.exitcode or x.timed_out or x.error
        ]
        require(not errors, str(errors[:1]))
    else:
        cfg = test.bridge.setup(src)
        ids = assign(n)
        for j, case, x, y in inputs():
            if ids[j] == int(sys.argv[4]):
                path = out / f"{j}.json"
                result = encode(probe(cfg, case, x, y))
                path.write_bytes(result)
