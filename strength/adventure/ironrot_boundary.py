"""Replay every observed handoff case where the party had the rod but didn't bring it out in time."""

import csv
import sys
from dataclasses import replace
from pathlib import Path

from strength.storage import ROOT

from .chain_catalog import require
from .chapter_hands import load
from .chapter_replay import BATCHES, CONDITIONS, PROFILES, STARTS, jobs
from .ironrot_paths import build
from .landro_return import Stream, replay


def missing(results):
    with (results / "evacuation.csv").open(encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    counts = {}
    for r in rows:
        if r["condition"] != "handoff":
            continue
        key = (r["identity"], r["role"], r["variant"], r["anchor"])
        n = round((float(r["collected"]) - float(r["rodOut"])) * STARTS * len(BATCHES) / 100)
        if n:
            counts[key] = n
    return counts


def audit(data, results):
    layouts, choice = build()
    routes = layouts[choice["primary"]]["85"]
    expected = missing(results)
    arm = CONDITIONS["handoff"]
    extra = replace(arm, turns=10)
    for key, cards, npc, last in jobs(data):
        if key not in expected:
            continue
        for batch in BATCHES:
            for j in range(STARTS):
                seed = batch * 10000 + j
                rng = Stream(seed)
                team = (rng.hand(cards, 0), *npc, rng.hand(last, 3))
                before = replay(team, routes, arm, seed)
                if not before["collected"] or before["rodOut"]:
                    continue
                after = replay(team, routes, extra, seed)
                expected[key] -= 1
                yield {
                    "identity": key[0],
                    "role": key[1],
                    "variant": key[2],
                    "anchor": key[3],
                    "seed": seed,
                    "down": before["down"],
                    "outside": before["outside"],
                    "extraRod": after["rodOut"],
                    "extraAll": after["allOut"],
                }
    require(not any(expected.values()), "event mismatch")


def write(root, body, casts, extra, results, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external file only")
    rows = list(audit(load(root, body, casts, extra, PROFILES), results))
    with out.open("x", encoding="utf-8-sig", newline="") as stream:
        if rows:
            writer = csv.DictWriter(stream, list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    write(*map(Path, sys.argv[1:]))
