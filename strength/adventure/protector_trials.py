"""Replicate the original opening first, then isolate each triggered decision."""

import sys
from pathlib import Path
from unittest.mock import patch

from strength.adventure import ability_station as repeated
from strength.adventure import assignment_entry, exit_masks
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import protectors as feature
else:
    import protectors as feature

core = repeated.trial
pilot = core.pilot


def stamp():
    return [
        sha(Path(__file__).read_bytes()),
        sha(Path(feature.__file__).read_bytes()),
        feature.SHEETS,
        repeated.stamp(),
        sha(Path(exit_masks.__file__).read_bytes()),
        sha(Path(assignment_entry.__file__).read_bytes()),
    ]


def arm(cfg, case, slot, who, i, team, plan, g, tag, option):
    with assignment_entry.capture() as seals, exit_masks.collect() as people:
        z, paths, info = core.run(cfg, case, slot, team, who, i, g, plan, tag, option)
    require([q[0] for q in people] == list(core.paired.STYLES), "different assembly")
    for status, snapshot in zip(people, assignment_entry.outcomes(paths), strict=True):
        exit_masks.verify(status[1], slot, snapshot)
    trail = core.day.assess(z[0], z[1], slot)
    episodes = []
    if trail["arrived"]:
        args = team, slot, case[0], g, who, cfg[0][3], cfg[0][2][g], plan, "respond"
        episodes = repeated.repeat(args, tag, option, z, info)
    return [g, option, z, paths, info, seals, people, episodes]


def run(cfg, j):
    deck, opt, _, _ = cfg[0]
    case = pilot.draws()[j]
    team, slot, bags = pilot.assign(case, opt)
    rows = []
    for short, (name, _, arms) in feature.SHEETS.items():
        i = next(i for i, (k, _) in enumerate(deck) if k[0] == name)
        key, cards = deck[i]
        h = pilot.choice(cards, case[0], slot)
        team[slot], _, bags[slot] = cards[h]
        feature.legal(short, team[slot])
        plan = pilot.forge.kits.provision(tuple(bags))
        entries = []
        for grid in core.GRIDS:
            for enabled in ("off", *arms):
                try:
                    with patch.object(core.rules, "measure", feature.apply):
                        group = arm(
                            cfg,
                            case,
                            slot,
                            key,
                            i,
                            tuple(team),
                            plan,
                            grid,
                            short,
                            enabled,
                        )
                except Exception as exc:
                    raise ValueError((j, short, enabled, grid)) from exc
                entries.append(group)
        rows.append([short, i, h, pilot.pack_info(plan), entries])
    return [case[0], slot, rows]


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
                timeout=5500,
            )
            for i in range(n)
        ]
        errors = [
            x.stderr.decode()[-1494:]
            for x in run_jobs(jobs, n)
            if x.exitcode or x.timed_out or x.error
        ]
        require(not errors, str(errors[:1]))
    else:
        cfg = core.bridge.setup(src)
        for j in range(int(sys.argv[4]), 572, n):
            (out / f"{j}.json").write_bytes(encode(run(cfg, j)))
