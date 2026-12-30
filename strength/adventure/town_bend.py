"""Conditional 120-foot retreat to an existing sheltered bend. No new long rest."""

import sys
from pathlib import Path

from . import town_runs as town
from .chain_catalog import require
from .ritual_trials import load


def patch(files):
    town.change(
        files,
        "adventure/rest.mjs",
        [
            (
                "['junction','pit','h6','village'].includes(site)",
                "['junction','pit','h6','village','trail-camp'].includes(site)",
            )
        ],
    )
    town.change(
        files,
        town.BOOK,
        [
            (
                "  function beforeDen(){",
                (town.HERE / "town_bend.js.inc").read_text()
                + "  function beforeDen(){",
            ),
            (
                "depart,prepareTrail,checkMouth,",
                "depart,prepareTrail,breakAtBend,checkMouth,",
            ),
            (
                "    p.mark('west');",
                """    p.mark('west');
    if(p.breakAtBend()&&!p.tryLamp())return stop('no-light-after-rest');""",
            ),
        ],
    )
    town.change(files, town.LOG, [("  return {q,", "  return {q,bend:trip.bend,")])


def select(rows):
    return [x for x in rows if x["west"]]


def parts(work, source):
    folder = work / source
    for key in town.SLOTS:
        for phase in ("aid", "faces"):
            label = phase + "-" + key
            if (folder / (label + ".gz")).exists():
                yield label, load(folder, label)


def run(work, source, dest, n, limit):
    require(source in ("together", "resupply", "later"), "unknown trip")
    folder = work / dest
    codes = town.edition(work / source, folder, patch)
    for label, rows in parts(work, source):
        chosen = select(rows)
        if limit:
            chosen = chosen[:limit]
        if chosen:
            town.launch(
                folder, folder, label, codes[label], [a["q"] for a in chosen], n
            )


if __name__ == "__main__":
    run(Path(sys.argv[1]), *sys.argv[2:4], int(sys.argv[4]), int(sys.argv[5]))
