"""Re-use the original sequence for attempts starting in the first round. Never delay a turn."""

import json
import sys
from pathlib import Path
from unittest.mock import patch

from strength.adventure.chain_catalog import require
from strength.adventure.landro_return import Stream
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import carrier_line as trial
else:
    import carrier_line as trial


def address(i, k):
    require(i in range(4) and 1 <= k <= 9, "unpaid check")
    name = f"climb/wall/{i}"
    return name if k == 1 else f"escape/{k}/" + name


def delayed(piece):
    return any(
        turn != idx for order in piece[3].values() for turn, i, idx, *_ in order[6]
    )


def replay(cfg, index, previous):
    code = sha(previous)
    seed, records = json.loads(previous)
    require(seed == trial.T.pilot.draws()[index][0], "different entry")
    updates = []
    number = Stream.number

    def hand(dice, key, n):
        if key.startswith("exit-check/"):
            _, pid, ordinal = key.split("/")
            key = address(int(pid), int(ordinal))
        return number(dice, key, n)

    with patch.object(Stream, "number", hand):
        for (key, args), (prior, cases) in zip(
            trial.inputs(cfg, index), records, strict=True
        ):
            require(key == prior, "different seat")
            for h, order in enumerate(trial.ORDERS):
                option, report = cases[h]
                require(option == ["round", order], "different sampling")
                if delayed(report):
                    updates.append([key, order, trial.walk(*args, order, "attempt")])
    return [seed, code, updates]


def stamp():
    return [sha(Path(__file__).read_bytes()), trial.stamp()]


def start(src, parent, out, n):
    require(
        not out.exists()
        and 1 <= n <= 16
        and not out.resolve().is_relative_to(ROOT.resolve())
        and (parent / "inputs.txt").read_bytes() == encode(trial.stamp()),
        "external",
    )
    out.mkdir()
    (out / "inputs.txt").write_bytes(encode(stamp()))
    jobs = [
        Job(
            str(i),
            [
                sys.executable,
                "-B",
                __file__,
                str(src),
                str(parent),
                str(out),
                str(n),
                str(i),
            ],
            timeout=3600,
        )
        for i in range(n)
    ]
    errors = [
        t.stderr.decode()[-1585:]
        for t in run_jobs(jobs, n)
        if t.exitcode or t.timed_out or t.error
    ]
    require(not errors, str(errors[:2]))


if __name__ == "__main__":
    src, parent, out = map(Path, sys.argv[1:4])
    n = int(sys.argv[4])
    if len(sys.argv) == 5:
        start(src, parent, out, n)
    else:
        cfg = trial.T.core.bridge.setup(src)
        for j in range(int(sys.argv[5]), 572, n):
            value = replay(cfg, j, (parent / f"{j}.json").read_bytes())
            (out / f"{j}.json").write_bytes(encode(value))
