"""Confirmation in two new batches. The visible friendly-fire check has no AI or recharge input."""

import json
import sys
from contextlib import nullcontext
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from . import lifeline_follow as log
from . import lifeline_play as play
from . import lifeline_sight as sight
from . import lifeline_trials as experiment
from .chain_catalog import require
from .station_trials import dispatch

SEEDS = (938347, 938359)
# tag, underlying action policy, use visible ally positions, protect the reaction
ARMS = (
    ("stand", "stand", False, False),
    ("last", "last", False, False),
    ("decline", "unanswered", True, False),
    ("noDealWait", "waitAlone", True, False),
    ("broad", "respond", False, False),
    ("loss", "harm", False, False),
    ("scene", "respond", True, False),
    ("defer", "wait", True, False),
    ("hold", "ready", True, False),
    ("offer", "prepay", True, False),
    ("protect", "prepay", True, True),
)
base = sight.hazards


def in_area(g, p, h, foes, order):
    original = base(g, p, h, foes, order)
    if not any(r.control for r in original):
        return original
    known = {u.i: u for u in foes}

    def evaluate(op):
        if not op.control:
            return op
        actor = known[op.foe]
        demonstrated = g.stops[p.i, op.foe]
        # A visible ally of the demonstrator, inside a distance at which
        # the witness actually saw paralysis. Do not read the printed
        # radius, the next recharge roll or the target selection function.
        if any(t is not actor and g.sight(p, t, 120) and g.sight(actor, t, demonstrated) for t in foes):
            g.book["conflictSeen"] += 1
            return replace(op, control=False)
        return op

    return tuple(evaluate(v) for v in original)


def schedule():
    t = experiment.trial.base.trials
    for b in SEEDS:
        for i, trio in enumerate(t.cycle.sequence(b)):
            if not i % 24:
                seats = t.cycle.panels.cycle(t.teams.POSITIONS, b, f"witness/{i}")
            yield b * 10000 + i, seats[i % 24], trio


def one(case, jobs, options, panels, cost):
    seed, seats, trio = case
    hero = seats.index(0)
    rng = experiment.trial.base.Stream(seed)
    crew = [rng.hand(options[trio[k - 1]], i) if k else None for i, k in enumerate(seats)]
    forms = [""] * 4
    rows = []
    check = seed % 10000 in (1, 136, 214)
    for key, hands in jobs:
        name = key[0]
        card = crew[hero] = rng.hand(hands, hero)
        forms[hero] = experiment.trial.choose(name, card)
        for mode, panel in sorted(panels.items()):
            values = {}
            notes = {}
            for tag, label, use_scene, reserve in ARMS:
                if not check and tag != "stand":
                    reuse = None
                    if not values["stand"][experiment.FIELDS.index("capable")]:
                        reuse = "stand"
                    elif tag in ("noDealWait", "defer"):
                        other = "decline" if tag == "noDealWait" else "scene"
                        if notes[other].get("choice") in (None, "together"):
                            reuse = other
                    elif (
                        tag == "hold"
                        and not values["scene"][experiment.FIELDS.index("before")]
                        or tag == "offer"
                        and not values["scene"][experiment.FIELDS.index("near")]
                    ):
                        reuse = "scene"
                    elif tag == "protect" and "prepare" not in notes["offer"]:
                        reuse = "offer"
                    if reuse:
                        values[tag], notes[tag] = values[reuse], notes[reuse]
                        continue
                with (
                    patch.object(sight, "hazards", in_area) if use_scene else nullcontext(),
                    patch.object(play, "Battle", log.SaveForExit if reserve else log.Observe),
                ):
                    book, note = play.play(tuple(crew), forms, hero, seed, mode, panel, cost, label)
                values[tag] = [book[c] for c in (*experiment.FIELDS, "conflictSeen")]
                notes[tag] = note
            require(
                play.shared(notes["scene"], notes["defer"])
                and play.shared(notes["decline"], notes["noDealWait"]),
                "unstable first choice",
            )
            require(
                notes["offer"].get("prepare") == notes["protect"].get("prepare"),
                "advanced knowledge of reaction",
            )
            rows.append([name, mode, list(values.values()), {k: v for k, v in notes.items() if v}])
    return seed, hero, rows


def work(args):
    *folders, health, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    inputs = experiment.trial.load(folders, health, "old")
    data = []
    for c in list(schedule())[i::n]:
        try:
            row = one(c, *inputs)
        except Exception as exc:
            raise ValueError(c) from exc
        data.append(row)
        (out / f"{c[0]}.done").write_text(json.dumps(row, separators=(",", ":")))
    (out / f"{i}.json").write_text(json.dumps(data, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("lifeline_fresh", sys.argv[1:-1], int(sys.argv[-1]))
