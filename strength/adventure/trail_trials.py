"""Matched opening and holdout samples. Each scenario has its own combat state."""

import json
import sys
from collections import Counter
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from .chain_catalog import require
from .militia_replay import draw, tape, tasks
from .trail_cards import load
from .trail_grid import build
from .trail_round import Field, Round, assemble, scenario
from .validation import digest

SIGNATURE = "1938c7c75af7950fc1dc9d3569e48a77ac5fc1e1cfd2d7e40068093a06704eb2"
STARTS = {"all": 128, "fresh": 4096}
SEEDS = {"all": (713233, 713291), "fresh": (731207, 731219)}
NAMES = (
    "Ref",
    "Cleric",
    "Druid",
    "Bard",
    "Paladin",
    "Fighter",
    "Artificer",
    "Ranger",
    "Rogue",
    "Barbarian",
    "Wizard",
    "Warlock",
    "Sorcerer",
    "Monk",
)
CONFIRM = (
    "open",
    "quiet",
    "knownDead",
    "quietSaves",
    "quietNoAid",
    "guide",
    "guideSaves",
    "risk",
    "riskSaves",
    "tie",
    "troopFirst",
)


def conditions(name):
    require(name in SEEDS, "unknown study")
    return {k: v for k, v in scenario().items() if name == "all" or k in CONFIRM}


def fields():
    boards, views, choice = build()
    return {k: Field(b, views[k]) for k, b in boards.items() if k not in choice["quarantined"]}, choice


def group(data, name):
    return [t for t in tasks(data) if name == "all" or t[0][0] in NAMES]


def sample(task, worlds, name, batch, size=None):
    n = STARTS[name] if size is None else size
    require(batch in SEEDS[name] and 0 < n <= STARTS[name], "unregistered sample")
    arms = conditions(name)
    records = {grid + "/" + tag: Counter() for grid in worlds for tag in arms}
    for j in range(n):
        seed = batch * 10000 + j
        kit = assemble(draw(task, seed))
        dice = tape(seed)
        for grid, field in worlds.items():
            result = {}
            for tag, case in arms.items():
                game = Round(field, kit, dice, case)
                r = game.play()
                result[tag] = r
                out = records[grid + "/" + tag]
                out.update(r)
                if tag == "open":
                    require(not r["falls"] and r["prompt"] == 1 and r["redirect"] == 1, "unseen advance")
                if tag == "quiet":
                    require(
                        r["prompt"] == 1 and not r["noPartyTurn"] and r["beforeZero"] == r["falls"],
                        "rewound charge",
                    )
                if tag in ("quiet", "quietSaves"):
                    start = result["open"]
                    out["frontBoth"] += int(r["crewAndMilitia"] and start["crewAndMilitia"])
                    out["frontOnly"] += int(not r["crewAndMilitia"] and start["crewAndMilitia"])
                    out["lateOnly"] += int(r["crewAndMilitia"] and not start["crewAndMilitia"])
                    out["neither"] += int(not r["crewAndMilitia"] and not start["crewAndMilitia"])
            a, b = result["quietSaves"], result["quietNoAid"]
            stat = records[grid + "/quietSaves"]
            for key in ("allUp", "up", "active", "soldierTurns", "crewAndMilitia"):
                stat[key + "Gain"] += int(a[key] > b[key])
                stat[key + "Loss"] += int(a[key] < b[key])
            require(
                not result["quietSaves"]["lost"] and result["quiet"]["lost"] == result["quiet"]["falls"],
                "inconsistent initial harm",
            )
    return task[0], batch, records


def worker(args):
    name = args[0]
    *paths, out = map(Path, args[1:8])
    i, n = map(int, args[8:])
    roster = load(*paths, SIGNATURE)
    scenes, _ = fields()
    jobs = [(t, b) for t in group(roster, name) for b in SEEDS[name]]
    results = [sample(t, scenes, name, b) for t, b in jobs[i::n]]
    (out / f"{i}.json").write_text(json.dumps(results), encoding="utf8")


def execute(name, files, n):
    out = Path(files[-1])
    require(
        name in SEEDS and not out.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16,
        "external workspace",
    )
    out.mkdir()
    jobs = [
        Job(
            str(i),
            (
                sys.executable,
                "-B",
                "-m",
                "strength.adventure.trail_trials",
                "part",
                name,
                *files,
                str(i),
                str(n),
            ),
            timeout=3000,
        )
        for i in range(n)
    ]
    for r in run_jobs(jobs, n):
        require(r.exitcode == 0, str(r.stderr[-1300:]))
        print(r.key, "ok", flush=True)
    total = sorted(z for i in range(n) for z in json.loads((out / f"{i}.json").read_bytes()))
    require(len(total) == (1096 if name == "all" else len(NAMES) * 2) * len(SEEDS[name]), "dropped task")
    (out / "sums.json").write_text(json.dumps(total, separators=(",", ":")), encoding="utf8")
    print(name, digest(total))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        worker(sys.argv[2:])
    else:
        execute(sys.argv[1], sys.argv[2:9], int(sys.argv[9]))
