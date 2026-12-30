"""Replay with end-of-turn Constitution saves at zero HP, keeping legacy versions immutable."""

import json
import sys
from copy import deepcopy
from pathlib import Path

from strength.storage import ROOT

from . import afterguard_cases as cases
from . import afterguard_finish as finish
from . import afterguard_trace as trace
from . import afterguard_word as word
from .chain_catalog import require
from .station_trials import dispatch
from .validation import digest

bank = cases.source.bank
trial = cases.trial


def replay(args, extra, *, correct=True):
    from contextlib import nullcontext

    with trace.track() as log, word.combat() if correct else nullcontext([]) as checks:
        split = cases.source.recover(args, "hold", extra=extra)
        before = len(checks)
        g = split.field
        init = split.previous
        if not split.evacuated and g.finished == "cleared":
            safe, dead = init[:2]
        else:
            log.clear()
            g = trace.clock.continue_field(split)
            g.battle_end = g.tick
            trace.travel.after_clear(g)
            totals = trace.trials.tally(g, split, None, 0)
            safe, dead = totals["safe"], totals["dead"]
        result = {
            "team": safe,
            "dead": dead,
            "out": int(split.evacuated),
            "end": g.finished,
            "met": 0,
            "rest": 0,
            "saves": len(checks),
            "early": before,
            "freed": sum(r[-1] for r in checks),
            "slots": init[7],
            "oldGate": init[4],
            "ticks": trace.cleared_at(g) if g.finished == "cleared" else g.tick,
        }
        if g.finished == "cleared":
            require(len(log) <= 1, "multiple settlement sequences")
            state, events = trace.before_wait(log[0] if log else (g, deepcopy(g), {}))
            quiet = word.quiet(state, events)
            r = finish.earliest(state, events, away=split.evacuated)
            require(r["condition"] not in ("unsafe", "path", "pack"), "new clearance needs inspection")
            result.update(
                met=r["met"],
                rest=r["waited"],
                quiet=len(quiet),
                at=r["finish"],
                method=r["method"],
                actor=r["speaker"],
                canWait=r["canWait"],
                gate=r["condition"],
            )
        return result, init


def select(files, source, out, scope):
    require(scope in ("base", "other", "all"), "trial scope")
    require(
        not out.resolve().is_relative_to(ROOT) and not source.resolve().is_relative_to(ROOT), "external runs"
    )
    *paths, health = files
    jobs, *_ = trial.load(paths, health, "whole")
    full = json.loads((source / "sums.json").read_bytes())
    require(digest(full) == cases.parent.patrol_review.public()["roster"], "incorrect battles")
    out.mkdir()
    size = 0
    for s, entries in full:
        picked = [
            [j, m, results[2]]
            for j, m, _, _, results in entries
            if scope == "all" or (jobs[j][0][1] != "subclass") == (scope == "base")
        ]
        if picked:
            (out / f"{s}.json").write_text(json.dumps(picked, separators=(",", ":")))
        size += len(picked)
    print(size, scope, flush=True)


def part(argv):
    *folders, health, selection, out = map(Path, argv[:-2])
    i, n = map(int, argv[-2:])
    jobs, options, panels, cost = trial.load(folders, health, "whole")
    seeds = [x for x in sorted(trial.cases("whole")) if (selection / f"{x[0]}.json").exists()]
    tasks = [[] for _ in range(n)]
    totals = [0] * n
    for row in sorted(seeds, key=lambda x: -(selection / f"{x[0]}.json").stat().st_size):
        k = totals.index(min(totals))
        tasks[k].append(row)
        totals[k] += (selection / f"{row[0]}.json").stat().st_size
    results = []
    for s, seats, trio in tasks[i]:
        hero = seats.index(0)
        rng = trial.base.Stream(s)
        crew = [rng.hand(options[trio[k - 1]], j) if k else None for j, k in enumerate(seats)]
        forms = [""] * 4
        path = out / f"case-{s}.json"
        batch = []
        memo = {}
        for j, mode, prior in json.loads((selection / f"{s}.json").read_bytes()):
            key, deck = jobs[j]
            name = key[0]
            h = crew[hero] = rng.hand(deck, hero)
            extra = name in trial.more.PACKAGES
            forms[hero] = trial.more.prepared(name, h) if extra else trial.choose(name, h)
            marker = (
                (j if s in trial.base.SAMPLE else trial.base.hand_group(h, cost, forms[hero])),
                extra,
                mode,
            )
            args = tuple(crew), tuple(forms), hero, s, mode, panels[mode], cost
            try:
                if marker not in memo:
                    memo[marker] = replay(args, extra)
                data, prefix = memo[marker]
                require(prefix == prior or data["early"], "unrelated prefix changed")
                batch.append([s, j, mode, int(prefix != prior), data])
            except Exception as exc:
                raise ValueError((s, j, mode, name)) from exc
        path.write_text(json.dumps(batch, separators=(",", ":")))
        results.extend(batch)
    (out / f"{i}.json").write_text(json.dumps(results, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        part(sys.argv[2:])
    elif sys.argv[1] == "select":
        *files, source, out = map(Path, sys.argv[3:])
        select(files, source, out, sys.argv[2])
    else:
        dispatch("afterguard_combat", sys.argv[1:-1], int(sys.argv[-1]))
