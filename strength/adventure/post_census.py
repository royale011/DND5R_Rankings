"""An independent census of the garrison. Reproduce both orders before comparing anyone."""

import json
import lzma
import sys
from pathlib import Path
from unittest.mock import patch

from strength.adventure import stages_patrol as field
from strength.adventure import stages_report as days
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

PEOPLE = (field.book.NOR, *field.book.INSIDE, *field.book.COURT)
ACTIONS = ("prior", "defend")


def checked_rows():
    with lzma.open(days.OUTPUT / days.TAPE) as fp:
        for case in field.play.model.fresh():
            seed, visits, _late, full = json.loads(next(fp))
            require(case[0] == seed, "different initial draw")
            force = {(i, g): (n, raw) for _, i, n, g, raw in full}
            pairs = []
            for arm, i, n, g, raw in visits:
                if arm != "stand":
                    continue
                name, trial = force.pop((i, g))
                require(
                    name == n and trial[0] == raw[0] and trial[2][0] == raw[2][0],
                    "different contacts",
                )
                pairs.append((i, n, g, raw, trial))
            require(not any(r[2] for _, r in force.values()), "missed defender")
            yield case, pairs
        require(not fp.read(1), "unexpected opening")


def project(g):
    team = g.station

    def marked(fn):
        return sum(1 << i for i, k in enumerate(PEOPLE) if fn(team.roster[k]))

    dead = marked(lambda p: p.dead)
    stable = marked(lambda p: p.stable)
    up = marked(lambda p: p.hp > 0)
    retreat = sum(1 << i for i, k in enumerate(PEOPLE) if k in team.withdrawn)
    require(
        all(t is team.roster[k] for t, k in zip(g.soldiers, PEOPLE[:5], strict=True)),
        "changed roster",
    )
    require(
        not dead & (up | stable | retreat) and not up & stable and not retreat & 31,
        "invalid defenders",
    )
    clear = int(
        not team.active
        and team.defeated == field.fort.ENEMIES
        and not getattr(g, "pending", [])
    )
    rescued = (up | stable) if clear else retreat & (up | stable)
    return [
        dead,
        stable,
        up,
        retreat,
        rescued,
        clear,
        g.tick,
        g.finished,
        team.roster[PEOPLE[0]].hp,
    ]


def observe(args, condition, expected):
    attempt = field.play.attempt
    tally = field.POST.trial.tally
    census = field.census
    later = []
    stop = []
    branch = []

    def mark(g, split, v, met):
        out = tally(g, split, v, met)
        later.append((census(g), project(g)))
        return out

    def seen(g):
        if branch:
            stop.append(project(g))
        return census(g)

    def act(*params):
        out = attempt(*params)
        after = out[1][2]
        choice = after[2] if after and after[2] else None
        branch.append((1 if "fork" in choice else 0) if choice else -1)
        return out

    with (
        patch.object(field.play, "attempt", act),
        patch.object(field.POST.trial, "tally", mark),
        patch.object(field, "census", seen),
    ):
        result = field.trial(args, condition)
    require(
        encode(result) == encode(expected) and len(branch) == len(stop) == 1,
        "original replay differed",
    )
    index = branch[0]
    if index == -1:
        final = stop[0]
    else:
        trail, final = later[index]
        require(trail == expected[2], "wrong comparison")
    if expected[3]:
        require(
            final[5] and final[-1] == expected[3][0][3] and final[4] & 1,
            "meeting failed",
        )
    return [index, *final]


def process(case, pairs, deck, config):
    jobs, opt, panels, cost = config
    group, slot = field.play.base.groups.crew(case, opt)
    entries = list(field.play.led.assigned(case, deck))
    saved = []
    for i, n, g, x, y in pairs:
        k, hand, plan = entries[i]
        require(hand == n, "different hand")
        group[slot] = jobs[k][n][0]
        args = (tuple(group), slot, case[0], g, k, cost, panels[g], plan, "stand")
        try:
            both = [
                observe(args, policy, prior)
                for policy, prior in zip(ACTIONS, (x, y), strict=True)
            ]
        except Exception as e:
            raise ValueError((case[0], i, g)) from e
        saved.append([i, g, *both])
    return [case[0], saved]


def dispatch(folder, src, n):
    require(
        not folder.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16,
        "external path",
    )
    folder.mkdir()
    args = folder / "inputs"
    args.mkdir()
    for case, pairs in checked_rows():
        (args / str(case[0])).write_bytes(encode(pairs))
    jobs = [
        Job(
            str(i),
            [sys.executable, "-B", __file__, str(folder), str(src), str(n), str(i)],
            timeout=4200,
        )
        for i in range(n)
    ]
    for out in run_jobs(jobs, n):
        if out.exitcode != 0 or out.timed_out or out.error or out.stdout_truncated:
            print(out.key, out.exitcode, out.stderr.decode()[-810:], flush=True)
    require(len(list(folder.glob("*.json"))) == 572, "missing openings")


if __name__ == "__main__":
    folder, src = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    if len(sys.argv) == 4:
        dispatch(folder, src, n)
    else:
        t, _, config = field.play.led.prepare(src)
        choices = field.play.led.bundles(t)
        for case in field.play.model.fresh()[int(sys.argv[4]) :: n]:
            path = folder / "inputs" / str(case[0])
            result = process(case, json.loads(path.read_bytes()), choices, config)
            (folder / (path.name + ".json")).write_bytes(encode(result))
