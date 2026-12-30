"""Conditional alliance threshold, never a claim to have survived the later battles."""

import json
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from .chain_catalog import require
from .militia_replay import draw, tape
from .pyarados import COURT, MILITIA, NOR, TRAIL, Aftermath
from .trail_after import follow
from .trail_cards import load
from .trail_paths import prepare
from .trail_reach import play as approach
from .trail_round import Field, Round, assemble
from .trail_trials import SEEDS, SIGNATURE, STARTS, conditions, group
from .validation import digest

CASES = ("open", "quiet", "quietSaves", "quietNoAid", "guide", "guideSaves", "risk", "riskSaves", "mobile")


@lru_cache(None)
def threshold(dead, stable, extra=False, walking=False):
    require(not dead & stable and 0 <= dead <= 7 and 0 <= stable <= 7, "wrong outcome")
    present = {NOR}
    if extra:
        present.add(COURT[0])
    present.update(x for j, x in enumerate(TRAIL) if not (dead | (stable if walking else 0)) >> j & 1)
    # Every other militia member is absent in this conditional comparison.
    # If the stable people might still be alive they remain unknown.
    unknown = {x for j, x in enumerate(TRAIL) if walking and stable >> j & 1}
    final = Aftermath(frozenset(present), MILITIA - present - unknown, frozenset(), None, True, False, False)
    return final.settle()["state"]


def sample(t, world, paths, b):
    arms = conditions("fresh")
    totals = {k: Counter() for k in CASES}
    for i in range(STARTS["fresh"]):
        seed = b * 10000 + i
        kit = assemble(draw(t, seed))
        dice = tape(seed)
        seen = {}
        for label in CASES:
            g = Round(world, kit, dice, arms[label if label != "mobile" else "quietSaves"])
            if label == "mobile":
                approach(g, paths)
                r = g.result()
            else:
                r = g.play()
            dead, stable = follow(g, True, roster=True)
            direct, _ = follow(g, False, roster=True)
            paired = threshold(dead, stable)
            only = threshold(dead, stable, walking=True)
            require(threshold(dead, stable, extra=True) == "allied", "other survivor ignored")
            row = totals[label]
            row["firstAllUp"] += r["allUp"]
            row["partyDown"] += r["partyDown"]
            row["deaths"] += dead.bit_count()
            row["stable"] += stable.bit_count()
            row["awake"] += 3 - (dead | stable).bit_count()
            row["allAwake"] += not (dead | stable)
            row["allAlive"] += not dead
            row["noneAlone"] += direct == 7
            row["noneAlive"] += paired == "refused"
            row["atLeastOne"] += paired == "allied"
            row["canWalk"] += only == "allied"
            row["onlyStable"] += only == "pending"
            row["survivorMask" + str(7 ^ dead)] += 1
            seen[label] = paired == "allied"
        for label in CASES:
            totals[label]["gain"] += seen[label] and not seen["quiet"]
            totals[label]["loss"] += seen["quiet"] and not seen[label]
    return t[0], b, totals


def worker(args):
    *paths, out = map(Path, args[:7])
    i, n = map(int, args[7:])
    roster = load(*paths, SIGNATURE)
    boards, frames, plans, choice = prepare()
    worlds = {k: Field(b, frames[k]) for k, b in boards.items() if k not in choice["quarantined"]}
    jobs = [(t, b) for t in group(roster, "fresh") for b in SEEDS["fresh"]]
    rows = []
    for t, b in jobs[i::n]:
        data = {}
        for m, w in worlds.items():
            _, _, counts = sample(t, w, plans[m], b)
            data.update({m + "/" + label: r for label, r in counts.items()})
        rows.append((t[0], b, data))
    (out / f"{i}.json").write_text(json.dumps(rows), encoding="utf8")


def execute(files, n):
    out = Path(files[-1])
    require(not out.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16, "external workspace")
    out.mkdir()
    jobs = [
        Job(
            str(i),
            (sys.executable, "-B", "-m", "strength.adventure.trail_handoff", "part", *files, str(i), str(n)),
            timeout=1700,
        )
        for i in range(n)
    ]
    for r in run_jobs(jobs, n):
        require(r.exitcode == 0, str(r.stderr[-900:]))
    total = sorted(z for i in range(n) for z in json.loads((out / f"{i}.json").read_bytes()))
    (out / "sums.json").write_text(json.dumps(total, separators=(",", ":")), encoding="utf8")
    print(digest(total))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        worker(sys.argv[2:])
    else:
        execute(sys.argv[1:8], int(sys.argv[8]))
