"""Charge actual elapsed time from X01's order while keeping opening claims separate."""

import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import evacuation_column_edition
from .chain_catalog import require
from .continuity_edition import HERE, install, opened, seal
from .stone_days import NODE, jobs
from .validation import digest, encode, verify_bundle


def build(root, current):
    src = evacuation_column_edition.build(root)
    files = opened(src)
    packet = json.loads(files["column.json"])
    if current:
        parent = opened(src.parent / packet["parent"])
        s = parent["evacuation_t5.mjs"].decode()
        initial = s[s.index("  // Conditional opening snapshot") : s.index("  const lineZones=")]
        install(
            parent,
            "evacuation_t5.mjs",
            [
                (initial, "  // Successfully rested after neutralizing the threat and before the order.\n"),
                ("remainingLongRests:1,evidence:sourceRef", "remainingLongRests:0,evidence:sourceRef"),
                ("usedSinceLastLongRest:true,sourceRef", "usedSinceLastLongRest:false,sourceRef"),
            ],
        )
        packet["parent"] = seal(root, parent).name
        files["column.json"] = encode(packet)
    files["continuity_column.mjs"] = (HERE / "continuity_column.mjs").read_bytes()
    return seal(root, files)


def questions():
    return [
        {"seed": seed, "spokesperson": who, "feet": feet, "term": term}
        for feet in (60, 5280)
        for term, who in (("promise-dragon", "rogue"), ("bargain", "rogue"), ("bargain", "warlock"))
        for seed in ((21,) if term == "promise-dragon" else (21, 22, 23, 24))
    ]


def run(root, out, n):
    require(
        not out.exists() and all(not f.resolve().is_relative_to(ROOT.resolve()) for f in [root, out]),
        "outside only",
    )
    out.mkdir()
    for current in (True, False):
        p = build(root, current)
        rows = jobs([*NODE, str(p / "continuity_column.mjs")], questions(), n, 1)
        require([r["q"] for r in rows] == questions(), "incomplete column")
        verify_bundle(p, p.name)
        (out / ("camp" if current else "old")).write_bytes(encode({"program": p.name, "results": rows}))
        print(p.name, len(rows), digest(rows), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
