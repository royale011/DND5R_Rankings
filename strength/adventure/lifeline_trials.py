"""Common openings for arrival, recovery, contact, next opportunity and delivery."""

import json
import sys
from pathlib import Path

from . import lifeline_play as play
from . import timely_trials as trial
from .chain_catalog import require
from .station_trials import dispatch

DATA = (*play.PLANS,)
COMPACT = ("stand", "unanswered", "respond", "ready")
FIELDS = (
    "safe",
    "dead",
    "patrol",
    "patrolDead",
    "trip",
    "travellers",
    "actor",
    "round",
    "present",
    "slots",
    "joined",
    "station",
    "roadClear",
    "failedRoad",
    "laterHome",
    "laterScroll",
    "laterSlot",
    "cast",
    "scroll",
    "start",
    "heldSlot",
    "heldScroll",
    "expired",
    "broken",
    "reactionLost",
    "ended",
    "released",
    "dying",
    "saves",
    "afterDeath",
    "alreadyDead",
    "usingSlot",
    "approach",
    "blocked",
    "signal",
    "moves",
    "feet",
    "dash",
    "disengage",
    "laterClear",
    "laterLimit",
    "laterRounds",
    "opportunity",
    "apart",
    "offers",
    "near",
    "before",
    "capable",
    "backups",
    "aidAvailable",
    "active1",
    "active2",
    "active3",
    "active4",
    "multi",
    "deferred",
    "retry",
    *play.TRIGGERS,
)


def run(case, jobs, options, panels, cost, *, plans=DATA, full=False, check=False):
    seed, seats, trio = case
    hero = seats.index(0)
    rng = trial.base.Stream(seed)
    crew = [rng.hand(options[trio[k - 1]], i) if k else None for i, k in enumerate(seats)]
    forms = [""] * 4
    rows = []
    cache = {}
    for j, (key, hands) in enumerate(jobs):
        name = key[0]
        card = crew[hero] = rng.hand(hands, hero)
        extra = name in trial.more.PACKAGES
        forms[hero] = trial.more.prepared(name, card) if extra else trial.choose(name, card)
        mark = (trial.base.hand_group(card, cost, forms[hero]), extra) if full and not check else j
        for m, panel in sorted(panels.items()):
            if (mark, m) in cache:
                rows.append(cache[mark, m])
                continue
            if full:
                cache[mark, m] = len(rows)
            results = {}
            receipts = {}
            for label in plans:
                if not check and label != "stand" and not results["stand"][FIELDS.index("capable")]:
                    results[label] = results["stand"]
                    continue
                if not check and label in ("wait", "waitAlone"):
                    other = "respond" if label == "wait" else "unanswered"
                    if receipts[other].get("choice") in (None, "together"):
                        results[label] = results[other]
                        receipts[label] = receipts[other]
                        continue
                try:
                    book, note = play.play(tuple(crew), forms, hero, seed, m, panel, cost, label, extra=extra)
                    results[label] = [book[k] for k in FIELDS]
                    receipts[label] = note
                except Exception as e:
                    raise ValueError((seed, hero, name, m, label)) from e
            for ctrl, other in (("respond", "wait"), ("unanswered", "waitAlone")):
                if other in receipts:
                    require(play.shared(receipts[ctrl], receipts[other]), "waiter changed prefix")
            if not results["stand"][FIELDS.index("capable")]:
                require(all(x == results["stand"] for x in results.values()), "no available actor")
            if full:
                rows.append([list(results.values()), {k: v for k, v in receipts.items() if v}])
            else:
                rows.append([name, m, list(results.values()), {k: v for k, v in receipts.items() if v}])
    return [seed, hero, rows]


def work(args):
    dataset = args[0]
    *folders, health, out = map(Path, args[1:-2])
    i, n = map(int, args[-2:])
    full = dataset == "whole"
    inputs = trial.load(folders, health, "whole" if full else "old")
    cases = trial.cases("whole") if full else sorted(trial.cases("old") + trial.cases("new"))
    require(dataset in ("smoke", "panels", "whole"), "unknown experiment")
    if dataset == "smoke":
        cases = cases[:14] + cases[572:586]
    results = []
    for case in cases[i::n]:
        strict = case[0] in trial.base.SAMPLE if full else case[0] % 10000 in (0, 33, 181)
        row = run(case, *inputs, plans=COMPACT if full else DATA, full=full, check=strict)
        (out / f"{case[0]}.done").write_text(json.dumps(row, separators=(",", ":")))
        results.append(row)
    (out / f"{i}.json").write_text(json.dumps(results, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("lifeline_trials", sys.argv[1:-1], int(sys.argv[-1]))
