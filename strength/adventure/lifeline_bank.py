"""All level-13 hands. Collapse a replay only when the state used by it is identical."""

import gzip
import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import lifeline_play as game
from . import lifeline_trials as subject
from .chain_catalog import require
from .validation import digest

trial = subject.trial
PLANS = ("stand", "unanswered", "respond", "ready")
COLUMNS = (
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
    "laterHome",
    "laterScroll",
    "laterSlot",
    "cast",
    "scroll",
    "start",
    "released",
    "broken",
    "reactionLost",
    "ended",
    "expired",
    "dying",
    "saves",
    "afterDeath",
    "alreadyDead",
    "signal",
    "moves",
    "offers",
    "multi",
    "capable",
    "blocked",
    "backups",
    "aidAvailable",
    "damage",
    "control",
    "last",
    "handoff",
    "together",
    "active1",
    "active2",
    "active3",
    "active4",
)


def price(crew, forms, hero, seed, m, panel, cost, extra, strict):
    values = {}
    traces = {}
    calls = 0
    for label in ("unanswered", "stand", "ready", "respond"):
        # Standing never sends a signal, never tries a trip and never
        # changes a combatant's action. If the solo path never took
        # such an action, preserve only its non-decision fields.
        if not strict and label == "stand":
            z = values["unanswered"]
            if not z["trip"] and not z["approach"]:
                values[label] = z.copy()
                for k in (
                    "offers",
                    "multi",
                    "backups",
                    "aidAvailable",
                    "damage",
                    "control",
                    "last",
                    "handoff",
                    "together",
                    "active1",
                    "active2",
                    "active3",
                    "active4",
                    "blocked",
                ):
                    values[label][k] = 0
                continue
        if not strict and label == "ready" and not values["unanswered"]["opportunity"]:
            values[label] = values["unanswered"]
            traces[label] = traces["unanswered"]
            continue
        if not strict and label == "respond" and not values["ready"]["signal"]:
            values[label] = values["ready"]
            traces[label] = traces["ready"]
            continue
        values[label], traces[label] = game.play(crew, forms, hero, seed, m, panel, cost, label, extra=extra)
        calls += 1
    return [
        bytes(values[tag][c] for tag in PLANS for c in COLUMNS).hex(),
        {k: v for k, v in traces.items() if v and k != "stand"},
    ], calls


def one(case, jobs, options, panels, cost, strict=False):
    seed, seats, trio = case
    hero = seats.index(0)
    rng = trial.base.Stream(seed)
    crew = [rng.hand(options[trio[k - 1]], i) if k else None for i, k in enumerate(seats)]
    forms = [""] * 4
    cache = {}
    rows = []
    calls = 0
    for key, deck in jobs:
        name = key[0]
        h = crew[hero] = rng.hand(deck, hero)
        extra = name in trial.more.PACKAGES
        forms[hero] = trial.more.prepared(name, h) if extra else trial.choose(name, h)
        mark = trial.base.hand_group(h, cost, forms[hero]), extra
        for m, panel in sorted(panels.items()):
            if not strict and (mark, m) in cache:
                rows.append(cache[mark, m])
                continue
            try:
                result, n = price(tuple(crew), forms, hero, seed, m, panel, cost, extra, strict)
            except Exception as exc:
                raise ValueError((seed, key, m)) from exc
            if not strict:
                cache[mark, m] = len(rows)
            rows.append(result)
            calls += n
    return seed, hero, rows, calls


def expand(rows):
    for j, row in enumerate(rows):
        if isinstance(row, int):
            require(
                0 <= row < j and (j - row) % 2 == 0 and not isinstance(rows[row], int), "wrong hand or ruler"
            )
            row = rows[row]
        yield row


def work(args):
    *folders, health, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    inputs = trial.load(folders, health, "whole")
    cases = trial.cases("whole")
    for case in cases[i::n]:
        seed = case[0]
        target = out / f"{seed}.json.gz"
        if target.exists():
            record = json.loads(gzip.decompress(target.read_bytes()))
            require(record[0] == seed and len(record[2]) == 1096, "invalid checkpoint")
            continue
        row = one(case, *inputs)
        if seed in trial.base.SAMPLE:
            full = one(case, *inputs, strict=True)
            require(list(expand(row[2])) == full[2], "unshared replay diverged")
        body = json.dumps(row, separators=(",", ":")).encode()
        part = target.with_suffix(".tmp")
        part.write_bytes(gzip.compress(body, compresslevel=2, mtime=0))
        part.rename(target)


def launch(args):
    n = int(args[-1])
    out = Path(args[-2])
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "physical workers outside project"
    )
    out.mkdir(exist_ok=True)
    spec = {
        q.name: digest(q.read_text())
        for q in Path(__file__).parent.glob("lifeline_*.py")
        if q.stem
        in (
            "lifeline_bank",
            "lifeline_play",
            "lifeline_choice",
            "lifeline_map",
            "lifeline_sight",
            "lifeline_trip",
            "lifeline_trials",
        )
    }
    receipt = out / "inputs.json"
    if receipt.exists():
        require(json.loads(receipt.read_bytes()) == spec, "checkpoint code mismatch")
    else:
        require(not list(out.glob("*.gz")), "unbound checkpoint")
        receipt.write_text(json.dumps(spec, sort_keys=True))
    tasks = [
        Job(
            str(j),
            [
                sys.executable,
                "-B",
                "-m",
                "strength.adventure.lifeline_bank",
                "part",
                *args[:-1],
                str(j),
                str(n),
            ],
            timeout=10800,
        )
        for j in range(n)
    ]
    for r in run_jobs(tasks, n):
        require(r.exitcode == 0, str(r.stderr[-1350:]))
        print(r.key, "ok", flush=True)
    require(len(list(out.glob("*.json.gz"))) == 572, "incomplete census")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        launch(sys.argv[1:])
