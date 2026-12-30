"""Paired candidate screens. The full day remains unscored."""

import json
import sys
from collections import Counter
from dataclasses import replace
from pathlib import Path

from . import fort_map
from .chain_catalog import require
from .fort_cards import load
from .fort_encounter import Encounter
from .fort_units import Control, party
from .landro_return import Stream
from .militia_replay import tasks
from .station_pressure import templates
from .station_trials import dispatch
from .trail_trials import NAMES

SIGNATURE = "f49a6b809a21fe848131f3cf2e512c7cd2e03a79f544246a2f27b30947a09903"
SEEDS = {"screen": (811337, 811367), "verify": (123547, 123553), "roster": (538049, 538079)}
COUNT = {"screen": 64, "verify": 128, "roster": 128}
CORE = tuple(NAMES)
TEAMS = {
    "Ref": None,
    "Bard": None,
    "adventurers": ("Fighter", "Cleric", "Wizard"),
    "mobile": ("Paladin", "Monk", "Bard"),
}
STANDARD = Control()
OPTIONS = {
    "standard": STANDARD,
    "prepared": replace(STANDARD, prepared=True),
    "front": replace(STANDARD, approach="front"),
    "west": replace(STANDARD, approach="west"),
    "distance": replace(STANDARD, march=9),
    "long": replace(STANDARD, march=18),
    "longPrepared": replace(STANDARD, march=18, prepared=True),
    "empty": replace(STANDARD, reserve_stuns=0),
    "one": replace(STANDARD, reserve_stuns=1),
    "alert": replace(STANDARD, prepared=True, ambush=True),
    "divide": replace(STANDARD, goal="divide"),
    "yard": replace(STANDARD, goal="court"),
    "cast": replace(STANDARD, threat="cast"),
    "effect": replace(STANDARD, threat="effect"),
    "formation": replace(STANDARD, threat="formation"),
    "hall": replace(STANDARD, reaction="hall"),
    "always": replace(STANDARD, reaction="always"),
    "late": replace(STANDARD, clock="late"),
    "noMove": replace(STANDARD, move_stunned=False),
    "threshold": replace(STANDARD, march=17),
    "stairs": replace(STANDARD, roof="stairs"),
    "uninformed": replace(STANDARD, sight="unknown"),
}


def choices(name):
    if name == "screen":
        return ("standard",)
    if name == "verify":
        return tuple(OPTIONS)
    require(name == "roster", "wrong panel")
    return (
        "standard",
        "prepared",
        "distance",
        "long",
        "longPrepared",
        "empty",
        "alert",
        "divide",
        "yard",
        "stairs",
        "threshold",
        "late",
    )


def roster(data, name):
    all_ = list(tasks(data))
    anchors = {t[0][0]: t[1] for t in all_ if t[0][0] in CORE and t[0][-1] == "Ref"}
    for t in all_:
        if name == "screen" or t[0][0] in CORE:
            yield t[0], t, None
            if name == "roster" and t[0][-1] == "Ref":
                for label, others in TEAMS.items():
                    if others:
                        yield (*t[0][:3], label), t, tuple(anchors[x] for x in others)


def participants(job, seed):
    _, task, others = job
    if not others:
        return party(task, seed)
    s = Stream(seed)
    return tuple(s.hand(options, i) for i, options in enumerate((task[1], *others)))


def fields():
    panels, pick = templates()
    _, board = fort_map.verify()
    quarantine = {**pick["quarantined"], **board["quarantined"]}
    require("alternating" not in quarantine, "invalid comparison")
    return {m: x for m, x in panels.items() if m not in quarantine}, {
        "primary": "alternating" if quarantine else "square",
        "quarantined": quarantine,
    }


STOPS = ("cleared", "incapacitated", "dead", "lost-commander", "window", "deadline")


def batch(job, fields, name, batch_id):
    tags = choices(name)
    totals = {
        m + "/" + tag: Counter(dict.fromkeys(("stop-" + x for x in STOPS), 0)) for m in fields for tag in tags
    }
    examples = {}
    for j in range(COUNT[name]):
        seed = batch_id * 10000 + j
        team = participants(job, seed)
        for mode, table in fields.items():
            base = None
            for tag in tags:
                game = Encounter(team, seed, mode, table, OPTIONS[tag])
                try:
                    r = game.play()
                except Exception as e:
                    raise ValueError((job[0], mode, tag, seed, game.tick, game.owner)) from e
                label = mode + "/" + tag
                stat = totals[label]
                stat["stop-" + r.pop("stop")] += 1
                if base is None:
                    base = r
                for q in ("court", "roof", "allied", "clear", "norDead", "allUp"):
                    stat[q + "More"] += r[q] > base[q]
                    stat[q + "Less"] += r[q] < base[q]
                if r["allied"] or r["roof"] or r["court"]:
                    for code in ("court", "roof", "allied"):
                        if r[code]:
                            examples.setdefault(label + "/" + code, seed)
                stat.update(r)
    for counts in totals.values():
        require(
            sum(counts["stop-" + label] for label in STOPS) == COUNT[name], "each seed must stop exactly once"
        )
        require(
            counts["dead"] == counts["ownDeath"] + counts["othersDeath"]
            and counts["dead"] + counts["standing"] + counts["livingZero"] == 4 * COUNT[name],
            "unreconciled personnel",
        )
    return job[0], batch_id, totals, examples


def work(args):
    name = args[0]
    *inputs, out = map(Path, args[1:-2])
    i, n = map(int, args[-2:])
    cards = load(inputs, SIGNATURE)
    frame, _ = fields()
    jobs = [(t, b) for t in roster(cards, name) for b in SEEDS[name]]
    rows = [batch(t, frame, name, b) for t, b in jobs[i::n]]
    (out / f"{i}.json").write_text(json.dumps(rows), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("fort_trials", sys.argv[1:-1], int(sys.argv[-1]))
