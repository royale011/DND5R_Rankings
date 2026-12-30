"""Two interventions with a price on failure. Keep the original pressure clocks."""

import argparse
from pathlib import Path

from . import doomvault_approach_edition, reseal_edition, stone_days
from .field_profiles import require
from .live_pilot import HERE, ROOT, write
from .validation import digest, encode, verify_bundle


def plan(day):
    if day == "4E":
        return [
            {"seed": seed, "tower": tower, "mode": mode}
            for seed in range(1, 65)
            for tower in (True, False)
            for mode in ("usual", "short", "previous")
        ]
    return [
        {"seed": seed, "dispel": spell, "mode": mode}
        for seed in range(1, 33)
        for spell in (True, False)
        for mode in ("usual", "short")
    ]


def run(root, workers):
    require(not root.is_relative_to(ROOT), "external folder")
    items = []
    for label, mod in (("4E", reseal_edition), ("2E", doomvault_approach_edition)):
        folder = mod.build(root / label)
        verify_bundle(folder, folder.name)
        batch = plan(label)
        target = root / (label + ".jsonl")
        if not target.exists():
            rows = stone_days.jobs(
                [*stone_days.NODE, str(HERE / "retry_cost.mjs"), str(folder), label],
                batch,
                workers,
                3 if label == "2E" else 2,
            )
            verify_bundle(folder, folder.name)
            write(target, b"".join(encode(x) + b"\n" for x in rows))
        import json

        rows = list(map(json.loads, target.read_bytes().splitlines()))
        require(
            all(
                all(r[k] == v for k, v in q.items()) and r["rankEligible"] is False
                for q, r in zip(batch, rows, strict=True)
            ),
            "wrong activation",
        )
        items.append([label, folder.name, digest(batch), digest(rows)])
        print(label, len(rows), flush=True)
    write(root / "seal.json", encode(items))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.root.resolve(), a.workers)
