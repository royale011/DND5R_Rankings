"""Pair full removal and physical observations without subtracting counts from different times."""

import json
import lzma
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path

from strength.adventure import assignment_entry as check
from strength.adventure import exit_census as trial
from strength.adventure import exit_masks
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

BASE = ROOT / "docs/work-notes"
PUBLIC = BASE / "exit-witnesses-20261226"
TAPE = "witnesses.jsonl.xz"
INPUTS = dict(
    zip(
        trial.SCOPES,
        [
            "ability-review-20261226/openings.jsonl.xz",
            "ability-review-20261226/weapons.jsonl.xz",
            "spear-pair-20261226/trial.jsonl.xz",
            "style-check-20261226/rotations.jsonl.xz",
            "common-origin-20261226/archers.jsonl.xz",
        ],
        strict=True,
    )
)


def expected(title, row):
    if title == "cards":
        for tag, _, _, _, scenarios in row[2]:
            for g, arm, _, paths, _ in scenarios:
                yield tag, arm, g, paths
    elif title in ("blades", "spears"):
        arms = (
            trial.blade.ARMS if title == "blades" else ("parent", "disabled", "enabled")
        )
        for g, items in row[3]:
            for a, item in zip(arms, items, strict=True):
                yield a, "", g, item[1]
    else:
        for style, k, _, _, items in row[2]:
            for g, _, paths, *_ in items:
                yield style, k, g, paths


def collect():
    # A canonical identity and the complete earlier output bind each witness.
    # A matching count alone cannot identify who actually made it out.
    for label, name in INPUTS.items():
        with lzma.open(BASE / name) as stream:
            for j, raw in enumerate(stream):
                row = json.loads(raw)
                for tag, arm, g, paths in expected(label, row):
                    yield j, (label, *row[:2], tag, arm, g), paths


def index(folder):
    table = {}
    with lzma.open(folder / TAPE) as data_file:
        for line in data_file:
            token, h, cells = json.loads(line)
            key = tuple(token)
            require(key not in table, "duplicate witnesses")
            table[key] = (h, cells)
    return table


@lru_cache(None)
def saved():
    return index(PUBLIC)


def identities(title, seed, slot, tag, arm, g, paths):
    key = title, seed, slot, tag, arm, g
    pin, values = saved()[key]
    require(pin == digest(paths) and len(values) == 2, "misplaced observation")
    return [
        exit_masks.verify(state, slot, stats)
        for state, stats in zip(values, check.outcomes(paths), strict=True)
    ]


def summarize(folder):
    table = index(folder)
    counters = {}
    for _, key, paths in collect():
        title, _, slot, _, _, g = key
        h, masks = table.pop(key)
        require(h == digest(paths), "changed result")
        for name, outcome, state in zip(
            ("same", "fast"), check.outcomes(paths), masks, strict=True
        ):
            counts = exit_masks.verify(state, slot, outcome)
            require(
                0 <= counts["friends"] <= 3
                and sum(counts[k] for k in ("selfSafe", "friends", "dead", "open"))
                == 4,
                "invalid survivors",
            )
            row = counters.setdefault((title, g, name), Counter())
            row.update(counts)
            row.update(
                n=1,
                mixedWouldBeNegative=int(outcome["crossed"] < outcome["heroOut"]),
                savedWithoutCrossing=counts["friends"]
                + counts["selfSafe"]
                - counts["crossed"],
                aliveNoTask=int(
                    not outcome["delivered"]
                    and bool(counts["friends"] + counts["selfSafe"])
                ),
                delivered=outcome["delivered"],
            )
    require(not table and len(counters) == 20, "unmatched receipt")
    return [
        {"scope": k, "grid": g, "mode": m, **v, "rankEligible": False}
        for (k, g, m), v in sorted(counters.items())
    ]


def meta(folder):
    return {
        "code": sha(Path(__file__).read_bytes()),
        "data": sha((folder / TAPE).read_bytes()),
        "sources": {k: sha((BASE / p).read_bytes()) for k, p in INPUTS.items()},
        "replay": trial.stamp(),
        "rankEligible": False,
    }


def publish(src, out):
    require(
        (src / "inputs.txt").read_bytes() == encode(trial.stamp())
        and not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve()),
        "wrong replay",
    )
    out.mkdir()
    rebuilt = {}
    for j in range(572):
        for seed, slot, rows in json.loads((src / f"{j}.json").read_bytes()):
            for title, name, arm, g, paths, views in rows:
                key = (title, seed, slot, name, arm, g)
                require(key not in rebuilt, "duplicate terminal proof")
                rebuilt[key] = (j, paths, views)
    with lzma.open(out / TAPE, "wb", preset=4) as f:
        for j, key, paths in collect():
            t, raw, views = rebuilt.pop(key)
            require(t == j and raw == paths, "changed action or earlier outcome")
            f.write(encode([key, digest(paths), views]) + b"\n")
    require(not rebuilt, "unmatched new outcomes")
    rows = summarize(out)
    (out / "evidence.json").write_bytes(
        encode(meta(out) | {"table": save(out, "exits", rows)}) + b"\n"
    )


def verify(folder=PUBLIC):
    info = json.loads((folder / "evidence.json").read_bytes())
    entry, n, h = info.pop("table")
    require(encode(info) == encode(meta(folder)), "replay changed")
    rows = summarize(folder)
    require(
        entry == "exits.csv"
        and n == len(rows)
        and sha((folder / entry).read_bytes()) == h
        and data(folder / entry) == [{k: str(v) for k, v in t.items()} for t in rows],
        "wrong counts",
    )
    return sum(x["n"] for x in rows)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
