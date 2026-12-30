"""Two unseen batches and a local check on the paid Life Domain recovery spell."""

import json
import sys
from pathlib import Path
from unittest.mock import patch

from . import sortie_care as care
from . import sortie_return as travel
from . import sortie_snapshot as snap
from . import sortie_trials as trials
from .chain_catalog import require
from .station_trials import dispatch
from .validation import digest

LIFE = "Cleric/Life Domain/XPHB"
ORDER = "Cleric/Order Domain/TCE"
THEURGY = "Wizard/Theurgy/Community Domain/HumblewoodCampaignSetting"
SUBJECTS = ("Ref", "Bard", "Cleric", "Wizard", "Sorcerer", LIFE, ORDER, THEURGY)
FRESH = (947213, 947227)
ORIGINAL = 7627130056
HEAL = care.heal
SPELLS = ("Heal", care.WORD, care.TOUCH, care.MASS, care.PRAYER)


def life_heal(home, p, party, source, cost, amount, log):
    if p.card.school != "Life" or p.level("Cleric") != 13 or source not in SPELLS:
        return HEAL(home, p, party, source, cost, amount, log)
    require(p.used and p.used[-1] == (source, cost) and p.spent and cost > 0, "no slot for Life Domain")
    # Disciple of Life benefits each target, Blessed Healer once per spell.
    other = any(t is not p and t.hp < t.life.maximum for t in party)
    HEAL(home, p, party, source, cost, amount + cost + 2, log)
    if other:
        HEAL(home, p, [p], "Blessed Healer", 0, cost + 2, log)


def schedule():
    t = snap.bank.trial.base.trials
    for b in FRESH:
        for i, trio in enumerate(t.cycle.sequence(b)):
            if not i % 24:
                arrangements = t.cycle.panels.cycle(t.teams.POSITIONS, b, f"second/{i}")
            yield b * 10000 + i, arrangements[i % 24], trio
    yield next(c for c in snap.bank.trial.cases("whole") if c[0] == ORIGINAL)


def repeat(case, inputs):
    jobs, options, panels, cost = inputs
    decks = {k[0]: v for k, v in jobs if k[0] in SUBJECTS}
    require(len(decks) == len(SUBJECTS), "absent comparison")
    seed, order, trio = case
    hero = order.index(0)
    random = snap.bank.trial.base.Stream(seed)
    crew = [random.hand(options[trio[k - 1]], i) if k else None for i, k in enumerate(order)]
    forms = [""] * 4
    rows = []
    for name in SUBJECTS:
        h = crew[hero] = random.hand(decks[name], hero)
        forms[hero] = snap.bank.trial.choose(name, h)
        for m, panel in sorted(panels.items()):
            args = tuple(crew), tuple(forms), hero, seed, m, panel, cost
            state = []

            def capture(g, state=state):
                # The same committed movement, cover, calls and initial treatment.
                state.append(g)
                return snap.LAND(g)

            with patch.object(snap.portal.Retreat, "landing", capture):
                record = snap.patrol_call.sight.replay(args, "opening")[0]
            stats = dict(zip(trials.bank.fight.FIELDS, record[0], strict=True))
            require(len(state) == stats["laterScroll"] + stats["laterSlot"], "uncharged trip")
            outcome = {}
            if state:
                split = snap.recover(args, "hold")
                require(
                    split.evacuated
                    and split.previous == record[0]
                    and digest(split.home.logbook) == digest(state[0].logbook),
                    "different departure",
                )
                outcome = trials.experiment(split)[-1]
                if name == LIFE and split.data["available"]:
                    with patch.object(care, "heal", life_heal):
                        for label in ("treat", "treatClear"):
                            g, v, met = travel.run(split, **trials.PLANS[label])
                            outcome[label + "Life"] = trials.tally(g, split, v, met)
            rows.append([name, m, record[0], outcome])
    return [seed, hero, trio, rows]


def work(args):
    *folders, health, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    inputs = snap.bank.trial.load(folders, health, "whole")
    rows = []
    for case in list(schedule())[i::n]:
        try:
            rows.append(repeat(case, inputs))
        except Exception as e:
            raise ValueError(case[0]) from e
    (out / f"{i}.json").write_text(json.dumps(rows, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("sortie_repeat", sys.argv[1:-1], int(sys.argv[-1]))
