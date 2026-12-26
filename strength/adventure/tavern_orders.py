"""Follow a different fire assignment through the existing gem mission, without changing the roster."""

import json
import sys
from pathlib import Path

from strength.adventure import fire_receipt as checks
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import digest, encode, verify_bundle

BRANCHES = {
    "outside": ("outside", "closing"),
    "enter": ("enter", "closing"),
    "support": ("support", "closing"),
    "split": ("split", "closing"),
    "now": ("outside", "now"),
    "wait": ("outside", "wait"),
}


def issue(q, order):
    require(
        q["label"] == "active"
        and q["world"]["prepareWater"]
        and q["policy"]["fire"] == {"decline": False}
        and (q["policy"]["firePlan"], q["policy"]["rain"]) == BRANCHES["outside"],
        "different opening",
    )
    who, when = BRANCHES[order]
    return q | {"policy": q["policy"] | {"firePlan": who, "rain": when}}


def groups(registry):
    for (name, orders), (base, program, n, stamp) in zip(
        checks.plans(), registry, strict=True
    ):
        live = [(i, q) for i, q in enumerate(orders) if q["label"] == "active"]
        require(len(orders) == n and len(live) > 0, "changed plan")
        yield name, program, live, stamp


def run(source, out, workers):
    require(
        not out.resolve().is_relative_to(ROOT.resolve())
        and not out.exists()
        and 1 <= workers <= 16,
        "new external folder",
    )
    out.mkdir()
    registry = json.loads((source / "equivalent.json").read_bytes())
    for name, code, live, stamp in groups(registry):
        folder = source / code
        verify_bundle(folder, code)
        earlier = list(
            map(json.loads, (source / (code + ".jsonl")).read_bytes().splitlines())
        )
        require(digest(earlier) == stamp, "unknown run")
        jobs = [
            (i, arm, issue(q, arm))
            for i, q in live
            for arm in BRANCHES
            if arm != "outside"
        ]
        runner = checks.source.runner
        results = runner.jobs(
            [*runner.NODE, str(folder / "verify.mjs"), str(folder)],
            [q for i, a, q in jobs],
            workers,
            3,
        )
        bank = {(i, "outside"): earlier[i] for i, q in live}
        for (i, arm, q), record in zip(jobs, results, strict=True):
            require(
                record["seed"] == q["world"]["seed"]
                and record["label"] == q["label"]
                and record["route"].get("assignment", {}).get("subject")
                == q["world"].get("subject"),
                "lost subject",
            )
            bank[i, arm] = record
        package = [[i, arm, bank[i, arm]] for i, q in live for arm in BRANCHES]
        (out / (code + ".json")).write_bytes(encode(package))
        print(name, len(package), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
