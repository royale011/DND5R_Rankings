"""Replay each newly active trigger through the original station, keeping the modified road costs."""

import json
import sys
from pathlib import Path
from unittest.mock import patch

from strength.adventure import stages_report as day
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import tracked_abilities as probe
else:
    import tracked_abilities as probe

pilot = probe.pilot
play = day.play


def replay(cfg, j, ix, h, mode):
    deck, opt, panels, cost = cfg
    key, cards = deck[ix]
    case = pilot.draws()[j]
    team, slot, bags = pilot.assign(case, opt)
    require(pilot.choice(cards, case[0], slot) == h, "different hand")
    team[slot], _, bags[slot] = cards[h]
    plan = pilot.forge.kits.provision(tuple(bags))
    pilot.pack_info(plan)
    runs = []
    field = play.play.field
    log = []

    def active(*a, **kw):
        with probe.update(slot, key[0], mode, log):
            return field(*a, **kw)

    for grid in play.MODES:
        log.clear()
        args = (
            tuple(team),
            slot,
            case[0],
            grid,
            key,
            cost,
            panels[grid],
            plan,
            "respond",
        )
        with patch.object(play.play, "field", active), pilot.supply.charges():
            out = play.trial(args, "prior")
        require(log and all(t == log[0] for t in log), "divergent prefix")
        runs.append([grid, [log[0][k] for k in probe.KEYS], out])
    return runs


def signature():
    return [
        sha(Path(__file__).read_bytes()),
        sha(Path(probe.__file__).read_bytes()),
        probe.evidence(),
        day.metadata()["programs"],
    ]


def run(src, first, out, n):
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()),
        "external only",
    )
    require(
        json.loads((first / "inputs.txt").read_bytes()) == signature()[1:3],
        "different road",
    )
    out.mkdir()
    (out / "inputs.txt").write_bytes(encode(signature()))
    jobs = [
        Job(
            str(i),
            [
                sys.executable,
                "-B",
                __file__,
                str(src),
                str(first),
                str(out),
                str(n),
                str(i),
            ],
            timeout=3250,
        )
        for i in range(n)
    ]
    failures = []
    for x in run_jobs(jobs, n):
        if x.exitcode or x.error or x.timed_out:
            failures.append(x.stderr.decode()[-984:])
    require(not failures and len(list(out.glob("*.json"))) == 572, str(failures[:1]))


if __name__ == "__main__":
    src, first, out = map(Path, sys.argv[1:4])
    n = int(sys.argv[4])
    if len(sys.argv) == 5:
        run(src, first, out, n)
    else:
        _, cfg = pilot.supply.deck(src)
        for j in range(int(sys.argv[5]), 572, n):
            seed, slot, old = json.loads((first / f"{j}.json").read_bytes())
            rows = []
            for ix, h, mode, expected, roads in old:
                if mode in ("bear", "ward"):
                    continue
                try:
                    result = replay(cfg, j, ix, h, mode)
                    for (g, s, value), (
                        grid,
                        _entry,
                        _pin,
                        status,
                        _trace,
                        _tally,
                    ), counter in zip(result, roads, expected, strict=True):
                        require(
                            g == grid
                            and digest(value[0]) == digest(status)
                            and s == counter,
                            "different exercise",
                        )
                    rows.append([ix, h, mode, result])
                except Exception as e:
                    raise ValueError((seed, ix, h, mode, str(e))) from e
            (out / f"{j}.json").write_bytes(encode([seed, slot, rows]))
