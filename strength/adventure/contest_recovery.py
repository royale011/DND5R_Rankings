"""Continue only the replication cohort. No intervention from outside the party.

This control assumes enemies cease attacks while nobody remains standing.
They fight again immediately if a participant regains consciousness.
"""

import argparse
import json
from pathlib import Path

from . import contest_edition as edition
from . import contest_trials as trials
from . import stone_days as driver
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle


def install_rule(body):
    install(
        body,
        "contest_day.mjs",
        [
            (
                """        if (!b.alive().length && b.present().length)
          return failed('last participant down, no confirmed extraction');""",
                """        if (!b.alive().length && b.present().length &&
            b.present().every(t=>t.actor.dead||t.actor.stable)){
          if (b.present().length===4&&b.present().every(t=>t.actor.dead)){
            status='lost';ending={at:clock(),reason:'all four dead'};return false;
          }
          return failed('nobody standing, remaining occupants stable or dead');
        }""",
            )
        ],
    )


def extend(work, base):
    body = edition.reach_edition.load(base)
    install_rule(body)
    return seal(work, body)


def plan():
    return [q for q in trials.cases(trials.WIZARD) if q["label"] == "replication"]


def run(work, source, workers):
    require(
        not work.is_relative_to(ROOT)
        and not work.is_relative_to(source)
        and not (work / "recovery.json").exists(),
        "new comparison required",
    )
    index = []
    for mode in trials.MODES:
        spec = edition.get(trials.WIZARD, mode)
        base = edition.build(work, source, spec)
        child = extend(work, base)
        tasks = plan()
        rows = []
        for start in range(0, len(tasks), 64):
            part = tasks[start : start + 64]
            f = work / f"{child.name}-{start}.json"
            if f.exists():
                doc = json.loads(f.read_bytes())
                require(
                    doc["choices"] == digest(part)
                    and doc["records"] == digest(doc["rows"]),
                    "stale comparison",
                )
                data = doc["rows"]
            else:
                data = driver.jobs(
                    [*driver.NODE, str(child / "contest_observer.mjs")],
                    part,
                    workers,
                    1,
                )
                write(
                    f,
                    encode(
                        {"choices": digest(part), "records": digest(data), "rows": data}
                    ),
                )
            rows.extend(data)
            print(mode, child.name, len(rows), flush=True)
        verify_bundle(child, child.name)
        write(work / (child.name + ".jsonl"), driver.lines(rows))
        index.append(
            {
                "parent": base.name,
                "edition": child.name,
                "manifest": json.loads((child / "manifest.json").read_bytes()),
                "records": digest(rows),
                "plan": digest(tasks),
                "mode": mode,
            }
        )
    write(work / "recovery.json", encode({"groups": index, "rankEligible": False}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    run(args.work.resolve(), args.source.resolve(), args.workers)
