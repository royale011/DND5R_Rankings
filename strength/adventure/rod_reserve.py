"""Held-out, paired tests of the spell-slot decision. No route may be chosen by its resulting score."""

import json
import sys
from dataclasses import replace
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from .chain_catalog import require
from .chapter_hands import load
from .chapter_replay import PRIMARY, PROFILES, jobs
from .ironrot_paths import build
from .landro_return import Stream, replay
from .validation import digest

SEEDS = (271403, 282629)
COUNT = 2048
NAMES = (
    "Ref",
    "Warlock/Exalted Assembly of the Feline Court/CthulhuTorchlight",
    "Warlock/Primordial Patron/XUA2026VillainousOptions2",
    "Wizard",
)
STATES = {
    "ready": {},
    "injured": {"health": 25},
    "intact": {"health": 100},
    "long": {"deep": True},
    "longTail": {"deep": True, "short_drop": True},
    "longExtra": {"deep": True, "ropes": (50, 50, 50)},
    "noAnchor": {"anchor": False},
}
METRICS = (
    "collected",
    "rodOut",
    "allOut",
    "down",
    "slots",
    "dispels",
    "feather",
    "ring",
    "lifeUses",
    "tailDrops",
)


def follow(task, geom, layout, batch, size=COUNT):
    (key, _, _, anchor), cards, npc, last = task
    paths = geom["100" if STATES[layout].get("deep") else "85"]
    setup = replace(
        PRIMARY,
        descent="feather",
        ring_window=True,
        reuse=True,
        **{k: v for k, v in STATES[layout].items() if k != "deep"},
    )
    reserve = replace(setup, reserve=True)
    sums = {k: 0 for k in METRICS}
    other = sums.copy()
    transition = [0] * 4
    for j in range(size):
        seed = batch * 10000 + j
        rng = Stream(seed)
        team = (rng.hand(cards, 0), *npc, rng.hand(last, 3))
        a = replay(team, paths, setup, seed)
        b = replay(team, paths, reserve, seed)
        for k in METRICS:
            sums[k] += a[k]
            other[k] += b[k]
        transition[a["allOut"] * 2 + b["allOut"]] += 1
    return {
        "key": key,
        "anchor": anchor,
        "setup": layout,
        "batch": batch,
        "n": size,
        "neither": transition[0],
        "saveOnly": transition[1],
        "directOnly": transition[2],
        "both": transition[3],
        **sums,
        **{"reserve_" + k: v for k, v in other.items()},
    }


def compute(root, body, casts, extra, out, n):
    require(1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external workspace")
    out.mkdir()
    tasks = [
        Job(
            str(i),
            (
                sys.executable,
                "-B",
                "-m",
                "strength.adventure.rod_reserve",
                "worker",
                str(root),
                str(body),
                str(casts),
                str(extra),
                str(out),
                str(i),
                str(n),
            ),
            timeout=1200,
        )
        for i in range(n)
    ]
    for r in run_jobs(tasks, n):
        require(r.exitcode == 0, str(r.stderr[-650:]))
    data = sorted(
        (v for i in range(n) for v in json.loads((out / f"{i}.json").read_bytes())),
        key=lambda v: (v["key"], v["anchor"], v["setup"], v["batch"]),
    )
    require(len(data) == len(NAMES) * 2 * len(STATES) * len(SEEDS), "incomplete follow-up")
    (out / "follow.json").write_text(json.dumps(data), encoding="utf8")
    print(len(data), digest(data))


if __name__ == "__main__":
    if sys.argv[1] == "worker":
        _, _, root, body, casts, extra, out, i, n = sys.argv
        data = load(*map(Path, (root, body, casts, extra)), PROFILES)
        paths, pick = build()
        todo = [(task, k, b) for task in jobs(data) if task[0][0] in NAMES for k in STATES for b in SEEDS]
        records = [follow(t, paths[pick["primary"]], k, b) for t, k, b in todo[int(i) :: int(n)]]
        (Path(out) / f"{i}.json").write_text(json.dumps(records), encoding="utf8")
    else:
        compute(*map(Path, sys.argv[1:6]), int(sys.argv[6]))
