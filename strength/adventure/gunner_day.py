"""Hold the card and opening fixed while testing which part belongs to Close-Quarters Shooting."""

import sys
from collections import Counter
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

from strength.adventure import point_blank, spellshot_repeats, watch_carry
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

trial = point_blank.control
book = trial.book
gate = trial.guard
N = spellshot_repeats.N
PLANS = (
    (point_blank.base, "knife"),
    (point_blank.pistol, "fire"),
    (point_blank.pistol, "trained"),
)


def path(args, kit, mode, pace):
    original = gate.address
    old_attach = gate.attach
    slot = args[1]
    snapshots = []

    def capture(g, *a):
        old_attach(g, *a)
        snapshots.append(
            digest(
                [
                    g.committed.elapsed,
                    [watch_carry.ledger(p) for p in g.party[:4]],
                    g.keeper,
                    sorted(g.patrol.values()),
                    list(g.goods.bottles),
                    g.owner_scroll,
                ]
            )
        )

    def variation(g, event):
        k = original(g, event)
        require(k.startswith("fort/"), "rerolled mountain")
        return k if not rep else k + "/station-repeat/" + str(rep)

    def disallow(area, qualify):
        # The player retains the same preference for the gun and has
        # paid the same reload. Only the exception to disadvantage is off.
        return nullcontext()

    out = []
    with (
        patch.object(book, "close_quarters", disallow)
        if mode == "fire"
        else nullcontext(),
        patch.object(gate, "address", variation),
        patch.object(gate, "attach", capture),
        trial.pilot.supply.charges(),
    ):
        for rep in range(N):
            snapshots.clear()
            with trial.stance(slot, args[0][slot], pace, Counter()):
                raw = trial.field(args, kit)
            if not raw[2]:
                require(not rep and not snapshots, "lost arrival")
                return [raw, []]
            require(snapshots and len(set(snapshots)) == 1, "different approach")
            if rep == 0:
                prior = raw
                stamp = snapshots[0]
            require(
                prior[0][0] == raw[0][0]
                and raw[1:3] == prior[1:3]
                and stamp == snapshots[0],
                "changed supply",
            )
            out.append([stamp, *raw[0][1:], raw[3]])
    return [prior, out]


def one(spec, j):
    (deck, opt, boards, cost), gear, _ = spec
    c = trial.pilot.draws()[j]
    team, slot, bags = trial.pilot.assign(c, opt)
    rows = []
    for name, policy in PLANS:
        ix = next(i for i, t in enumerate(deck) if t[0][0] == name)
        key, hands = deck[ix]
        [(team[slot], _mass, bags[slot])] = hands
        mix = trial.pilot.forge.kits.provision(tuple(bags))
        kit = gear[ix, 0]
        require(
            (policy == "knife") == (kit["role"] != "Pistolero"),
            "mismatched weapon policy",
        )
        runs = []
        for g in trial.mission.second_mission.road.GRIDS:
            arg = tuple(team), slot, c[0], g, key, cost, boards[g], mix, "respond"
            for pace in trial.VIEWS:
                try:
                    runs.append(path(arg, kit, policy, pace))
                except Exception as err:
                    raise ValueError((c[0], key, g, pace)) from err
        rows.append([ix, runs])
    return [c[0], slot, rows]


def version():
    return [sha(Path(__file__).read_bytes()), point_blank.stamp(), N]


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    if len(sys.argv) == 4:
        out.mkdir()
        (out / "inputs.txt").write_bytes(encode(version()))
        jobs = [
            Job(
                str(i),
                [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
                timeout=3800,
            )
            for i in range(n)
        ]
        errors = [
            x.stderr.decode()[-1730:]
            for x in run_jobs(jobs, n)
            if x.exitcode or x.error or x.timed_out
        ]
        require(not errors, str(errors[:1]))
    else:
        cfg = trial.setup(src)
        for j in range(int(sys.argv[4]), 572, n):
            (out / f"{j}.json").write_bytes(encode(one(cfg, j)))
