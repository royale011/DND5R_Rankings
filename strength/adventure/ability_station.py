"""Vary only the fort dice after a paid arrival. Count the journey and each entry once."""

import json
import sys
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

from strength.adventure import intervention_trials, watch_carry
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import ability_trials as trial
else:
    import ability_trials as trial

N = intervention_trials.STEPS[-1]
SITE = trial.day.play.FIRST.Delivery


def stamp():
    return [
        sha(Path(__file__).read_bytes()),
        trial.stamp(),
        list(intervention_trials.STEPS),
    ]


def repeat(args, tag, arm, base, events):
    prior, roll = SITE.attach, SITE.address
    out = []
    slot = args[1]
    receipts = []

    def note(g, *a, **kw):
        prior(g, *a, **kw)
        receipts.append(
            digest(
                [
                    g.committed.elapsed,
                    g.keeper,
                    g.owner_scroll,
                    [watch_carry.ledger(p) for p in g.party[:4]],
                    sorted(g.patrol.values()),
                    list(g.goods.bottles),
                ]
            )
        )

    def address(g, key):
        raw = roll(g, key)
        require(raw.startswith("fort/"), "shifted non-station dice")
        return raw if j == 0 else f"{raw}/station-repeat/{j}"

    with patch.object(SITE, "attach", note), patch.object(SITE, "address", address):
        for j in range(N):
            receipts.clear()
            scope = (
                trial.rules.measure(tag, slot, arm)
                if tag != "reserve"
                else nullcontext({})
            )
            with scope as trace, trial.pilot.supply.charges():
                z = trial.day.play.trial(args, "prior")
            logs = trial.rules.consolidate(trace)
            stats = trial.day.assess(z[0], z[1], slot)
            require(
                receipts
                and len(set(receipts)) == 1
                and z[0] == base[0]
                and stats["arrived"]
                and bool(stats["finish"]) == bool(z[3])
                and logs.get("trail") == events.get("trail"),
                "changed approach",
            )
            fort = logs.get("station")
            require((fort is None) == (tag == "reserve"), "missing station ledger")
            if j == 0:
                require(
                    encode(z) == encode(base) and fort == events.get("station"),
                    "changed initial finish",
                )
            else:
                require(out[0][0] == receipts[0], "lost supplies or changed clock")
            out.append([receipts[0], z[1:], fort])
    return out


def play(cfg, j, case, source):
    seed, seat, teams = source
    deck, opt, boards, cost = cfg
    team, slot, bags = trial.pilot.assign(case, opt)
    require(slot == seat and case[0] == seed, "different party")
    out = []
    for tag, i, h, load, lines in teams:
        key, hands = deck[i]
        require(h == trial.pilot.choice(hands, seed, slot), "different choice")
        team[slot], _, bags[slot] = hands[h]
        shipment = trial.pilot.forge.kits.provision(tuple(bags))
        require(
            encode(trial.pilot.pack_info(shipment)) == encode(load), "different gear"
        )
        for mode, arm, z, _, events in lines:
            if not trial.day.assess(z[0], z[1], seat)["arrived"]:
                continue
            args = (
                tuple(team),
                slot,
                seed,
                mode,
                key,
                cost,
                boards[mode],
                shipment,
                "respond",
            )
            try:
                proof = repeat(args, tag, arm, z, events)
            except Exception as exc:
                raise ValueError((j, tag, arm, mode)) from exc
            out.append([tag, mode, arm, proof])
    return [seed, slot, out]


def collect(src, prior, out, n, i):
    cfg = trial.bridge.setup(src)[0]
    for j, case in enumerate(trial.pilot.draws()):
        if j % n == i:
            record = json.loads((prior / f"{j}.json").read_bytes())
            (out / f"{j}.json").write_bytes(encode(play(cfg, j, case, record)))


if __name__ == "__main__":
    src, prior, out = map(Path, sys.argv[1:4])
    n = int(sys.argv[4])
    require(
        1 <= n <= 16
        and not out.resolve().is_relative_to(ROOT.resolve())
        and (prior / "inputs.txt").read_bytes() == encode(trial.stamp()),
        "external scratch and verified openings",
    )
    if len(sys.argv) == 5:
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
                    str(prior),
                    str(out),
                    str(n),
                    str(i),
                ],
                timeout=5500,
            )
            for i in range(n)
        ]
        errors = [
            x.stderr.decode()[-1600:]
            for x in run_jobs(jobs, n)
            if x.exitcode or x.timed_out or x.error
        ]
        require(not errors, str(errors[:1]))
    else:
        collect(src, prior, out, n, int(sys.argv[5]))
