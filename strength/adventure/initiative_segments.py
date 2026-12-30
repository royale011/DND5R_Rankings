"""Separate initiative in the approach from the new roll after taking the piece."""

import json
import lzma
import sys
from pathlib import Path
from unittest.mock import patch

from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import initiative_arms as arm
else:
    import initiative_arms as arm

trials = arm.pair.paired
engine = trials.core.bridge.site.engine


def stamp():
    return [
        sha(Path(__file__).read_bytes()),
        arm.pair.stamp(arm),
        sha(Path(engine.__file__).read_bytes()),
    ]


def crossed(
    cfg, case, idx, key, group, seat, mode, pack, short, base, active, *, exit_only
):
    old = engine.FinalRoom
    before = base if exit_only else active
    prior = trials.assignment_entry
    value = group[seat]
    arm.legal(short, value)
    increase = max(value.stats[2], 1) if short == "reflex" else 5
    queues = {}

    class Limit(old):
        def turn_order(self):
            p = self.party[seat]
            require(self.condition not in queues, "reroll")
            with arm.priority(p, increase, exit_only, arm.Counter()):
                order = super().turn_order()
            queues[self.condition] = order
            return order

    with (
        arm.apply(short, seat, before[1]),
        patch.object(engine, "FinalRoom", Limit),
        prior.capture() as seals,
        trials.exit_masks.collect() as people,
        trials.pilot.supply.charges(),
    ):
        output = engine.scenario(
            case, idx, key, group, seat, cfg[0][3], cfg[1], mode, pack, survey=True
        )
    require(encode(seals) == encode(before[5]), "changed earlier handoff")
    ends = prior.outcomes(output)
    for (tag, marks), t in zip(people, ends, strict=True):
        trials.exit_masks.verify(marks, seat, t)
        require((tag in queues) == bool(t["acquired"]), "order without piece")
    return [seals, output, people, queues]


def one(cfg, j, first):
    seed, seat, tests = first
    deck, options, _, _ = cfg[0]
    case = trials.pilot.draws()[j]
    group, slot, gear = trials.pilot.assign(case, options)
    require(seed == case[0] and seat == slot, "bad seat")
    lines = []
    for short, i, h, plan, rows in tests:
        key, cards = deck[i]
        require(
            key[0] == arm.SHEETS[short][0]
            and h == trials.pilot.choice(cards, seed, seat),
            "changed build",
        )
        group[seat], _, gear[seat] = cards[h]
        supplies = trials.pilot.forge.kits.provision(tuple(gear))
        require(
            encode(trials.pilot.pack_info(supplies)) == encode(plan), "different packs"
        )
        for k, g in enumerate(trials.core.GRIDS):
            off, active = rows[2 * k : 2 * k + 2]
            require(
                off[:2] == [g, "off"] and active[:2] == [g, arm.SHEETS[short][2][0]],
                "wrong comparison",
            )
            additions = []
            for early in (True, False):
                linked = active if early else off
                if any(
                    v["acquired"] for v in trials.assignment_entry.outcomes(linked[3])
                ):
                    trial = crossed(
                        cfg,
                        case,
                        i,
                        key,
                        tuple(group),
                        seat,
                        g,
                        supplies,
                        short,
                        off,
                        active,
                        exit_only=not early,
                    )
                else:
                    trial = [linked[5], linked[3], linked[6], {}]
                additions.append(trial)
            lines.append([short, g, *additions])
    return [seed, seat, lines]


def work(src, out, first, n, i):
    cfg = trials.core.bridge.setup(src)
    with lzma.open(first) as archive:
        for j, raw in enumerate(archive):
            if j % n != i:
                continue
            answer = one(cfg, j, json.loads(raw))
            (out / f"{j}.json").write_bytes(encode(answer))


def begin(src, out, first, n):
    require(
        not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve())
        and 1 <= n <= 16,
        "external",
    )
    out.mkdir()
    (out / "inputs.txt").write_bytes(encode([stamp(), sha(first.read_bytes())]))
    jobs = [
        Job(
            str(i),
            [
                sys.executable,
                "-B",
                __file__,
                str(src),
                str(out),
                str(first),
                str(n),
                str(i),
            ],
            timeout=5100,
        )
        for i in range(n)
    ]
    errors = [
        t.stderr.decode()[-1720:]
        for t in run_jobs(jobs, n)
        if t.exitcode or t.error or t.timed_out
    ]
    require(not errors, str(errors[:2]))


if __name__ == "__main__":
    src, out, first = map(Path, sys.argv[1:4])
    n = int(sys.argv[4])
    if len(sys.argv) == 5:
        begin(src, out, first, n)
    else:
        work(src, out, first, n, int(sys.argv[5]))
