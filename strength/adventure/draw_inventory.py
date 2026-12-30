"""Exercise each card's own verified probe in isolation. No change to the frozen editions."""

import argparse
import sys
from importlib import import_module
from pathlib import Path

from strength.physical_workers import Job, run_jobs

from .field_profiles import require
from .live_pilot import HERE, ROOT, write
from .validation import verify_bundle

BINDINGS = dict(
    zip(
        (
            "1A",
            "1B",
            "1C",
            "1D",
            "1E",
            "2A",
            "2B",
            "2C",
            "2D",
            "2E",
            "3A",
            "3B",
            "3C",
            "3D",
            "3E",
            "4A",
            "4B",
            "4C",
            "4D",
            "4E.17",
            "4E.18",
            "4E.19",
            "4E.20",
        ),
        (
            "ambush",
            "fungi",
            "museum_watch",
            "raid_retreat",
            "mountain_return",
            "giants",
            "machines",
            "memory_hearing",
            "storm_cove",
            "doomvault_approach",
            "steading_guide",
            "plague_cavern",
            "allies_fleet",
            "breach",
            "ritual_escape",
            "icecrown_finish",
            "parley",
            "evacuation_t5",
            "workshop_exit",
            "avernus",
            "outlook_ridge",
            "reseal",
            "dismantle",
        ),
        strict=True,
    )
)
PROBE = {"1B": "fungi_gift"}


def compile_card(root, card):
    require(not root.is_relative_to(ROOT), "external work directory required")
    work = root / card
    work.mkdir(parents=True, exist_ok=True)
    entry = import_module("." + BINDINGS[card] + "_edition", __package__).build(work)
    require(entry.is_dir() and entry.is_relative_to(work), "bad edition")
    verify_bundle(entry, entry.name)
    write(work / "entry.txt", entry.relative_to(work).as_posix().encode())


def finish(batch, workers):
    broken = []
    for r in run_jobs(batch, workers):
        if r.exitcode or r.error or r.timed_out:
            broken.append(r.key)
            print(
                r.key,
                r.exitcode,
                r.error,
                r.stderr.decode(errors="replace")[-540:],
                flush=True,
            )
        else:
            print("ok", r.key, round(r.elapsed, 2), flush=True)

    require(not broken, "failed scenarios " + str(broken))


def build(root, workers):
    require(not root.is_relative_to(ROOT), "external trial required")
    jobs = [
        Job(
            card,
            [
                sys.executable,
                "-B",
                "-m",
                "strength.adventure.draw_inventory",
                str(root),
                "--one",
                card,
            ],
            cwd=ROOT,
            timeout=480,
        )
        for card in BINDINGS
        if not (root / card / "entry.txt").is_file()
    ]
    if jobs:
        finish(jobs, workers)


def run_probes(root, workers):
    require(not root.is_relative_to(ROOT), "external work directory required")
    jobs = []
    for card, name in BINDINGS.items():
        w = root / card
        entry = w / (w / "entry.txt").read_text()
        probe = ROOT / "tests" / ("adventure_" + PROBE.get(card, name) + ".mjs")
        dest = w / "uses.json"
        require(
            not dest.exists() and entry.resolve().parent == w,
            "use clean probe directories",
        )
        verify_bundle(entry, entry.name)
        jobs.append(
            Job(
                card,
                [
                    "node",
                    "--v8-pool-size=1",
                    "--import",
                    str(HERE / "draw_observer.mjs"),
                    str(probe),
                    str(entry),
                ],
                cwd=ROOT,
                env={"DRAW_INVENTORY": str(dest), "UV_THREADPOOL_SIZE": "1"},
                timeout=600,
            )
        )
    if jobs:
        finish(jobs, workers)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("--one", choices=tuple(BINDINGS))
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--scan", action="store_true")
    args = p.parse_args()
    if args.one:
        compile_card(args.root.resolve(), args.one)
    elif args.scan:
        run_probes(args.root.resolve(), args.workers)
    else:
        build(args.root.resolve(), args.workers)
