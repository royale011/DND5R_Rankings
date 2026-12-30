"""Predeclared fresh crews; the visible status of the party can justify an earlier retreat."""

import json
import sys
from pathlib import Path

from . import secure_cases as study
from . import secure_portal as move
from .chain_catalog import require
from .roles_loadout import uses
from .station_trials import dispatch

FRESH = (915211, 915229)
PLANS = (
    "stay",
    "both",
    "first",
    "hurt",
    "last",
    "keepBoth",
    "keepStay",
    "quiet",
    "quietFirst",
    "medical",
    "quietMedical",
    "keepMedical",
)
ALTS = {"medical": "first", "quietMedical": "quietFirst", "keepMedical": "first"}


def observed_help(game, p, q):
    # Is a local alternative known? This does not grant the ally a turn,
    # guarantee the spell can be cast later, or award health for a plan.
    if not p.awake or not game.sight(p, q, 60):
        return False
    close = game.sight(p, q, 5)
    if close and (p.stock["lay"] or (uses(p, "Mercy") and p.stock["focus"])):
        return True
    if p.rage or p.silenced:
        return False
    if p.aid.heal is not None and p.stock["slotless"]:
        return True
    # Reserve members cannot spend the held seventh slot on healing.
    slots = p.slots[:6] if isinstance(p, study.Reserve) and move.TELEPORT in p.available else p.slots
    if not any(slots):
        return False
    return (
        p.aid.heal is not None
        and "Healing Word" in p.available
        or close
        and "Cure Wounds" in p.available
        or "Heal" in p.available
        and any(slots[5:])
        or p.aid.mass is not None
        and "Mass Healing Word" in p.available
        and any(slots[2:])
    )


def watch(game, p, crew):
    # With two visibly fallen companions, gather now. With only one,
    # also require a bloodied standing ally and no known local pickup.
    if not all(game.sight_at(p.pos, 1, t.pos, 1, 120) and t.vanish is None for t in crew):
        return False
    down = [q for q in crew if not q.hp]
    if len(down) >= 2:
        return True
    if len(down) != 1 or not any(0 < q.hp * 2 <= q.life.maximum for q in crew):
        return False
    return not any(observed_help(game, h, down[0]) for h in crew)


class Medical(move.Retreat):
    def proposal(self, p):
        if not self.option(p):
            return None
        crew = [q for q in self.party[:4] if q.active]
        if not watch(self, p, crew):
            return None
        return super().proposal(p)


def transfer(game, crew, hero, seed, panel, departure, method):
    if method in ALTS:
        return move.run(game, crew, hero, seed, panel, departure, ALTS[method], behaviour=Medical)
    return move.run(game, crew, hero, seed, panel, departure, method)


def cases():
    t = study.base.trials
    for b in FRESH:
        for j, trio in enumerate(t.cycle.sequence(b)):
            if j % 24 == 0:
                orders = t.cycle.panels.cycle(t.teams.POSITIONS, b, f"local/{j}")
            yield b * 10000 + j, orders[j % 24], trio


def work(args):
    *folders, health, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    base = study.base
    cards = base.trials.load(folders, base.trials.SIGNATURE)
    choices = base.trials.teams.choices(cards)
    cost = base.profile.catalogue(health, cards)
    panels, _ = base.trials.day.fields()
    jobs = {k[0]: v for k, v in base.pick(cards, "compare") if k[0] in study.CANDIDATES}
    require(not set(FRESH) & set(base.HOLD), "repeated seeds")
    rows = [study.one(c, jobs, choices, cost, panels, PLANS, transfer=transfer) for c in list(cases())[i::n]]
    (out / f"{i}.json").write_text(json.dumps(rows, separators=(",", ":")), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("secure_hold", sys.argv[1:-1], int(sys.argv[-1]))
