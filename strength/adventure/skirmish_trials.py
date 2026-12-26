"""Measure both actual cards with identical decisions, weapons and party supplies."""

import sys
from pathlib import Path
from unittest.mock import patch

from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import protector_trials as previous
    from . import skirmish
else:
    import protector_trials as previous
    import skirmish

core = previous.core
pilot = previous.pilot
ROGUE = "Rogue"
SWORD = previous.feature.SHEETS["swash"][0]
OPTIONS = (
    ("aim", ROGUE, "off"),
    ("step", ROGUE, "off"),
    ("step", SWORD, "off"),
    ("step", SWORD, "duel"),
    ("step", SWORD, "footwork"),
    ("step", SWORD, "both"),
)


def stamp():
    return [
        sha(Path(__file__).read_bytes()),
        sha(Path(skirmish.__file__).read_bytes()),
        OPTIONS,
        previous.stamp(),
    ]


def cards(deck):
    out = {}
    for name in (ROGUE, SWORD):
        [(idx, key, hand)] = [
            (i, k, v) for i, (k, v) in enumerate(deck) if k[0] == name
        ]
        require(len(hand) == 1, "stratify new kit")
        out[name] = (idx, key, hand[0])
    x, y = (t[2] for t in out.values())
    require(
        x[0].school == ""
        and x[0]._replace(school="Swashbuckler") == y[0]
        and x[1:] == y[1:],
        "another difference",
    )
    previous.feature.legal("swash", y[0])
    return out


def run(cfg, j):
    deck, opt, _, _ = cfg[0]
    index = cards(deck)
    case = pilot.draws()[j]
    team, slot, bags = pilot.assign(case, opt)
    rows = []
    for g in core.GRIDS:
        for plan, subject, option in OPTIONS:
            idx, key, hand = index[subject]
            team[slot], _, bags[slot] = hand
            kit = pilot.forge.kits.provision(tuple(bags))
            with (
                skirmish.trial(plan == "step", subject == ROGUE),
                patch.object(core.rules, "measure", previous.feature.apply),
            ):
                try:
                    z = previous.arm(
                        cfg, case, slot, key, idx, tuple(team), kit, g, "swash", option
                    )
                except Exception as exc:
                    raise ValueError((j, plan, subject, option, g)) from exc
            rows.append([plan, idx, z])
    return [case[0], slot, pilot.pack_info(kit), rows]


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
