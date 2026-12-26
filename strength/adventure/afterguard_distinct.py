"""Replay every potentially shared hand under its own identity and compare to the indexed run."""

import json
import sys
from pathlib import Path
from unittest.mock import patch

from strength.storage import ROOT

from . import afterguard_combat as combat
from .chain_catalog import require
from .station_trials import dispatch
from .validation import digest


def select(files, root, out):
    require(
        not out.exists()
        and not out.resolve().is_relative_to(ROOT)
        and not root.resolve().is_relative_to(ROOT),
        "external directory",
    )
    trial = combat.trial
    jobs, _, _, cost = trial.load(files[:-1], files[-1], "whole")
    book = json.loads((root / "sums.json").read_bytes())
    require(digest(book) == combat.cases.parent.patrol_review.public()["roster"], "wrong hands")
    out.mkdir()
    n = 0
    for (seed, seats, _), (s, entries) in zip(sorted(trial.cases("whole")), book, strict=True):
        require(s == seed, "wrong seed")
        if seed in trial.base.SAMPLE:
            continue
        hero = seats.index(0)
        rng = trial.base.Stream(s)
        seen = set()
        duplicate = []
        for j, m, _, _, outcomes in entries:
            key, deck = jobs[j]
            name = key[0]
            h = rng.hand(deck, hero)
            extra = name in trial.more.PACKAGES
            form = trial.more.prepared(name, h) if extra else trial.choose(name, h)
            marker = trial.base.hand_group(h, cost, form), extra, m
            if marker in seen:
                duplicate.append([j, m, outcomes[2]])
            seen.add(marker)
        if duplicate:
            (out / f"{seed}.json").write_text(json.dumps(duplicate, separators=(",", ":")))
            n += len(duplicate)
    return n


def compare(merged, distinct):
    full = {
        (s, j, m): (changed, r)
        for s, j, m, _, _, _, _, _, _, changed, r in json.loads((merged / "sums.json").read_bytes())
    }
    raw = json.loads((distinct / "sums.json").read_bytes())
    for s, j, m, changed, r in raw:
        require((changed, r) == full.pop((s, j, m)), f"identity affects result at {s} {j} {m}")
    return len(raw), digest(raw)


if __name__ == "__main__":
    if sys.argv[1] == "part":
        with patch.object(combat.trial.base, "SAMPLE", {s for s, _, _ in combat.trial.cases("whole")}):
            combat.part(sys.argv[2:])
    else:
        *files, root, merged, work = map(Path, sys.argv[1:-1])
        todo = work / "aliases"
        out = work / "distinct"
        n = select(files, root, todo)
        print("check", n, flush=True)
        dispatch("afterguard_distinct", [*map(str, files), str(todo), str(out)], int(sys.argv[-1]))
        require(compare(merged, out)[0] == n, "lost replays")
