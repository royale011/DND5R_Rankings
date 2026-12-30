"""Who gets the next request? Same actions and listeners, no hidden initiative."""

import json
import sys
from pathlib import Path

from . import interpret_fight as fight
from . import interpret_trials as prices
from .chain_catalog import require
from .station_trials import dispatch


class Preference(fight.Meeting):
    relay_first = False

    def appeal(self, p):
        if self.signal is None:
            return False
        available = [h.i for h in self.men if h.i not in self.tries and h.awake and self.channels(p, h)]
        deferred = {i for i in available if (i == 6) != self.relay_first}
        if len(deferred) == len(available):
            return super().appeal(p)
        # Filter this action's choices only. Do not alter who has actually
        # been asked when recording later turns.
        self.tries.update(deferred)
        try:
            return super().appeal(p)
        finally:
            self.tries.difference_update(deferred)


class LongFirst(Preference):
    relay_first = True


OPTIONS = {"directFirst": Preference, "relayFirst": LongFirst}


def replay(case, inputs, previous):
    s = case[0]
    require(previous[0] == s, "wrong opening")
    prior = {(n, m): r for n, m, r in previous[1]}
    results = []
    for n, m, args in prices.parties(case, inputs):
        if (n, m) not in prior:
            continue
        before = prior.pop((n, m))[list(fight.ARMS).index("either")]
        choices = [fight.attempt(*args, "either", battle=cls) for cls in OPTIONS.values()]
        require(
            all(v[3:] == before[3:] and list(v[1]["call"][:2]) == before[1]["call"][:2] for v in choices),
            "different approach",
        )
        results.append([n, m, choices])
    require(not prior, "missing listeners")
    return s, results


def part(args):
    *folders, health, source, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    inputs = prices.trial.load(folders, health, "old")
    rows = []
    for c in list(prices.fresh.schedule())[i::n]:
        rows.append(replay(c, inputs, json.loads((source / f"{c[0]}.done").read_bytes())))
    (out / f"{i}.json").write_text(json.dumps(rows, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        part(sys.argv[2:])
    else:
        dispatch("interpret_order", sys.argv[1:-1], int(sys.argv[-1]))
