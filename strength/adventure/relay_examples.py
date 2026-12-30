"""Recreate specific timing, custody and medication branches without assigning points."""

import json
import sys
from dataclasses import asdict
from pathlib import Path

from strength.storage import ROOT

from . import relay_trials as trial
from .chain_catalog import require
from .fort_trials import SIGNATURE, load
from .live_pilot import sha
from .relay_march import depart
from .validation import digest

PICKS = (
    (7627130015, "Cleric", "square", ("ordinary", "diamond")),
    (7627130021, "Monk", "square", ("ordinary", "direct", "asked")),
    (7627130041, "Cleric", "square", ("ordinary", "asked")),
    (7627130157, "Bard", "square", ("ordinary", "direct")),
    (7627130176, "Cleric", "square", ("ordinary", "diamond")),
    (7627130194, "Cleric", "square", ("ordinary", "asked", "assist")),
    (7627210109, "Ref", "alternating", ("asked", "both")),
    (7627210116, "Artificer", "alternating", ("ordinary", "asked", "diamond")),
)


def state(p):
    return {
        "index": p.i,
        "name": p.name,
        "hp": p.hp,
        "stable": p.life.stable,
        "dead": p.life.dead,
        "ready": p.awake,
        "slots": list(p.slots),
        "spellPayments": p.used,
        "strained": getattr(p, "ordeal", False),
        "pending": p.life.dying,
    }


def one(setup, name, mode, arm, choices, panel):
    seed, seats, trio = setup
    crew, hero = trial.teams.arrange(trio, name, choices, seed, seats)
    rule = trial.PLANS[arm]
    meeting = trial.STOCK[rule.supply] if rule.combat else None
    g = trial.checkpoint(crew, seed, mode, panel, meeting, True)
    before = [state(p) for p in g.party]
    r, q = trial.settle(g, rule, hero)
    stats, f = trial.transfer(r, q, crew, hero, seed, panel, rule, True)
    item = {
        "seed": seed,
        "seat": hero,
        "label": name,
        "mode": mode,
        "arm": arm,
        "start": [p.kit.apply().hand.cls for p in crew],
        "contact": before,
        "roadEnd": g.finished,
        "roadTime": g.tick,
        "fallen": {str(k): asdict(v) for k, v in g.fallen.items()},
        "after": [state(p) for p in q.party],
        "actions": q.actions,
        "stats": [stats[k] for k in trial.FIELDS],
    }
    if g.finished == "cleared":
        item["departure"] = asdict(depart(q, split=rule.split))
        item["clearance"] = asdict(g.last)
        item["resources"] = {
            "before": q.goods.before,
            "paid": q.goods.history,
            "end": [q.goods.bottles, q.goods.gems],
        }
    if f:
        item["commitment"] = asdict(f.committed)
        item["spent"] = f.goods.history
        item["stationEnd"] = f.finished
        item["outcomes"] = [state(p) for p in f.party]
        item["events"] = [
            v
            for v in f.log
            if v[2] in ("commit", "land", "covered", "reinforcements", "audience", "end-state")
        ]
    return item


def build(paths, source, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external inspection")
    schedule = {r[0]: r for r in trial.schedule("fresh")}
    data = json.loads((source / "sums.json").read_bytes())
    require(
        digest(data)
        == json.loads(Path(__file__).with_name("relay_sources.json").read_bytes())["runs"]["fresh"],
        "different cohort",
    )
    baseline = {s: rows for s, _, _, rows in data}
    options = trial.teams.choices(load(paths, SIGNATURE))
    maps, pick = trial.day.fields()
    result = []
    for seed, who, ruler, arms in PICKS:
        if ruler not in maps:
            continue
        for name in dict.fromkeys((who, "Ref")):
            for arm in arms:
                x = one(schedule[seed], name, ruler, arm, options, maps[ruler])
                raw = baseline[seed][ruler][trial.teams.OPTIONS.index(name)][
                    trial.SUBSETS["fresh"].index(arm)
                ]
                require(x["stats"] == raw, "scenario changed")
                x["stats"] = dict(zip(trial.FIELDS, raw, strict=True))
                result.append(x)
    bundle = {
        "program": sha(Path(__file__).read_bytes()),
        "primary": pick,
        "eligible": False,
        "examples": result,
    }
    out.write_text(json.dumps(bundle, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf8")


if __name__ == "__main__":
    build(list(map(Path, sys.argv[1:-2])), *map(Path, sys.argv[-2:]))
