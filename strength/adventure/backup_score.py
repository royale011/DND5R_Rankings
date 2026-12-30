"""Separate incomplete observations, voluntary departures and earned progress in 2D."""

from fractions import Fraction as F

from . import attempt_coast as coast
from . import attempt_resolution as closing
from .attempt_score import Goal
from .contest_audit import DD, NIGHT
from .field_profiles import require

PENDING = Goal(0, 1, True)


def reserve(row):
    # A supported one-way action is not a safe round trip. A character who
    # only has a slot is not assumed to know the destination or spell.
    states = {
        n: (hp, dead, slots, location)
        for n, _, hp, dead, _, slots, location in row["slots"]
    }
    known = {v[1] for v in row["travel"]}
    if row["backup"]["route"] and DD in row["ready"]:
        known.add("wizard")
    if (row["knowledge"]["relay"] or row["backup"]["briefing"][0][2]) and DD in row[
        "peer"
    ]:
        known.add("warlock")
    return max(
        (
            sum(slots[3:])
            for actor, (hp, dead, slots, place) in states.items()
            if hp and not dead and place == "cove" and actor in known
        ),
        default=-1,
    )


def withdrawal(row, stop):
    # Actual departure and arrival by all four after withdrawing from
    # the encounter. Never infer intent from a missing proposal.
    b = row["battle"]
    road = row["road"]
    require(
        b["status"] == "withdrew"
        and b["ending"]["reason"] == "all travellers back"
        and row["vane"] is False
        and not row["gap"]
        and row["travel"]
        and not row["rally"]["trips"]
        and stop.state == "active"
        and {s[0] for s in road} == set(stop.names)
        and len(road) == 4
        and all(p.able and p.location in ("square", "vane") for p in stop.members),
        "not an observed group departure",
    )
    started = {s[1] for s in road}
    require(len(started) == 1, "broken return group")
    at = next(iter(started))
    require(
        b["ending"]["at"] <= at < NIGHT
        and all(
            end == at + 7200 <= stop.at and [at, n, token] in row["backup"]["departure"]
            for n, _, end, token in road
        )
        and row["port"]["items"][0]["mounted"] is not None
        and row["port"]["items"][1]["mounted"] is None,
        "unconfirmed first delivery",
    )
    return at


def vane(row, checkpoint):
    b = row["battle"]
    if row["vane"] is True:
        require(
            all(
                x["mounted"] is not None and x["departure"] < NIGHT
                for x in row["port"]["items"]
            ),
            "unearned return",
        )
        return closing.Fact(Goal(1, 1, False), "both-mounted")
    if not row["travel"]:
        return closing.Fact(
            PENDING, "no-verified-course", gap="other entrances not simulated"
        )
    if checkpoint.gap:
        return closing.Fact(PENDING, "engine-stop", gap=checkpoint.gap)
    if b["status"] == "withdrew":
        return closing.Fact(
            PENDING, "left-with-one", exit_at=withdrawal(row, checkpoint)
        )
    if checkpoint.state in ("party-dead", "lost-control"):
        return closing.Fact(PENDING, "party-exhausted")
    if b["ending"] and b["ending"]["reason"] == coast.STILL:
        doors = reserve(row)
        if doors > 0:
            return closing.Fact(
                PENDING,
                "funded-return" if doors >= 2 else "single-jump",
                continuation="entrance caster still available",
            )
        return closing.Fact(
            PENDING,
            "out-of-slots" if doors == 0 else "no-proven-caster",
            gap="further approach or recovery not established",
        )
    return closing.Fact(PENDING, "unbound-end", gap="missing consequence")


def assess(row, previous):
    original, pirates, checkpoint = previous
    require(len(row["victims"]) == 3, "unexpected fire scenario")
    fact = vane(row, checkpoint)
    result, status = closing.resolve(
        "2D",
        {"rescues": closing.Fact(Goal(1, 1, False), "three-safe"), "vane": fact},
        checkpoint,
    )
    require(
        result.survival == original.survival
        and result.attempt[0] == original.attempt[0]
        and result.attempt[1] == (original.attempt[1] if row["travel"] else F(100)),
        "unsupported change to the day",
    )
    return result, {
        "disposition": status["vane"].value,
        "reason": fact.reason,
        "observedAt": fact.exit_at,
        "routeLow": original.attempt[0],
        "routeHigh": original.attempt[1],
        "piratesLow": pirates[0],
        "piratesHigh": pirates[1] if row["travel"] else F(100),
        "doors": reserve(row),
    }
