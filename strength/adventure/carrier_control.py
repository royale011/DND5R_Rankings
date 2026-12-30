"""Predeclare a fresh full cycle of teammate trios for thirteen base classes and one reserve."""

import sys
from functools import lru_cache
from itertools import product
from pathlib import Path
from unittest.mock import patch

from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import carrier_grip as grasp
else:
    import carrier_grip as grasp

T = grasp.trial.T
calendar = T.pilot.day.play.model.base.timing.base.trials
NAMES = ("Ref", *calendar.teams.CLASSES)
SEEDS = (362191, 362197)
ORDERS = ("original", "carrier")
RULES = tuple(product(ORDERS, (False, True)))


@lru_cache(None)
def roster():
    frames = []
    for wave in SEEDS:
        for i, trio in enumerate(calendar.cycle.sequence(wave)):
            if i % 24 == 0:
                seats = calendar.cycle.panels.cycle(
                    calendar.teams.POSITIONS, wave, f"line/{i}"
                )
            frames.append((wave * 10000 + i, seats[i % 24], trio))
    require(
        len({q[0] for q in frames}) == len(frames) == 572
        and not {q[0] for q in frames} & {v[0] for v in T.pilot.draws()},
        "overlapping openings",
    )
    return frames


def stamp():
    return [
        sha(Path(__file__).read_bytes()),
        grasp.stamp(),
        NAMES,
        SEEDS,
        RULES,
        digest(roster()),
    ]


def base_case(args, order):
    old = grasp.prior.Stream.number

    def paired(stream, key, n):
        if key.startswith("exit-check/"):
            _, u, i = key.split("/")
            key = grasp.prior.address(int(u), int(i))
        return old(stream, key, n)

    with patch.object(grasp.prior.Stream, "number", paired):
        return grasp.trial.walk(*args, order, "attempt")


def one(cfg, j):
    case = roster()[j]
    crew, slot, bags = T.pilot.assign(case, cfg[0][1])
    items = []
    deck = cfg[0][0]
    for name in NAMES:
        [(i, key, cards)] = [(i, k, c) for i, (k, c) in enumerate(deck) if k[0] == name]
        idx = T.pilot.choice(cards, case[0], slot)
        crew[slot], _, bags[slot] = cards[idx]
        require(crew[slot].kit.apply().hand.cls == name, "other class")
        packs = T.pilot.forge.kits.provision(tuple(bags))
        entries = []
        for grid in T.core.GRIDS:
            # No subclass-only initiative on the common base cards.
            args = cfg, case, i, key, tuple(crew), slot, grid, packs, "reserve", 0
            try:
                original = base_case(args, "original")
                slips = original[3]
                if not slips:
                    variants = [[original, {}] for _ in RULES]
                else:
                    variants = [[original, {}], grasp.try_case(args, "original")]
                    if any(x[2] and x[1] != x[0] for x in slips.values()):
                        variants.extend(
                            [
                                [base_case(args, "carrier"), {}],
                                grasp.try_case(args, "carrier"),
                            ]
                        )
                    else:
                        variants.extend(variants[:])
                require(
                    len(variants) == 4
                    and all(v[0][0] == original[0] for v in variants),
                    "changed early events",
                )
            except Exception as e:
                raise ValueError((j, name, grid)) from e
            entries.append([grid, variants])
        items.append([name, i, idx, T.pilot.pack_info(packs), entries])
    return [case[0], slot, items]


def begin(src, out, n):
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    if out.exists():
        require(
            (out / "inputs.txt").read_bytes() == encode(stamp()), "mismatched evidence"
        )
    else:
        out.mkdir()
        (out / "inputs.txt").write_bytes(encode(stamp()))
    jobs = [
        Job(
            str(i),
            [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
            timeout=4800,
        )
        for i in range(n)
    ]
    errors = [
        t.stderr.decode()[-1263:]
        for t in run_jobs(jobs, n)
        if t.exitcode or t.timed_out or t.error
    ]
    require(not errors, str(errors[:3]))


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    if len(sys.argv) == 4:
        begin(src, out, n)
    else:
        cfg = T.core.bridge.setup(src)
        for j in range(int(sys.argv[4]), 572, n):
            target = out / f"{j}.json"
            if target.is_file():
                continue
            staged = target.with_suffix(".part")
            staged.write_bytes(encode(one(cfg, j)))
            staged.replace(target)
