"""Separate a signal to close ranks from a subsequent decision to leave together."""

import json
import sys
from pathlib import Path

from . import relief_patrol as trial
from . import relief_road as road
from .chain_catalog import require
from .station_trials import dispatch


class Regroup(trial.Call):
    def gather(self, p):
        # Same signal at exactly the same decision. After the call,
        # none of the characters will attempt to trigger the scroll on
        # the road. An already assembled party follows the prior agreement.
        if self.signal is None:
            return super().gather(p)


def single(cls, crew, forms, seed, hero, m, panel, cost):
    game = trial.install(cls, tuple(crew), forms, seed, m, panel, cost, "together")
    try:
        game.play()
    except road.source.Travelled:
        require(game.signal is None, "withdrawal after rally")
        z = game.home()
        return [z[k] for k in (*road.FIELDS, *trial.EXTRA)]
    return trial.finish_road(game, tuple(crew), seed, hero, panel)[0]


def compare(case, base, jobs, options, panels, cost):
    seed, seats, trio = case
    require(seed == base[0], "unmatched cue")
    hero = seats.index(0)
    rng = road.trials.base.Stream(seed)
    crew = [rng.hand(options[trio[k - 1]], i) if k else None for i, k in enumerate(seats)]
    forms = [""] * 4
    rows = []
    signal = len(road.FIELDS)
    for key, hands in jobs:
        name = key[0]
        card = crew[hero] = rng.hand(hands, hero)
        forms[hero] = road.trials.choose(name, card)
        for who, m, _, original, _ in base[1]:
            if who != name:
                continue
            called = original[signal]
            if not called and seed % 10000 not in (0, 121, 228):
                continue
            counterfactual = single(Regroup, crew, forms, seed, hero, m, panels[m], cost)
            require(counterfactual[signal] == called, "moved signal")
            if not called:
                require(counterfactual == original, "changed without contact")
            else:
                if not original[road.FIELDS.index("roadTrip")] and not original[road.FIELDS.index("walk")]:
                    require(
                        counterfactual[:20] == original[:20] and counterfactual[22:] == original[22:],
                        "anticipatory switch",
                    )
                rows.append([name, m, counterfactual])
    return seed, rows


def work(args):
    *folders, health, records, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    inputs = road.trials.load(folders, health, "old")
    cases = sorted(road.trials.cases("old") + road.trials.cases("new"))
    batch = []
    for c in cases[i::n]:
        prior = json.loads((records / f"{c[0]}.done").read_bytes())
        batch.append(compare(c, prior, *inputs))
    (out / f"{i}.json").write_text(json.dumps(batch, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("relief_muster", sys.argv[1:-1], int(sys.argv[-1]))
