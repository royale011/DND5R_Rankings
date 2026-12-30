"""One offer only. All outcomes are conditional on the witnessed audience and one free reaction."""

import json
from collections import Counter
from dataclasses import asdict
from fractions import Fraction as F
from functools import cache
from pathlib import Path

from strength.adventure import nightsea_terms as sea
from strength.adventure.chain_catalog import require
from strength.adventure.field_challenges import probability
from strength.adventure.validation import digest
from tools.adventure_assignment.flash import Window, options, pay

PROOF = "ed033fd1fdb784bcb3ef4ee8099785ee2e8d9b77375badde59d2bed63033b761"


def panel(path):
    p = json.loads(Path(path).read_bytes())
    require(
        digest(p) == PROOF and p["basis"] == sea.LEVEL and not p["eligible"],
        "other panel",
    )
    return [
        (
            subject,
            tuple(trio),
            [
                (
                    tuple(
                        (tuple(map(tuple, stats)), level, amt)
                        for stats, level, amt in crew
                    ),
                    F(n, d),
                )
                for crew, n, d in rows
            ],
        )
        for subject, trio, rows in p["rows"]
    ]


def speaker(check, wind, stats):
    # The incumbent ranking breaks an exact tie in party order. Only Persuasion is allowed here.
    for i, skills in enumerate(stats):
        mod, trained, floor, tactical = skills[0]
        if (mod, trained, 10 if floor else 1, 10 if tactical else 0) == (
            check.modifier,
            check.trained,
            check.floor,
            wind,
        ):
            return i
    raise ValueError("no matching speaker")


def budget(team, subject, condition):
    for i, (_, level, bonus) in enumerate(team):
        if not level:
            continue
        yield Window(
            i,
            level,
            True,
            condition != "spent",
            1,
            bonus,
            0 if i == subject else (35 if condition == "far" else 10),
            condition != "hidden",
        )


@cache
def attempt(team, mode):
    require(mode in ("plain", "mean", "flash", "spent", "far", "hidden"), "other aid")
    base = "plain" if mode == "plain" else "mean"
    stats = tuple(a[0] for a in team)
    result, wind_paid = sea.chance(stats, (0,), 14, base)
    if mode == base:
        return result, wind_paid, None
    check, wind = sea.lead(stats, (0,), base)
    subject = speaker(check, wind, stats)
    natural = probability(check, 14)
    if natural == 1:
        return result, wind_paid, None
    # Only enter the failure branch. No concealed DC or die is passed to the selection.
    candidates = options(subject, budget(team, subject, mode), failed=True)
    payment = pay(subject, candidates)
    if not payment:
        return result, wind_paid, None
    prior, after = payment
    # Apply the fixed reaction before the incumbent Tactical Mind. No use if
    # the unaided check already succeeded. No second reaction on the same check.
    limit = 14 - prior.bonus
    success = probability(check, limit, wind)
    return (
        success,
        success - probability(check, limit),
        (len(candidates), subject, prior, after, 1 - natural, success - result),
    )


def evaluate(rows, mode):
    totals = {}
    for name, trio, profiles in rows:
        z = Counter()
        for team, mass in profiles:
            p, wind, evidence = attempt(team, mode)
            z["accept"] += mass * p
            z["wind"] += mass * wind
            if evidence:
                n, who, before, after, spent, delta = evidence
                require(
                    before.charges == 1
                    and not after.reaction
                    and after.charges == 0
                    and delta <= spent,
                    "overcommitted",
                )
                z["uses"] += mass * spent
                z["options"] += mass * n
                z["self"] += mass * spent * (before.actor == who)
                z["gain"] += mass * delta
                z["providers"] += mass
                z["conditional"] += 1
                z["offers"] += n
        totals[name, trio] = z
    return totals


def clear():
    for f in (attempt, sea.chance, sea.lead, sea.advantage, probability):
        f.cache_clear()


def witness(team, faces, condition):
    stats = tuple(a[0] for a in team)
    check, wind = sea.lead(stats, (0,), "mean")
    subject = speaker(check, wind, stats)
    require(
        len(faces) == 1 + check.advantage and all(1 <= r <= 20 for r in faces), "dice"
    )
    score = max(check.floor, *faces) + check.modifier
    action = lambda answer: sea.choose(
        promised="Atiba-Pa",
        available=frozenset(["Zisatta"]),
        can_copy=answer,
        can_wait=True,
        independent=False,
    )
    require(action(None) == "ask-copy" and not wind, "single non-Wind lead")
    charge = pay(
        subject, options(subject, budget(team, subject, condition), failed=score < 14)
    )
    answer = score + (charge[0].bonus if charge else 0)
    choice = action(answer >= 14)
    offer = (
        sea.Offer("Zisatta", "copy", 60, 120, 10920, 100)
        if choice == "agree-copy"
        else None
    )
    return dict(
        speaker=subject,
        die=faces,
        total=score,
        final=answer,
        option=choice,
        proposal=asdict(offer) if offer else None,
        transaction=[asdict(q) for q in charge] if charge else None,
        copied=False,
        delivered=False,
    )
