"""Generate ordered matched pairs. The two other seats and auxiliary conditions are spot checks."""

import argparse
import json
from pathlib import Path

from strength.storage import ROOT

from . import museum_attic as attic
from . import museum_outfit as gear
from . import ruling_flight as air
from . import ruling_journey as j
from .chain_catalog import require
from .validation import encode

FULL = ("care", "ward", "high", "high-ward", "high-double-ward", "warn-both")
RUNS = 128


def cases():
    return [q for q in attic.approaches() if q["team"] == "learned"]


def packets(cards, spell, tests=False):
    for name, plan in air.PLANS.items():
        if plan.grab == "blocked":
            continue
        for alt in (False, True):
            for q in cases():
                total = RUNS if name in FULL and q["subject"] in ("Rogue", "Ref") else 1
                for i in range(min(total, 1) if tests else total):
                    yield j.route(q, i, cards, spell, name, alt)
    for name in ("care", "high-ward"):
        for alt in (False, True):
            q = next(q for q in cases() if q["subject"] == "Rogue")
            n = next(
                i
                for i in range(RUNS)
                if air.contest(q["seed"], i, air.PLANS[name], alt)["stop"] == "street"
            )
            for ctrl in ("unidentified", "nobody"):
                yield j.route(q, n, cards, spell, name, alt) | dict(control=ctrl)


def run(root, workers=12, tests=False):
    root = root.resolve()
    require(
        not root.is_relative_to(ROOT.resolve()) and 1 <= workers <= 16,
        "external scratch and physical cores only",
    )
    root.mkdir(exist_ok=True, parents=True)
    cards = gear.profiles(root)
    spell = gear.summon(root)
    p = root / "wizard.json"
    if p.exists():
        require(spell == json.loads(p.read_bytes()), "spell changed")
    else:
        p.write_bytes(encode(spell))
    requests = list(packets(cards, spell, tests))
    require(len({j.digest(q) for q in requests}) == len(requests), "duplicate")
    j.run(root, workers, requests)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("scratch", type=Path)
    p.add_argument("--workers", type=int, default=12)
    p.add_argument("--smoke", action="store_true")
    a = p.parse_args()
    run(a.scratch, a.workers, a.smoke)
