"""Control one confound in the predeclared L13 comparison, with no extra style share."""

import sys
from pathlib import Path
from unittest.mock import patch

from strength.adventure import social_roster
from strength.adventure import style_trials as trial
from strength.adventure.chain_catalog import read, require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs

ORIGINAL = trial.positions
LEVELS = ((1, (4, 4, 2)), (4, (1, 1)), (6, (1, 1)), (8, (1, 4)), (12, (2, 2)))


def progression():
    farmer = read("backgrounds.json", "/background/56")
    options = farmer["ability"][0]["choose"]["weighted"]
    raw = [10, 15, 15, 8, 14, 8]
    prices = (0, 1, 2, 3, 4, 5, 7, 9)
    require(
        farmer["name"] == "Farmer"
        and farmer["source"] == "XPHB"
        and {"con", "wis"} <= set(options["from"])
        and options["weights"] == [2, 1]
        and sum(prices[n - 8] for n in raw) == 27,
        "illegal start",
    )
    path = []
    for level, raises in LEVELS:
        for stat in raises:
            raw[stat] += 1
        path.append([level, raw.copy()])
    require(raw == [10, 20, 18, 8, 17, 8], "different modifiers")
    return path


def stamp():
    return [
        trial.stamp(),
        sha(Path(__file__).read_bytes()),
        progression(),
        trial.close.purchase(),
    ]


def farmer(p):
    origin = p.kit.origin
    hand = origin.aid.hand
    skills = trial.close.SKILLS
    stats = tuple((v - 10) // 2 for v in progression()[-1][1])
    require(
        stats == p.stats
        and hand.hp == 134
        and hand.armor == 17
        and p.far.name == "Longbow"
        and p.close.name == "Shortsword"
        and p.kit.strength_save == 5
        and p.saves == (5, 5, 9, -1, 3, -1),
        "changed baseline",
    )
    scores = [
        stats[social_roster.ABIL.index(a)] + 5 * int(s in skills)
        for s, a in social_roster.COLUMNS.items()
    ]
    actor = social_roster.actor(scores, skills)
    seat = hand.entry.seat._replace(actor=actor)
    hand = hand._replace(
        hp=hand.hp + trial.close.purchase()["tough"],
        entry=hand.entry._replace(seat=seat),
    )
    return p._replace(
        kit=p.kit._replace(origin=origin._replace(aid=origin.aid._replace(hand=hand)))
    )


def archers(cfg, case):
    cost = cfg[0][3]
    for role, name, i, key, group, seat, load in ORIGINAL(cfg, case):
        if role != "archer":
            continue
        actor = farmer(group[seat])
        k = trial.close.relay_profile.key
        require(
            cost.setdefault(k(actor), cost[k(group[seat])]) == cost[k(group[seat])],
            "changed Hit Dice",
        )
        packs = list(load.equipment)
        bag = packs[seat]
        require(
            bag.load == 8422 and bag.price == 523300, "not the declared archery pack"
        )
        # The 50 GP option is kept in the unissued budget, not free coins carried by the group.
        packs[seat] = bag._replace(price=bag.price + 5000)
        supply = trial.test.pilot.forge.kits.provision(tuple(packs))
        require(
            supply.owners() == load.owners() and supply.purchase == load.purchase,
            "changed ownership",
        )
        yield (
            role,
            name,
            i,
            key,
            group[:seat] + (actor,) + group[seat + 1 :],
            seat,
            supply,
        )


def replay(cfg, j, case):
    with patch.object(trial, "positions", archers):
        return trial.run(cfg, j, case)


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
            x.stderr.decode()[-1483:]
            for x in run_jobs(jobs, n)
            if x.exitcode or x.timed_out or x.error
        ]
        require(not errors, str(errors[:1]))
    else:
        cfg = trial.test.bridge.setup(src)
        for j, case in enumerate(trial.cases()):
            if j % n == int(sys.argv[4]):
                (out / f"{j}.json").write_bytes(encode(replay(cfg, j, case)))
