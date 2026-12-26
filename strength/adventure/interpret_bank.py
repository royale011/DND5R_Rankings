"""Level 13 diagnostic only. Re-run the same fight when a failed request can use Tactical Mind."""

import gzip
import json
import sys
from pathlib import Path

from . import interpret_fight as fight
from . import timely_trials as trial
from .chain_catalog import require
from .station_trials import dispatch
from .validation import digest

ARM = "either"


class Mind(fight.Meeting):
    def check_request(self, test, uid):
        data = super().check_request(test, uid)
        p = self.party[self.owner]
        # Only a direct, understood check that has actually failed. A message
        # still in someone else's hands has not yet reached the target.
        if (
            not data[-1]
            and p.i < 4
            and p.level("Fighter") >= 2
            and p.stock["wind"]
            and self.contact(p, self.party[uid])
        ):
            n = self.roll("mind/" + str(uid), 10)
            before = p.stock["wind"]
            passed = max(test.floor, *data[1:3]) + test.modifier + n >= 15
            if passed:
                p.debit("wind")
            self.receipt.setdefault("mind", []).append([self.tick, p.i, uid, n, before, p.stock["wind"]])
            data[-1] = int(passed)
        return data


def candidate(row, crew):
    return any(
        kind == "request" and not data[-1] and crew[i].levels("Fighter") >= 2
        for _, _, i, kind, _, _, data in row[2]
    )


def one(case, jobs, options, panels, cost, *, strict=False):
    seed, order, trio = case
    hero = order.index(0)
    rng = trial.base.Stream(seed)
    crew = [rng.hand(options[trio[n - 1]], j) if n else None for j, n in enumerate(order)]
    forms = [""] * 4
    rows = []
    cache = {}
    for key, hands in jobs:
        identity = key[0]
        h = crew[hero] = rng.hand(hands, hero)
        extra = identity in trial.more.PACKAGES
        forms[hero] = trial.more.prepared(identity, h) if extra else trial.choose(identity, h)
        mark = trial.base.hand_group(h, cost, forms[hero]), extra
        for m, panel in sorted(panels.items()):
            if not strict and (mark, m) in cache:
                rows.append(cache[mark, m])
                continue
            cache[mark, m] = len(rows)
            args = tuple(crew), tuple(forms), hero, seed, m, panel, cost, ARM
            base = fight.attempt(*args, extra=extra)
            affected = candidate(base, crew)
            changed = None
            if affected or strict:
                updated = fight.attempt(*args, battle=Mind, extra=extra)
                require(updated[3:] == base[3:], "changed before signal")
                if affected:
                    changed = updated
                else:
                    require(updated == base, "unpriced resource")
            rows.append([base, changed])
    return seed, hero, rows


def expand(rows):
    for i, row in enumerate(rows):
        if type(row) == int:
            require(0 <= row < i and (i - row) % 2 == 0 and type(rows[row]) is list, "unknown reuse")
            yield rows[row]
        else:
            yield row


def part(args):
    *folders, health, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    inputs = trial.load(folders, health, "whole")
    results = []
    for c in sorted(trial.cases("whole"))[i::n]:
        s = c[0]
        row = one(c, *inputs)
        if s in trial.base.SAMPLE:
            require(list(expand(row[2])) == one(c, *inputs, strict=True)[2], "different unshared results")
        (out / f"{s}.json.gz").write_bytes(
            gzip.compress(json.dumps(row, separators=(",", ":")).encode(), compresslevel=2, mtime=0)
        )
        results.append([s, digest(row)])
        (out / f"{i}.json").write_text(json.dumps(results))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        part(sys.argv[2:])
    else:
        dispatch("interpret_bank", sys.argv[1:-1], int(sys.argv[-1]))
