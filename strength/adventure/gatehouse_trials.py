"""Cross-check repairs, then compare the two communication policies on all starts."""

import argparse
import json
from pathlib import Path

from . import expedition_run as days
from . import gatehouse as gate
from .field_profiles import require
from .live_pilot import HERE, ROOT, write
from .validation import digest, encode

SCRIPT = HERE / "gatehouse_replay.mjs"


def trials(work, workers):
    require(not work.is_relative_to(ROOT), "external directory required")
    run = json.loads((work / "run.json").read_bytes())
    prior, handovers = days.eligible()
    observations = json.loads((days.old.edition.VOLUME / "open.json").read_bytes())[
        "observations"
    ]
    open_keys = {(r["choice"], r["seed"]) for r in observations} - handovers
    require(len(open_keys) == 55, "wrong diagnostic subset")
    out = work / "controls"
    out.mkdir()
    data = []
    editions = {}
    for stage in gate.PARTS:
        for choice in days.MODES:
            requests = [
                {"seed": x["seed"], "choice": choice, "stage": stage}
                for x in prior
                if x["choice"] == choice
                and (stage != "occupancy" or (choice, x["seed"]) in open_keys)
            ]
            if not requests:
                continue
            address = run["editions"][choice]
            path = gate.build(out, work / address, address, stage)
            experiments = days.old.jobs(
                [*days.old.NODE, str(SCRIPT), str(path)], requests, workers, 6
            )
            require(
                all(
                    all(r[k] == q[k] for k in q)
                    for r, q in zip(experiments, requests, strict=True)
                ),
                "unpaired controls",
            )
            print(stage, choice, len(experiments), flush=True)
            write(out / (stage + "-" + choice + ".jsonl"), days.old.lines(experiments))
            editions[stage + "/" + choice] = path.name
            data.extend(experiments)
    write(
        out / "gate.json",
        encode({"editions": editions, "results": digest(data), "rankEligible": False}),
    )
    write(out / "gate.jsonl", days.old.lines(data))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("--workers", type=int, default=1)
    args = p.parse_args()
    trials(args.work.resolve(), args.workers)
