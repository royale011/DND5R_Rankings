"""Check common *entry* before a handoff choice. A later arrival by Teleport is an outcome."""

from contextlib import contextmanager
from unittest.mock import patch

from strength.adventure import shared_actions_report as paired
from strength.adventure import volunteer_exit as engine
from strength.adventure import watch_carry
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest


def entrance(g):
    members = []
    for p in g.party:
        members.append(
            [
                p.i,
                p.card.school,
                p.card.training,
                p.pos,
                p.active,
                p.speed,
                p.life.passed,
                p.life.failed,
                p.life.prone,
                p.ac,
                watch_carry.ledger(p),
            ]
        )
    return digest(
        [
            g.seed,
            g.mode,
            g.tick,
            g.hero,
            sorted(g.absent),
            g.second,
            g.bags,
            g.holding,
            sorted(g.steps.items()),
            sorted(g.stats.items()),
            members,
        ]
    )


def outcomes(rows):
    require(len(rows) == 2, "both assignments")
    a, b = map(paired.vault.valid, rows)
    require(
        all(a[k] == b[k] for k in ("engine", "short", "wait", "hoursWaited")),
        "different approach",
    )
    for x in (a, b):
        require(
            0 <= x["insideCast"] <= x["arrived"] <= x["atDoor"]
            and x["arrived"] <= x["paid"] <= 2,
            "unpaid arrival",
        )
    return a, b


def check(stamps, values):
    require(
        [t[0] for t in stamps] == list(paired.STYLES)
        and all(
            type(s) is str and len(s) == 64 and s == stamps[0][1] for _, s, _ in stamps
        )
        and all(z[2] == v["engine"] for z, v in zip(stamps, values, strict=True)),
        "different pre-choice state",
    )


@contextmanager
def capture():
    actual = engine.base.end.full.finish
    stamps = []

    def inspect(g):
        stamps.append([g.condition, entrance(g), g.steps["engine"]])
        return actual(g)

    def validate(rows):
        values = outcomes(rows)
        check(stamps, values)
        return values

    # The historical report is hash-bound. Only scope the new semantics
    # to this fresh runner, retaining all phase and payment checks.
    with (
        patch.object(engine.base.end.full, "finish", inspect),
        patch.object(paired, "validate_modes", validate),
    ):
        yield stamps
