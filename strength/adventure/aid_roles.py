"""Exact single-action Influence readings on the same level-10 sheets.

This cannot tell how many people got out or what was delivered that night.
"""

import argparse
import csv
import io
import json
from collections import defaultdict
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

from . import chain_checks as dice
from . import field_experiments as field
from . import field_report
from .decision_trials import table
from .field_profiles import require
from .live_pilot import ROOT, sha, write
from .school_receipts import ACTORS
from .validation import digest, encode

SKILLS = ("Persuasion", "Intimidation")
PLANS = ("self", "mean", "floor", "help")
TEAMS = ("mixed", "bard")
NATIVE = "1613f723418ded90e27631402b133d90d065c6f18cf794ba44a921f2bcb81660"


def voices(actor):
    skills = field.convert(actor)
    return tuple(skills[key] for key in SKILLS)


@lru_cache(8192)
def speaker(people, habit):
    """Choice uses known capabilities, no DC, hidden state, rolls or outcome."""
    require(habit in PLANS and len(people) == 4, "unknown speech assignment")
    options = []
    for seat, skills in enumerate(people[:1] if habit == "self" else people):
        for i, skill in enumerate(skills):
            helper = None
            if habit == "help" and not skill.advantage:
                helper = next(
                    (
                        j
                        for j, other in enumerate(people)
                        if j != seat and other[i].trained
                    ),
                    None,
                )
            typical = dice.expected(skill, helper is not None)
            floor = skill.modifier + skill.floor
            # On equal expected checks prefer the higher minimum. Keep a
            # helper's action free when it would not change either criterion.
            priority = (floor, typical) if habit == "floor" else (typical, floor)
            options.append((priority, helper is None, -seat, -i, helper))
    _, _, who, k, helper = max(options)
    return -who, -k, helper


@lru_cache(8192)
def one(people, habit):
    member, i, helper = speaker(people, habit)
    skill = people[member][i]
    assisted = helper is not None
    passed = dice.chance((skill, assisted), 12)
    require(
        sum((p for n, p in dice.faces(skill, assisted) if n >= 12), F(0)) == passed,
        "incorrect check",
    )
    # A completed request qualifies for the separate indoor response on
    # every face, including a failed one. Neither signal proves an exit.
    return passed, int(member == 0), int(helper == 0), int(helper is not None)


def render(native):
    source = json.loads(ACTORS.read_bytes())
    (info,) = [item for item in source["levels"] if item["level"] == 10]
    require(
        info["native"] == NATIVE and source["rankingEligible"] is False,
        "wrong level-10 cohort",
    )
    items = field.read_level(native, info)
    roster = {
        (r["key"], r["variant"], r["f"], r["a"]): r for r in items if r["key"] != "Ref"
    }
    require(
        len(roster) == len(items) - 1 == 3424 and all(k[3] == 0 for k in roster),
        "unknown selection mass",
    )
    observations = defaultdict(list)
    witness = []
    for tag, control, fourth, seats in field.arrangements(items):
        require(
            [list(t) for t in seats] == info["reference"][tag]["slots"],
            "different support composition",
        )
        team = "mixed" if tag == "mixed" else "bard"
        submass = (
            F(1)
            if tag == "mixed"
            else sum(
                F(str(roster["Bard", "same", family, alt]["weight"]))
                for family, alt in seats
            )
        )
        others = tuple(map(voices, (*control["helpers"], fourth["actor"])))
        require(
            all(s == (0, 1, False, False) for pair in others[:2] for s in pair),
            "companion changed",
        )
        replacement = (voices(control["actor"]), *others)
        ref = [one(replacement, mode) for mode in PLANS]
        for choice, row in roster.items():
            party = (voices(row["actor"]), *others)
            mass = submass * (
                F(str(row["weight"])) if row["weight"] is not None else F(1)
            )
            witness.append(
                [
                    tag,
                    choice,
                    str(mass),
                    [speaker(party, m) for m in PLANS],
                    [speaker(replacement, m) for m in PLANS],
                ]
            )
            values = tuple(
                x
                for mode, baseline in zip(PLANS, ref, strict=True)
                for x in (*one(party, mode), *baseline)
            )
            observations[(*choice[:2], team)].append((mass, values))
    lines = [
        [
            "key",
            "variant",
            "team",
            "plan",
            "check",
            "reference",
            "difference",
            "speaker",
            "helper",
            "helpUsed",
            "refSpeaker",
            "refHelper",
            "refHelpUsed",
        ]
    ]
    for key, samples in sorted(observations.items()):
        full = field_report.weighted(samples)
        for n, mode in enumerate(PLANS):
            a, b, c, d, e, f, g, h = full[n * 8 : n * 8 + 8]
            lines.append([*key, mode, a, e, a - e, b, c, d, f, g, h])
    return table(lines), digest(witness)


def summary(data, proof):
    records = {}
    for r in csv.DictReader(io.StringIO(data.decode("utf-8-sig"))):
        key = tuple(r[k] for k in ("key", "variant", "team", "plan"))
        require(
            key not in records and key[2] in TEAMS and key[3] in PLANS,
            "unexpected reading",
        )
        a, b, delta = map(F, (r["check"], r["reference"], r["difference"]))
        require(
            0 <= a <= 1 and 0 <= b <= 1 and delta == a - b,
            "uncertified speech difference",
        )
        for prefix in ("", "ref"):
            who, helper, paid = (
                F(r[prefix + k[0].upper() + k[1:] if prefix else k])
                for k in ("speaker", "helper", "helpUsed")
            )
            require(
                0 <= who <= 1
                and 0 <= helper <= paid <= 1
                and who + helper <= 1
                and (key[3] == "help" or not paid),
                "unbound assistant",
            )
        records[key] = (a, b, delta)
    routes = {t[:2] for t in records}
    require(
        len(routes) == 571
        and len({t[0] for t in routes}) == 570
        and len(records) == len(routes) * len(PLANS) * len(TEAMS),
        "incomplete roster",
    )
    counts = {}
    for t in TEAMS:
        for mode in PLANS:
            vals = [records[*k, t, mode] for k in routes]
            counts[t + "/" + mode] = {
                "higher": sum(a > b for a, b, _ in vals),
                "same": sum(a == b for a, b, _ in vals),
                "lower": sum(a < b for a, b, _ in vals),
                "certain": sum(a == 1 for a, b, _ in vals),
                "ref": sorted({str(b) for a, b, _ in vals}),
                "personalEdgeGone": sum(
                    records[*k, t, "self"][2] > 0 and records[*k, t, mode][2] == 0
                    for k in routes
                ),
            }
    return {
        "native": NATIVE,
        "choices": 3424,
        "subjects": 570,
        "routes": len(routes),
        "rankEligible": False,
        "sha256": sha(data),
        "assignment": proof,
        "plans": counts,
    }


def generate(native, folder):
    require(not folder.resolve().is_relative_to(ROOT), "external work directory")
    data, witness = render(native)
    stats = summary(data, witness)
    write(folder / "voices.csv", data)
    write(folder / "voices.json", encode(stats))
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("native", type=Path)
    parser.add_argument("folder", type=Path)
    arg = parser.parse_args()
    print(generate(arg.native, arg.folder)["plans"])
