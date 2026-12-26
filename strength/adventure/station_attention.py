"""If a visible cast draws attacks, how much is due to that cue rather than slot competition?"""

import json
import sys
from collections import Counter
from pathlib import Path

from .chain_catalog import require
from .militia_replay import draw, tape
from .station_cards import load
from .station_controls import lineup, methods
from .station_party import Yard
from .station_trials import SEEDS, SIGNATURE, SIZES, dispatch, jobs, setup

CUES = ("spell", "acted", "formation", "impact")
STRATEGIES = ("sight", "holdReaction", "waitOnce", "nearLimit", "step", "stepNeed", "forward")
SEATS = ("Ref", "Wizard", "Sorcerer", "Bard", "Warlock", "Cleric", "Paladin")


class Read(Yard):
    def __init__(self, *args, cue="spell", **kwargs):
        super().__init__(*args, **kwargs)
        require(cue in CUES, "unknown observation")
        self.cue = cue
        self.aimed = 0
        self.aimed_after_tell = 0
        self.swings = 0
        self.focus_casts = 0

    def target(self, k, limit, focus=None, spell=False):
        saved = self.sp.observed
        if self.cue == "impact":
            self.sp.observed = self.sp.consequences
        if self.cue == "formation":
            self.sp.observed = 0
        if self.cue == "acted":
            self.sp.observed |= self.act
        try:
            return super().target(k, limit, focus, spell)
        finally:
            self.sp.observed = saved

    def player(self, i):
        down = self.s.down()
        super().player(i)
        if down & ~self.s.down() & ~(1 << i):
            self.sp.consequences |= 1 << i

    def hit(self, k, i, key):
        if i == 0:
            self.aimed += 1
            self.aimed_after_tell += self.sp.observed & 1
            self.swings += not k
        return super().hit(k, i, key)

    def glabrezu(self, k):
        had = 0 in self.spell_targets
        super().glabrezu(k)
        self.focus_casts += not had and 0 in self.spell_targets


def sample(t, batch, frames):
    configs = methods()
    out = {cue + "/" + label: Counter() for cue in CUES for label in STRATEGIES}
    for j in range(SIZES["fresh"]):
        seed = batch * 10000 + j
        cards = lineup(draw(t, seed))
        for cue in CUES:
            base = None
            for label in STRATEGIES:
                opt = configs[label]
                game = Read(frames[opt.span], cards, tape(seed), opt, cue=cue)
                r = game.run()
                if label in ("sight", "nearLimit"):
                    base = r
                sums = out[cue + "/" + label]
                for k in (
                    "open",
                    "counter",
                    "counterHall",
                    "stoppedHall",
                    "prevented",
                    "tried",
                    "interrupted",
                    "lost",
                    "maintained",
                    "ownTurn",
                    "otherTurns",
                    "selfDown",
                    "othersDown",
                    "partyDown",
                    "uses",
                    "moved",
                    "veto",
                    "disengage",
                ):
                    sums[k] += r[k]
                sums["shotsAtHero"] += game.aimed
                sums["bladesAtHero"] += game.swings
                sums["stunAtHero"] += game.focus_casts
                mark = game.signals.get(0)
                sums["priorTell"] += bool(mark and mark[1])
                sums["firstFiend"] += bool(mark and mark[0] == 1)
                sums["aimedWithoutTell"] += bool(mark and not mark[1])
                sums["secondAfterTell"] += bool(mark and mark[0] == 2 and mark[1])
                sums["afterCasting"] += game.aimed_after_tell
                sums["helpedDoor"] += int(not r["open"] and base["open"])
                sums["hurtDoor"] += int(r["open"] and not base["open"])
                sums["heroOnlyHere"] += int(r["selfDown"] and not base["selfDown"])
                sums["heroOnlyBefore"] += int(base["selfDown"] and not r["selfDown"])
    return out


def work(args):
    *paths, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    data = load(*paths, SIGNATURE)
    frames, _ = setup()
    tasks = [
        (t, m, b) for t in jobs(data, "fresh") if t[0][0] in SEATS for m in frames for b in SEEDS["fresh"]
    ]
    rows = [(t[0], b, m, sample(t, b, frames[m])) for t, m, b in tasks[i::n]]
    (out / f"{i}.json").write_text(json.dumps(rows), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("station_attention", sys.argv[1:-1], int(sys.argv[-1]))
