"""Paired 1C choices with and without a native Wizard in the fourth seat."""

import json

from . import museum_attic as attic
from . import museum_credit as credit
from . import museum_outfit as gear
from . import ruling_alert as alert
from . import ruling_batch as batch
from . import ruling_flight as air
from . import ruling_journey as trip
from . import ruling_study as study
from .continuity_edition import opened, seal
from .convoy_edition import change


def build(root):
    files = opened(study.build(root))
    change(
        files,
        "museum.mjs",
        [
            (
                "team === 'learned' && names",
                "team === 'patrol' && subject==='Wizard' && owner==='examined' && names",
            )
        ],
    )
    return seal(root / "museum-code", files)


def candidates():
    return [
        q | {"rotate": True}
        for q in attic.approaches()
        if q["subject"] == "Ref" and q["team"] == "patrol"
    ]


def launch(q, n, alt, cards, spell):
    # A common call from V13 is possible on the caller's turn, after
    # an unusual appearance. No knowledge of the guard dice is given to PCs.
    armed = alert.before(air.flight.initiative(q["seed"], n), "explicit")
    name = "warn-both" if armed else "high-double-ward"
    x = trip.route(q | dict(subject="Wizard"), n, cards, spell, name, alt, "class")
    x["expedition"]["study"] = dict(
        name="study", holder="examined", start=3600, end=7500
    )
    return x


def packets(cards, spell, count=batch.RUNS):
    for alt in (False, True):
        for q in candidates():
            for i in range(count):
                yield launch(q, i, alt, cards, spell)
                for subject in ("Wizard", "Ref"):
                    yield attic.bound(
                        q | dict(subject=subject),
                        i,
                        cards,
                        "avoid",
                        alt,
                        spell,
                        "class",
                    )


def run(root, workers, count=batch.RUNS):
    cards = gear.profiles(root)
    proof = json.loads((root / "wizard.json").read_bytes())
    all_rows = list(packets(cards, proof, count))
    credit.execute(
        root,
        workers,
        build(root),
        "seat",
        study.driver(),
        [r for r in all_rows if r["expedition"]["bird"]],
    )
    credit.execute(
        root,
        workers,
        attic.build(root),
        "walk",
        attic.driver(),
        [r for r in all_rows if not r["expedition"]["bird"]],
    )
