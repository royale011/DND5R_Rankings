"""Replay the paid Strength pair in both adventures, with the independent station draws."""

import sys
from pathlib import Path
from unittest.mock import patch

from strength.adventure import ability_station as repeat
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import spear_pair as pair
else:
    import spear_pair as pair

test = repeat.trial
ARMS = ("parent", "disabled", "enabled")


def stamp():
    return [
        sha(Path(__file__).read_bytes()),
        sha(Path(pair.__file__).read_bytes()),
        pair.blade.stamp(),
        repeat.stamp(),
        pair.purchase(),
    ]


def receive(tag, seat, mode):
    require(tag == "spear" and mode in ARMS, "wrong pair")
    return pair.play(seat, mode == "enabled")


def play(cfg, j):
    case = test.pilot.draws()[j]
    jobs = pair.jobs(cfg, case)
    _, _, boards, cost = cfg[0]
    modes = []
    # Reuse both roll domains with the exact same assignment. Only the
    # ability hook changes. A disabled Viking is checked, then given no vote.
    with patch.object(test.rules, "measure", receive):
        for g in test.GRIDS:
            rows = []
            for arm, (crew, slot, key, i, mix) in zip(ARMS, jobs, strict=True):
                try:
                    z, paths, events = test.run(
                        cfg, case, slot, crew, key, i, g, mix, "spear", arm
                    )
                    facts = test.day.assess(z[0], z[1], slot)
                    evidence = []
                    if facts["arrived"] and arm != "disabled":
                        args = (
                            crew,
                            slot,
                            case[0],
                            g,
                            key,
                            cost,
                            boards[g],
                            mix,
                            "respond",
                        )
                        evidence = repeat.repeat(args, "spear", arm, z, events)
                    rows.append([z, paths, events, evidence])
                except Exception as exc:
                    raise ValueError((j, g, arm)) from exc
            require(
                rows[0][:3] == rows[1][:3], "different equipment, resources or play"
            )
            modes.append([g, rows])
    return [case[0], slot, test.pilot.pack_info(mix), modes]


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()),
        "external scratch",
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
            x.stderr.decode()[-1440:]
            for x in run_jobs(jobs, n)
            if x.exitcode or x.timed_out or x.error
        ]
        require(not errors, str(errors[:1]))
    else:
        cfg = test.bridge.setup(src)
        for j in range(int(sys.argv[4]), len(test.pilot.draws()), n):
            (out / f"{j}.json").write_bytes(encode(play(cfg, j)))
