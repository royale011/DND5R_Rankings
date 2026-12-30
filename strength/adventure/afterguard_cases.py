"""Join both signed sources before selecting a single case for replay."""

import json
import sys
from collections import defaultdict
from pathlib import Path

from strength.storage import ROOT

from . import sortie_report as parent
from . import sortie_snapshot as source
from .chain_catalog import require
from .validation import digest

trial = source.bank.trial


def select(paths, health, earlier, later, dest):
    require(
        not dest.exists()
        and all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (earlier, later, dest)),
        "external files only",
    )
    jobs, *_ = trial.load(paths, health, "whole")
    previous = json.loads((earlier / "sums.json").read_bytes())
    require(digest(previous) == parent.patrol_review.public()["roster"], "prior fort")
    resumed = json.loads((later / "sums.json").read_bytes())
    require(digest(resumed) == parent.public()["full"]["raw"], "prior continuation")
    covered = defaultdict(list)
    other = {}
    slot = source.bank.fight.FIELDS.index("joined")
    for s, entries in previous:
        for i, m, _, _, cases in entries:
            before = cases[2]
            key = jobs[i][0]
            if before[slot]:
                covered[s].append([i, m, None, before])
            else:
                require((s, key, m) not in other, "repeated eligibility")
                other[s, key, m] = i, before
    for seed, k, mode, plan, data in resumed:
        j, initial = other.pop((seed, tuple(k), mode))
        require(plan == "hold" and data[1] == initial, "prior receipt")
        branch = data[-1].get("wait", {})
        if branch.get("stop") == "cleared":
            covered[seed].append([j, mode, data, initial])
        else:
            require(not branch.get("woke") and not branch.get("met"), "unstudied wait")
            if data[2]["stop"] == "cleared":
                covered[seed].append([j, mode, None, initial])
    require(not other and len(previous) == 572, "incomplete")
    dest.mkdir()
    for s, v in covered.items():
        (dest / f"{s}.json").write_text(json.dumps(v, separators=(",", ":")))
    print(len(covered), sum(map(len, covered.values())), digest(dict(covered)))


def available(files, folder, i=0, n=1):
    *paths, health = files
    jobs, options, panels, cost = trial.load(paths, health, "whole")
    eligible = [row for row in sorted(trial.cases("whole")) if (folder / f"{row[0]}.json").is_file()]
    for seed, order, trio in eligible:
        cases = json.loads((folder / f"{seed}.json").read_bytes())[i::n]
        hero = order.index(0)
        dice = trial.base.Stream(seed)
        crew = [dice.hand(options[trio[k - 1]], j) if k else None for j, k in enumerate(order)]
        forms = [""] * 4
        for j, m, record, first in cases:
            key, deck = jobs[j]
            name = key[0]
            h = crew[hero] = dice.hand(deck, hero)
            forms[hero] = (
                trial.more.prepared(name, h) if name in trial.more.PACKAGES else trial.choose(name, h)
            )
            args = tuple(crew), tuple(forms), hero, seed, m, panels[m], cost
            yield (seed, name, m), key, args, (record, first)


if __name__ == "__main__":
    *paths, health, earlier, later, dest = map(Path, sys.argv[1:])
    select(paths, health, earlier, later, dest)
