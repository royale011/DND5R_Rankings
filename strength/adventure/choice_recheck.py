"""Cross a predeclared reservation with a later continuation. No stacking of single-effect gains."""

import json
import sys
from collections import Counter
from pathlib import Path

from . import choice_continue as checkpoint
from . import choice_reserve as budget
from .chain_catalog import require
from .station_trials import dispatch

full = budget.full
teams = budget.teams


class Retain(checkpoint.Remainder, budget.Relief):
    pass


def work(args):
    *folders, health, books, prior, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    jobs, opts, _, cost = teams.load(folders, health, books)
    maps, _ = full.verify_geometry()
    trials = json.loads((prior / "sums.json").read_bytes())
    rows = []
    for case, (s, records) in zip(
        sorted(teams.cases("all") + teams.cases("fresh"))[i::n], trials[i::n], strict=True
    ):
        require(case[0] == s, "wrong crew")
        team, hero = teams.crew(case, opts)
        updated = []
        for name, mode, arms in records:
            team[hero] = jobs[name]
            for plan in budget.PLANS:
                raw = arms[plan][0][: len(full.METRICS)]
                r = dict(zip(full.METRICS, raw, strict=True))
                if not r["mouth"] or r["engine"]:
                    continue
                game = budget.setup(tuple(team), cost, mode, s, maps[mode], hero, plan, Retain)
                require(not game.enter() and full.finish(game) == raw, "changed before resumption")
                ledger = Counter()
                game.restart(ledger)
                v = full.finish(game)
                require(v[full.METRICS.index("crossed")] + ledger["diedBefore"] <= 4, "absent participant")
                updated.append([name, mode, plan, [ledger[k] for k in checkpoint.FIELDS], v])
        rows.append([s, updated])
    (out / f"{i}.json").write_text(json.dumps(rows, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("choice_recheck", sys.argv[1:-1], int(sys.argv[-1]))
