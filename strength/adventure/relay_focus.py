"""Exploratory diagnosis of a selected opening. It carries no extra ranking weight."""

import json
import sys
from pathlib import Path

from . import relay_trials as trials
from .abveku import Dice
from .chain_catalog import require
from .fort_trials import SIGNATURE, load
from .relay_march import depart
from .relay_rescue import Rescue
from .relay_station import Station, resume
from .station_trials import dispatch

CHOSEN = 7627210048
BATCHES = (482047, 482069)
COUNT = 192
ARMS = ("same", "trail", "initiative", "fort", "fights", "new")
METRICS = (
    "trail",
    "allWalk",
    "continued",
    "four",
    "court",
    "roof",
    "joined",
    "heroDied",
    "fighterDead",
    "prayer",
    "partialJoined",
    "window",
    "atRisk",
    "handed",
    "reach",
)


class Contest(Station):
    def advantage(self, key, *args, **kwargs):
        if not self.replace_initiative or not key.startswith("init/"):
            return super().advantage(key, *args, **kwargs)
        old = self.dice
        try:
            self.dice = Dice(self.redirect)
            return super().advantage(key, *args, **kwargs)
        finally:
            self.dice = old

    def play(self):
        if self.replace_battle:
            self.dice = Dice(self.redirect)
        return super().play()


def inspect(crew, idx, mode, panel, arm, draw):
    require(arm in ARMS, "unknown contrast")
    seed = draw if arm == "new" else CHOSEN
    g = Rescue(crew, seed, mode, panel)
    if arm in ("trail", "fights"):
        g.dice = Dice(draw)
    g.play()
    r, branch = trials.settle(g, trials.BASE, idx)
    if r["trail"]:
        move = depart(branch)
        if move.ready:

            def setup(*args, **kwargs):
                f = Contest(*args, **kwargs)
                f.replace_battle = arm in ("fort", "fights")
                f.replace_initiative = arm == "initiative"
                f.redirect = draw
                return f

            extra, field = resume(branch, crew, idx, seed, panel, move, controller=setup)
            r.update(extra)
            r["partialJoined"] = r["partial"] * r["joined"]
            r["handed"] = r["joined"]
            if arm != "new":
                require(field.route_card.seen == 100, "different bend")
        else:
            r["fighterDead"] = r["heroDied"]
    else:
        r["fighterDead"] = r["heroDied"]
    return r


def sample(s, j, order, trio, options, maps):
    data = {}
    for who in trials.teams.OPTIONS:
        for mode, panel in maps.items():
            for arm in ARMS:
                if arm == "same" and j:
                    continue
                team, idx = trials.teams.arrange(trio, who, options, s if arm == "new" else CHOSEN, order)
                r = inspect(team, idx, mode, panel, arm, s)
                data.setdefault(mode + "/" + arm, []).append([r[x] for x in METRICS])
    return s, data


def work(args):
    *paths, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    cards = load(paths, SIGNATURE)
    options = trials.teams.choices(cards)
    maps, _ = trials.day.fields()
    _, order, trio = next(row for row in trials.schedule("fresh") if row[0] == CHOSEN)
    jobs = [(b * 10000 + j, j) for b in BATCHES for j in range(COUNT)]
    results = [sample(s, j, order, trio, options, maps) for s, j in jobs[i::n]]
    (out / f"{i}.json").write_text(json.dumps(results), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("relay_focus", sys.argv[1:-1], int(sys.argv[-1]))
