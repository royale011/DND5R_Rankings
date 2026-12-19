"""Bounded cross on one strategy, plus a one-factor resource and caution panel."""

import argparse
import json
import time
from pathlib import Path

from . import cavern_trial as trial
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

# Player information x call timing, always within the same grid/opening.
# Other choices test timing, available forms, retreat or prior orders.
MATRIX = {
    "private": ("ordinary", "private"),
    "private-first": ("first", "private"),
    "first": ("first", "standard"),
    "open": ("ordinary", "open"),
    "open-first": ("first", "open"),
    "quiet": ("quiet", "standard"),
    "out": ("out", "standard"),
    "repeat": ("repeat", "standard"),
    "uncovered": ("uncovered", "standard"),
    "cautious": ("cautious", "standard"),
    "hold": ("hold", "standard"),
    "legacy": ("legacy", "standard"),
}


def panel(j):
    return j[:2] == ("Druid", "survey") and j[3] == "fixed"


def controls(m, j):
    # The predecessor used its whole movement budget on the square
    # grid after measuring the entrance. It lost 55 feet on the alternating
    # grid. Rerun every affected scout with the former orders first.
    if panel(j):
        return tuple(MATRIX)
    return ("legacy",) if m == "alternating" else ()


def schedule():
    for m, uid, native, group in trial.schedule():
        rows = []
        for _, j in group:
            for arm in controls(m, j):
                name, style = MATRIX[arm]
                q = trial.variant(j, name)
                q[-1]["world"]["situation"]["signal"]["style"] = style
                rows.append((arm, q))
        yield m, uid, native, rows


def protocol():
    return {
        "version": digest(trial.protocol()),
        "file": sha((HERE / "cavern_factor.py").read_bytes()),
        "factors": MATRIX,
    }


def run(src, out, workers):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(src)
        and not (out / "complete.json").exists(),
        "external only",
    )
    out.mkdir(exist_ok=True, parents=True)
    spec = {"version": digest(protocol()), "jobs": None}
    if not (out / "plan.json").exists():
        write(out / "plan.json", encode(spec))
    require((out / "plan.json").read_bytes() == encode(spec), "stale spec")
    stamps = []
    for m, uid, native, group in schedule():
        trial.clone(src, out, native)
        app = trial.edition.build(src, uid, out)
        now = time.monotonic()
        pins = []
        for i in range(0, len(group), trial.STRIDE):
            batch = group[i : i + trial.STRIDE]
            qs = [q[-1] for name, q in batch]
            f = out / f"{app.name}-{i}.json"
            if not f.exists():
                rs = trial.jobs(app, qs, workers)
                write(f, encode([digest(qs), digest(rs), rs]))
            a, b, rows = json.loads(f.read_bytes())
            require(
                a == digest(qs) and b == digest(rows) and len(qs) == len(rows),
                "unverified controls",
            )
            pins.append([a, b])
            print(
                m,
                i + len(rows),
                len(group),
                round(time.monotonic() - now, 2),
                flush=True,
            )
        verify_bundle(app, app.name)
        stamps.append([m, uid, native, app.name, pins])
    write(out / "complete.json", encode([spec, stamps]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("src", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    opts = parser.parse_args()
    run(opts.src.resolve(), opts.out.resolve(), opts.workers)
