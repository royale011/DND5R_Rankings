"""Isolate renewed H4 turn order after the party physically leaves and returns.

This is a sensitivity test. The rules require new initiative for a new
combat, not for every exploration turn. Verify whether there was a second
active battle, avoid treating the presence of a token as an attack.
"""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import branch_replay as replay
from . import branch_roads as road
from . import branch_verify as verify
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest


def bind(home, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "outside only")
    target = out / "programs"
    target.mkdir(exist_ok=True, parents=True)
    codes = {}
    for name, stamp in road.anchor(home).items():
        files = opened(home / "pool" / "programs" / stamp)
        road.f.change(
            files,
            "adventure/ambush_turns.mjs",
            [
                (
                    "    const d=(size,...key)=>face(deal.seed,size,'west',...key);",
                    """    const d=(size,...key)=>earlier&&key[0]==='init'
      ?face(deal.seed,size,'west','return',...key)
      :face(deal.seed,size,'west',...key);""",
                )
            ],
        )
        codes[name] = seal(target, files).name
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(codes == load(out, "links"), "program changed")
    return codes


def targets(home, root):
    for tag, rows in replay.streams(home, root, 0, road.END):
        old = [x for x in rows if x["firstWest"]]
        if old:
            yield tag, old


def run(home, root, n):
    require(1 <= n <= 16, "worker count")
    out = root / "order"
    codes = bind(home, out)
    for tag, old in targets(home, root):
        replay.launch(out, tag, codes[tag], [x["q"] for x in old], n)


def combine(home, root, meta):
    from . import branch_evidence as evidence

    out = root / "order"
    codes = bind(home, out)
    meta["secondVisit"] = codes
    for tag, old in targets(home, root):
        rows = load(out, tag)
        evidence.batch("order/" + tag, rows, codes[tag], out, meta)
        for x, y in zip(old, rows, strict=True):
            require(
                all(
                    x[k] == y[k]
                    for k in ("q", "road", "exit", "contact", "firstWest", "withdraw")
                )
                and x["west"]["at"] == y["west"]["at"]
                and y["west"]["at"] > x["firstWest"]["at"],
                "rewrote first visit",
            )
            require(
                y["withdraw"] and y["withdraw"]["awake"] <= y["west"]["at"],
                "no paid return",
            )
            if x["cargo"] and x["cargo"] <= x["west"]["at"]:
                require(y["cargo"] == x["cargo"], "lost freight")
            r = verify.measure(y, tag)

            def enemy_action(t):
                return any(
                    e["kind"] in ("bite", "relay", "loosen", "flood")
                    for e in t["west"]["log"]
                )

            yield r | {
                "old": digest(x),
                "oldCargo": int(bool(x["cargo"])),
                "oldHostage": int(x["delivered"]),
                "oldLife": verify.day.status(x),
                "oldStop": verify.day.outcome(x),
                "oldCross": int(bool(x["west"]["done"])),
                "cross": int(bool(y["west"]["done"])),
                "enemy": int(enemy_action(x) or enemy_action(y)),
                "gapSeconds": x["west"]["at"] - x["firstWest"]["at"],
            }


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
