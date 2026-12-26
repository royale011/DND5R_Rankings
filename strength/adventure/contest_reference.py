"""Actual substitution controls for every extra B13 cohort."""

import argparse
import json
from pathlib import Path

from . import contest_edition as edition
from . import contest_recovery as continuation
from . import contest_trials as trials
from . import stone_days as driver
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle


def plan(watch):
    # Only replace the subject. In particular the Bard's full spellbook,
    # physical load and ability to get information stay with the Bard.
    if watch:
        batch = continuation.plan()
    else:
        batch = [
            q
            for q in trials.cases(trials.WIZARD)
            if q["label"] not in ("matched", "unseen")
        ]
    return [{**q, "world": {**q["world"], "subject": trials.REF}} for q in batch]


def run(work, source, workers):
    require(
        not work.is_relative_to(ROOT)
        and not work.is_relative_to(source)
        and not (work / "reference.json").exists(),
        "external control required",
    )
    index = []
    for mode in trials.MODES:
        spec = edition.get(trials.REF, mode)
        base = edition.build(work, source, spec)
        for watch in (False, True):
            batch = plan(watch)
            child = continuation.extend(work, base) if watch else base
            rows = []
            for i in range(0, len(batch), 128):
                group = batch[i : i + 128]
                piece = work / f"{child.name}-{i}.json"
                if piece.exists():
                    doc = json.loads(piece.read_bytes())
                    require(
                        doc["plan"] == digest(group)
                        and doc["records"] == digest(doc["rows"]),
                        "wrong substitute plan",
                    )
                    data = doc["rows"]
                else:
                    data = driver.jobs(
                        [*driver.NODE, str(child / "contest_observer.mjs")],
                        group,
                        workers,
                        3,
                    )
                    write(
                        piece,
                        encode(
                            {
                                "plan": digest(group),
                                "records": digest(data),
                                "rows": data,
                            }
                        ),
                    )
                rows.extend(data)
                print(mode, watch, len(rows), len(batch), flush=True)
            verify_bundle(child, child.name)
            write(work / (child.name + ".jsonl"), driver.lines(rows))
            index.append(
                {
                    "parent": spec["edition"],
                    "edition": child.name,
                    "watch": watch,
                    "mode": mode,
                    "records": digest(rows),
                    "plan": digest(batch),
                    "manifest": json.loads((child / "manifest.json").read_bytes()),
                }
            )
    write(work / "reference.json", encode({"groups": index, "rankEligible": False}))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("--workers", type=int, default=1)
    opt = p.parse_args()
    run(opt.work.resolve(), opt.source.resolve(), opt.workers)
