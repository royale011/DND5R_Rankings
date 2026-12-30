"""One saved decision, three orders and their paired reserves. No game data or scores are copied."""

import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import watch_day as day
from . import watch_teams as teams
from .chain_catalog import require
from .fort_trials import SIGNATURE, load
from .live_pilot import sha
from .watch_cover import Cover
from .watch_pursuit import Pursuit
from .watch_support import FIELDS, trial
from .watch_trail import Ambush

CASES = ((4089370239, "Cleric"), (4089370220, "Druid"), (4089370155, "Monk"))


def observe(paths, seed, name):
    options, mode, panel = paths
    _, order, g = next(x for x in day.schedule(seed // 10000) if x[0] == seed)
    crew, hero = teams.arrange(g["all"], name, options, seed, order)
    scene = Ambush(crew, seed, mode, panel, trace=True)
    scene.play()
    road, walk = day.junction(scene, hero)
    r = {
        "seed": seed,
        "mode": mode,
        "name": name,
        "seat": hero,
        "participants": [h.name for h in scene.team],
        "road": {k: road[k] for k in day.EVENTS},
        "hp": [h.hp for h in scene.party],
        "slots": [h.slots for h in scene.team],
        "walk": walk,
    }
    if not road["continued"]:
        return r
    r["care"] = {}
    for arm in ("raw", "treat", "prayer", "fresh"):
        v, f = day.advance(scene, crew, hero, seed, mode, panel, walk, arm, True)
        r["care"][arm] = dict(zip(day.AT_STATION, v, strict=True))
    r["orders"] = {}
    for tag, arm, actor in (
        ("alone", "closed", Pursuit),
        ("screen", "escort", Cover),
        ("assist", "escort", Pursuit),
    ):
        row, f = trial(scene, crew, hero, mode, panel, seed, walk, arm, trace=True, controller=actor)
        values = dict(zip(FIELDS if actor == Pursuit else (*FIELDS, "departed"), row, strict=True))
        r["orders"][tag] = {
            "values": values,
            "health": [q.hp for q in f.party],
            "ammunition": [q.stock.get("ammo") for q in f.escorts],
            "stop": f.finished,
            "events": [
                e
                for e in f.log
                if e[2]
                in (
                    "commit",
                    "covered",
                    "land",
                    "reinforcements",
                    "audience",
                    "end-state",
                    "exit-blocked",
                    "stable-awake",
                )
            ],
        }
    require(all(q["values"]["joined"] for q in r["orders"].values()), "missed witness")
    return r


def run(paths, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "use external directory")
    cards = load(paths, SIGNATURE)
    maps, pick = day.fields()
    mode = pick["primary"]
    data = (teams.choices(cards), mode, maps[mode])
    receipt = {
        "program": sha(Path(__file__).read_bytes()),
        "rating": False,
        "pairs": [[observe(data, seed, k) for k in (who, "Ref")] for seed, who in CASES],
    }
    out.write_text(json.dumps(receipt, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    run(list(map(Path, sys.argv[1:-1])), Path(sys.argv[-1]))
