"""Fresh openings and exact reference probabilities. No inferred table frequency."""

import json
import sys
from collections import Counter
from dataclasses import replace
from fractions import Fraction as F
from itertools import product
from math import prod
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from .chain_catalog import require
from .chapter_trials import named
from .militia_exchange import assault, dance, watches
from .militia_replay import (
    ARMS,
    SIGNATURE,
    Encounter,
    draw,
    geometry,
    load,
    run,
    tape,
    tasks,
)
from .validation import digest

SEEDS = (354211, 354283)
COUNT = 4096
NAMES = ("Ref", "Paladin", "Cleric", "Wizard", "Fighter", "Druid", "Bard", "Rogue", "Artificer", "Warlock")
CHECKS = (
    "old",
    "react",
    "guideOnly",
    "last",
    "waveFixed",
    "waveSpent",
    "waveSelf",
    "waveSpellSpent",
    "waveSpellSelf",
    "wave",
    "waveConserve",
    "waveOne",
    "waveSpell",
    "waveSpellBlind",
    "waveSilent",
    "noCounter",
    "waveSpellLast",
    "waveSpellRisk",
    "earlyClaws",
    "earlyRisk",
    "warned",
)


def initiative(enemy_ties, dancer_ties=True):
    """One roll per sidekick, one for each monster *type*. Excludes surprise.
    'Guide' partitions the rarer starts with paid intervention by bow before
    both enemy turns and no other intervening ally.
    """
    result = Counter()
    for a, g in product(range(12, 32), range(7, 27)):
        name = "dance" if a > g or (a == g and dancer_ties) else "pair"

        def behind(n, b):
            return F(max(0, min(20, n - b - 1 + int(enemy_ties))), 20)

        odds = [behind(min(a, g), b) for b in (2, 2, 3, 2)]
        result[name] += prod(odds) / 400
        result[name + "Guide"] += prod(odds[:2] + odds[3:]) * (1 - behind(max(a, g), 3)) / 400
    return result


def exact(team, board):
    """Closed forms for the opening assignment and the old four-claw experiment."""
    z = Encounter(board, ARMS["react"].plan)
    node = board["positions"][z.intent.point]
    require(node["reach"] == [10, 5, 10, 5] and node["feet"] == 40, "not the compact formation")
    chances = dance(watches(team), tuple(node["reach"]), tuple(map(tuple, board["links"])))

    def event(predicate):
        return sum((p for mask, p in chances if predicate(mask)), F())

    frozen = event(lambda mask: mask & 2)
    return {
        "guardDown": frozen * assault(True, 5)[0] + (1 - frozen) * assault(False, 5)[0],
        "switchOnSave": event(lambda mask: not mask & 2 and mask & 13),
        "firstFourth": event(lambda mask: not mask & 2 and mask & 8),
        "allDisabled": event(lambda mask: mask == 15),
    }


def check(task, boards, batch, count=COUNT):
    # If the guide triggered intervention with an arrow, the guide must be
    # last to receive a fresh turn in this uninterrupted response interval.
    panels = {}
    for label in CHECKS:
        arm = ARMS[label]
        arm = replace(arm, triage=replace(arm.triage, order=(0, 1, 3, 2)))
        panels[label] = (Encounter(boards[arm.plan.board], arm.plan), arm)
    totals = {k: Counter() for k in panels}
    for i in range(count):
        seed = batch * 10000 + i
        team = draw(task, seed)
        dice = tape(seed)
        r = {key: run(scene, arm, team, dice) for key, (scene, arm) in panels.items()}
        for key, value in r.items():
            totals[key].update(value)
            for attr in ("down", "acted", "readyAfter"):
                d = value[attr] - r["wave"][attr]
                totals[key][attr + "Higher"] += d > 0
                totals[key][attr + "Lower"] += d < 0
            totals[key]["newLock"] += value["noActions"] and not r["wave"]["noActions"]
            totals[key]["avoidLock"] += r["wave"]["noActions"] and not value["noActions"]
    return [{**named(task[0]), "arm": k, "batch": batch, "count": count, **totals[k]} for k in panels]


def worker(args):
    root, body, casts, hands, prices, out = map(Path, args[:6])
    i, n = map(int, args[6:])
    roster = load(root, body, casts, hands, prices, SIGNATURE)
    grids, decision = geometry.build()
    plans = [(t, b) for t in tasks(roster) if t[0][0] in NAMES for b in SEEDS]
    rows = [r for t, b in plans[i::n] for r in check(t, grids[decision["primary"]], b)]
    (out / f"{i}.json").write_text(json.dumps(rows), encoding="utf8")


def execute(files, n):
    out = Path(files[-1])
    require(not out.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16, "external work only")
    out.mkdir()
    jobs = [
        Job(
            str(i),
            (
                sys.executable,
                "-B",
                "-m",
                "strength.adventure.militia_confirm",
                "part",
                *files,
                str(i),
                str(n),
            ),
            timeout=1500,
        )
        for i in range(n)
    ]
    for r in run_jobs(jobs, n):
        require(not r.exitcode, str(r.stderr[-850:]))
    data = sorted(
        (t for i in range(n) for t in json.loads((out / f"{i}.json").read_bytes())),
        key=lambda t: (t["identity"], t["anchor"], t["arm"], t["batch"]),
    )
    require(len(data) == len(SEEDS) * len(NAMES) * 2 * len(CHECKS), "confirmation size")
    (out / "fresh.json").write_text(json.dumps(data), encoding="utf8")
    print(len(data), digest(data))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        worker(sys.argv[2:])
    else:
        execute(sys.argv[1:7], int(sys.argv[7]))
