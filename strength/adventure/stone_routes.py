"""Conditional climbing diagnostics, with exact probabilities for common retries.

Measure a complete passage with no fall before anyone needs rescue. A fall
is a transition to a different problem, NOT proof that the task has failed.
"""

import json
from collections import Counter, defaultdict
from fractions import Fraction as F
from functools import cache
from itertools import product
from math import prod
from pathlib import Path

from . import entry_trials as entry
from .field_challenges import Check, probability
from .field_profiles import require
from .live_pilot import sha

MODES = ("bare", "fixed")
MEASURES = ("first", "twice", "repeat", "roundTrip", "jointRetries")
COLUMNS = [
    m + "_" + k + "_" + s
    for m in MODES
    for k in MEASURES
    for s in ("party", "replacement")
]


@cache
def hazards(check, save, dc, die=0):
    """Mutually exclusive next states: progress, recoverable slip, fall."""
    require(type(save) is int and dc in (5, 15) and die in (0, 4), "invalid climb")
    passed = probability(check, dc, die)
    lost = 1 - probability(check, dc - 4, die)
    fall = lost * (1 - probability(Check(save), 10))
    again = 1 - passed - fall
    require(0 <= again < 1 and passed > 0, "needs a separate absorbing state")
    return passed, again, fall


def repeat(triple, limit=None):
    p, s, f = triple
    require(
        min(p, s, f) >= 0
        and p + s + f == 1
        and s < 1
        and (limit is None or type(limit) is int and limit >= 1),
        "unsupported retry model",
    )
    tail = F(0) if limit is None else s**limit
    return p * (1 - tail) / (p + f), tail, f * (1 - tail) / (p + f)


@cache
def team(party):
    result = []
    for dc in (15, 5):
        risk = [hazards(skill, save, dc) for skill, save in party]
        chances = [prod(repeat(r, n)[0] for r in risk) for n in (1, 2, None)]
        # E[retries * I(all made it)]; condition AFTER weighting builds.
        # Given eventual progress, a member's expected stalls are s/(1-s).
        waiting = chances[-1] * sum(s / (p + f) for p, s, f in risk)
        result.extend((*chances, chances[-1] ** 2, waiting))
    return result


def exact():
    cases = {}
    for mode, dc in zip(MODES, (15, 5)):
        for tag, adv, die in [
            ("alone", False, 0),
            ("guidance", False, 4),
            ("advantage", True, 0),
        ]:
            row = hazards(Check(-1, advantage=adv), -1, dc, die)
            p, s, f = row
            i = repeat(row)[0]
            cases[mode + "_" + tag] = {
                "made": str(p),
                "retry": str(s),
                "fall": str(f),
                "oneWithoutFall": str(i),
                "allFourNoFall": str(i**4),
                "eightNoFall": str(i**8),
                "undecidedAt32": str(s**32),
                "meanAttemptsUntilProgressOrFall": str(1 / (p + f)),
            }

    # One common hearing sample for a *group*, never 4 independent rolls
    # for four listeners or a dice check on every footstep.
    def heard(feet, unit):
        return str(
            F(
                sum((a + b) * unit >= feet for a, b in product(range(1, 7), repeat=2)),
                36,
            )
        )

    sounds = {
        str(d): {"quiet": heard(d, 5), "normal": heard(d, 10)}
        for d in [20, 40, 60, 80, 100, 120, 125]
    }
    return {"climb": cases, "hearing": sounds}


def actor(row, card):
    keys = ["key", "variant", "a", "f", "digest", "weight", "level"]
    require(all(row[k] == card[k] for k in keys) and card["level"] == 3, "wrong card")
    return Check(*row["actor"]["skills"]["Athletics"]), card["profile"]["save"][0]


def compare(cards, native):
    info = json.loads(entry.chain.RECEIPTS.read_bytes())["levels"][2]
    src = Path(cards).read_bytes()
    require(sha(src) == info["sha256"] and info["level"] == 3, "wrong saves")
    rows = entry.field.read_level(Path(native), info)
    pairs = list(zip(rows, map(json.loads, src.splitlines()), strict=True))
    # This single allied bard profile covers both builds for the skill AND
    # save. Check the join again: another feature can distinguish them.
    lookup = {
        (r["key"], r["variant"], r["f"], r["a"]): (actor(r, c), r["weight"])
        for r, c in pairs
    }
    groups = defaultdict(list)
    for tag, ref, other, slots in entry.field.arrangements(rows):
        guard, guide = ref["helpers"]
        support = tuple(Check(*m["skills"]["Athletics"]) for m in (guard, guide))
        require(support == (Check(5, trained=True), Check(1)), "helper changed")
        allies = [lookup[other["key"], "same", f, a] for f, a in slots]
        require(
            len({c for c, w in allies}) == 1
            and [list(q) for q in slots] == info["reference"][tag]["slots"],
            "allies require different save profiles",
        )
        mass = sum(F(str(w)) for c, w in allies)

        # No unlisted proficiency for support NPCs. Retain the inherited
        # save in the sensitivity check below.
        reference = lookup["Ref", "same", ref["f"], ref["a"]][0]
        for (key, variant, f, a), (seat, w) in lookup.items():
            if key == "Ref":
                continue
            require(a == 0, "split route")
            weight = mass * (F(str(w)) if w is not None else F(1))
            obs = []
            for guard_save in (3, reference[1]):
                shell = ((support[0], guard_save), (support[1], 1), allies[0][0])
                x = team((seat, *shell))
                y = team((reference, *shell))
                obs.extend(v for pair in zip(x, y, strict=True) for v in pair)
            groups[key, variant, "mixed" if tag == "mixed" else "bard"].append(
                (weight, obs)
            )
    table = [["key", "variant", "team", *COLUMNS, *["inherited_" + k for k in COLUMNS]]]
    for tag, values in sorted(groups.items()):
        table.append([*tag, *entry.field_report.weighted(values)])
    require(
        len({r[0] for r in table[1:]}) == info["subjects"]
        and len(table) - 1 == 2 * (info["subjects"] + 1),
        "lost a paired trajectory",
    )
    return entry.roles.table(table), info


def describe(data):
    import csv
    import io

    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))

    def read(r, k, prefix=""):
        return F(r[prefix + k + "_party"]) - F(r[prefix + k + "_replacement"])

    def sign(x):
        return (x > 0) - (x < 0)

    def stats(selected):
        summary = {}
        for mode in MODES:
            for measure in MEASURES[:-1]:
                key = mode + "_" + measure
                values = [read(r, key) for r in selected]
                summary[key] = {
                    "signs": dict(
                        Counter(
                            "gain" if v > 0 else "cost" if v < 0 else "equal"
                            for v in values
                        )
                    ),
                    "smallest": str(min(values)),
                    "largest": str(max(values)),
                    "changedHelperSign": sum(
                        sign(v) != sign(read(r, key, "inherited_"))
                        for v, r in zip(values, selected, strict=True)
                    ),
                }
        return summary

    def saved(row):
        def expected(s):
            return F(row["fixed_jointRetries_" + s]) / F(row["fixed_repeat_" + s])

        return expected("replacement") - expected("party")

    result = {}
    for team_name in ("mixed", "bard"):
        part = [r for r in rows if r["team"] == team_name]
        signs = Counter(
            (sign(read(r, "bare_repeat")), sign(read(r, "fixed_repeat"))) for r in part
        )
        formerly_better = [
            saved(r)
            for r in part
            if read(r, "bare_repeat") > 0 and read(r, "fixed_repeat") == 0
        ]
        result[team_name] = {
            "matchedCleanPassages": {
                "n": len(formerly_better),
                "fewer": sum(x > 0 for x in formerly_better),
                "minSaved": str(min(formerly_better, default=None)),
                "maxSaved": str(max(formerly_better, default=None)),
            },
            "n": len(part),
            "cells": stats(part),
            "changes": {
                str(a) + "," + str(b): v for (a, b), v in sorted(signs.items())
            },
        }
    return result
