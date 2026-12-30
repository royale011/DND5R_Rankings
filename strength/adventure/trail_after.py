"""Bound the value of timely aid without declaring a combat winner."""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from .chain_catalog import require
from .militia_replay import draw, tape
from .trail_cards import load
from .trail_round import Round, assemble
from .trail_trials import SEEDS, SIGNATURE, STARTS, conditions, fields, group
from .validation import digest

STUDY = ("quietSaves", "quietNoAid", "guideSaves", "riskSaves", "troopFirst")
READOUT = ("safe", "out", "awake", "stable", "all", "visits", "successes", "saves")


@lru_cache(None)
def exact(good=0, bad=0):
    """Exact chance to live until stable or waking up. No attacks, bonuses or helpers."""
    require(type(good) is int and type(bad) is int and 0 <= good <= 3 and 0 <= bad <= 4, "bad death ledger")
    if good == 3:
        return F(1)
    if bad >= 3:
        return F()
    return (1 + 10 * exact(good + 1, bad) + 8 * exact(good, bad + 1) + exact(good, bad + 2)) / 20


def follow(game, helping, *, roster=False):
    # A conditional uninterrupted interval, not a prediction that no
    # creature will attack. All first-round injuries and resources stand.
    m = game.line
    require(game.arrive.exposed is not None and game.arrive.rounds == 1, "not yet engaged")
    hp = list(m.hp)
    passed = list(m.passed)
    fails = list(m.fails)
    dead, stable, frozen = m.dead, m.stable, m.frozen
    order = [j for entry in game.order for j in ((0, 1) if entry == 6 else (2,) if entry == 7 else ())]
    reach = game.board["distances"]
    asks = helped = saves = 0

    def unresolved(j):
        return not hp[j] and not ((dead | stable) >> j & 1)

    for rnd in range(2, 7):
        if not any(unresolved(k) for k in order):
            break
        for j in order:
            if dead >> j & 1:
                continue
            if unresolved(j):
                saves += 1
                r = game.dice.d(f"road/death/{j}/{rnd}")
                if r == 20:
                    hp[j] = 1
                elif r != 1 and r + m.aura[j] >= 10:
                    passed[j] += 1
                else:
                    fails[j] += 2 if r == 1 else 1
                if fails[j] >= 3:
                    dead |= 1 << j
                elif passed[j] >= 3:
                    stable |= 1 << j
                if not unresolved(j):
                    passed[j] = fails[j] = 0
            if hp[j] and helping and not (frozen >> j & 1):
                # No player is assigned here. A soldier can reach one
                # adjacent casualty and spends a whole Help action on them.
                victim = next((k for k in order if unresolved(k) and reach[7 + j][7 + k] <= 5), None)
                if victim is not None:
                    asks += 1
                    roll = game.dice.d(f"road/help/{j}/{victim}/{rnd}")
                    if roll + int(j == 2) >= 10:
                        helped += 1
                        stable |= 1 << victim
                        passed[victim] = fails[victim] = 0
            if (
                frozen >> j & 1
                and not dead >> j & 1
                and game.dice.d(f"road/again/{j}/{rnd}") + int(j == 2) + m.aura[j] >= 18
            ):
                frozen &= ~(1 << j)
    require(not any(unresolved(k) for k in order), "unresolved after five additional saves")
    awake = sum(v > 0 for v in hp)
    require(awake + stable.bit_count() + dead.bit_count() == 3, "missing victim")
    if roster:
        return dead, stable
    return dict(
        zip(
            READOUT,
            (
                3 - dead.bit_count(),
                dead.bit_count(),
                awake,
                stable.bit_count(),
                int(not dead),
                asks,
                helped,
                saves,
            ),
            strict=True,
        )
    )


def sample(task, world, name, batch):
    f = conditions(name)
    arms = {k: f[k] for k in STUDY}
    stats = {k: Counter() for k in arms}
    for i in range(STARTS[name]):
        seed = batch * 10000 + i
        kit = assemble(draw(task, seed))
        dice = tape(seed)
        observations = {}
        for k, case in arms.items():
            battle = Round(world, kit, dice, case)
            value = battle.play()
            r = stats[k]
            solo = follow(battle, False)
            joint = follow(battle, True)
            observations[k] = joint
            for a in ("up", "falls", "soldierTurns", "recovered", "helpedUp", "slots", "natural", "stable"):
                r[a] += value[a]
            for prefix, counts in (("solo", solo), ("help", joint)):
                r.update({prefix + "_" + q: v for q, v in counts.items()})
            r["savedByMilitia"] += joint["safe"] > solo["safe"]
            r["worseWithHelp"] += joint["safe"] < solo["safe"]
            r["earlierStabilization"] += joint["awake"] < solo["awake"]
            r["spared"] += joint["safe"] - solo["safe"]
        for k in ("quietSaves", "quietNoAid"):
            before = observations["quietNoAid"]
            after = observations[k]
            stats[k]["more"] += int(after["safe"] > before["safe"])
            stats[k]["less"] += int(after["safe"] < before["safe"])
            stats[k]["otherwise"] += int(after["safe"] == before["safe"])
    return task[0], batch, stats


def worker(args):
    name = args[0]
    *paths, out = map(Path, args[1:8])
    i, n = map(int, args[8:])
    roster = load(*paths, SIGNATURE)
    scenes, _ = fields()
    jobs = [(t, b) for t in group(roster, name) for b in SEEDS[name]]
    results = []
    for t, b in jobs[i::n]:
        data = {}
        for mode, scene in scenes.items():
            _, _, rows = sample(t, scene, name, b)
            data.update({mode + "/" + k: r for k, r in rows.items()})
        results.append([t[0], b, data])
    (out / f"{i}.json").write_text(json.dumps(results), encoding="utf8")


def execute(name, files, n):
    out = Path(files[-1])
    require(
        name in SEEDS and not out.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16,
        "external workspace",
    )
    out.mkdir()
    jobs = [
        Job(
            str(i),
            (
                sys.executable,
                "-B",
                "-m",
                "strength.adventure.trail_after",
                "part",
                name,
                *files,
                str(i),
                str(n),
            ),
            timeout=2300,
        )
        for i in range(n)
    ]
    for r in run_jobs(jobs, n):
        require(r.exitcode == 0, str(r.stderr[-1100:]))
    total = sorted(z for i in range(n) for z in json.loads((out / f"{i}.json").read_bytes()))
    (out / "sums.json").write_text(json.dumps(total, separators=(",", ":")), encoding="utf8")
    print(name, digest(total))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        worker(sys.argv[2:])
    else:
        execute(sys.argv[1], sys.argv[2:9], int(sys.argv[9]))
