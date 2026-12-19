"""Conditional 7th- and 8th-level checks. No whole-day or campaign ranking."""

import argparse
import csv
import io
import json
from collections import Counter, defaultdict
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

from . import chain_catalog as sources
from . import field_challenges as checks
from . import field_experiments as field
from . import field_report
from .chain_catalog import require
from .live_pilot import ROOT, encode, sha, write

RECEIPTS = ROOT / "docs/work-notes/adventure-policy-evidence/teams-20261213/proof.json"
WARDS = ("bothDisabled", "outerAlarm", "innerAlarm", "stopped")
DIG = ("first", "second", "third", "stillBuried")
PERSONAL = {"selfEscape", "first", "second", "third", "stillBuried"}


@lru_cache(None)
def faces(skill, assisted):
    """Weights on the actual totals. Advantage never stacks."""
    single = range(1, 21)
    totals = Counter(
        max(a, b, skill.floor) + skill.modifier
        for a in single
        for b in (single if skill.advantage or assisted else (a,))
    )
    return tuple((v, F(n, totals.total())) for v, n in sorted(totals.items()))


@lru_cache(None)
def expected(skill, assisted):
    return sum(v * p for v, p in faces(skill, assisted))


def assign(party, skills, helpers, *, prefer_modifier=False):
    # No threshold, hidden second rune, world flag or dice are sent to the
    # chooser. Break ties by preserving an ally's action, then by seat order.
    options = []
    for i, actor in enumerate(party):
        for key in skills:
            skill = actor[key]
            aide = next(
                (
                    j
                    for j, other in enumerate(party)
                    if helpers and j != i and other[key].trained and not skill.advantage
                ),
                None,
            )
            helped = aide is not None
            value = expected(skill, helped)
            order = (skill.modifier, value) if prefer_modifier else (value,)
            options.append((order, not helped, -i, key, skill, aide))
    _, _, seat, key, skill, aide = max(options)
    return skill, aide is not None, -seat, key, aide


def chance(plan, dc):
    skill, helped = plan[:2]
    return checks.probability(skill, dc, help_action=helped)


def guard(plan, cash):
    require(type(cash) is int and cash >= 0, "missing party purse")
    paid = 10 if cash >= 10 else 0
    dc = 7 if paid else 12
    # One roll. A detailed answer is also a basic success.
    basic, extra = chance(plan, dc), chance(plan, dc + 5)
    return {"cost": paid, "left": cash - paid, "lost": 1 - basic, "basicOnly": basic - extra, "extra": extra}


def wards(spot, disarm):
    # The party plans to remove the diadem. If a visible rune resists the
    # single attempt, stop. An undetected rune is left armed. Only actual
    # success against the first one lowers the second DC.
    outer, both = chance(spot, 15), chance(spot, 20)
    first, second = chance(disarm, 18), chance(disarm, 13)
    severe1, severe2 = 1 - chance(disarm, 14), 1 - chance(disarm, 9)
    win = both * first * second
    loud = 1 - outer + outer * severe1
    silent = (outer - both) * first + both * first * severe2
    stop = outer * (1 - first - severe1) + both * first * (1 - second - severe2)
    require(
        win + loud + silent + stop == 1 and min(win, loud, silent, stop) >= 0, "non-exclusive alarm outcomes"
    )
    return dict(zip(WARDS, (win, loud, silent, stop), strict=True))


@lru_cache(None)
def independently_check(spot, disarm):
    """A second calculation follows the individual roll branches, not the products."""
    one, two = faces(*spot), faces(*disarm)
    discovery = Counter()
    for result, p in one:
        discovery[2 if result >= 20 else int(result >= 15)] += p
    outcomes = Counter()
    for detected, a in discovery.items():
        if not detected:
            outcomes["outerAlarm"] += a
            continue
        for outer, b in two:
            if outer < 18:
                outcomes["outerAlarm" if outer <= 13 else "stopped"] += a * b
            elif detected == 1:
                outcomes["innerAlarm"] += a * b
            else:
                for inner, c in two:
                    key = "bothDisabled" if inner >= 13 else "innerAlarm" if inner <= 8 else "stopped"
                    outcomes[key] += a * b * c
    require(all(outcomes[k] == v for k, v in wards(spot, disarm).items()), "branch enumeration mismatch")
    return True


def dig(p):
    require(0 <= p <= 1, "invalid check")
    bad = 1 - p
    return dict(zip(DIG, (p, bad * p, bad**2 * p, bad**3), strict=True))


def stairs(speed, rounds=6, distance=200):
    """Optimistic, uninterrupted stair descent. Does not settle NPC survival."""
    require(min(speed, rounds, distance) > 0, "invalid route")
    needed = distance * 2
    capacity = speed * 2
    return {
        "speed": speed,
        "rounds": rounds,
        "path": distance,
        "cost": needed,
        "minimumTurns": (needed + capacity - 1) // capacity,
        "remainingFeet": max(0, needed - capacity * rounds) // 2,
    }


def evaluate(level, party, helpers, prefer_modifier=False):
    def plan(*skills):
        return assign(party, skills, helpers, prefer_modifier=prefer_modifier)

    if level == 7:
        speaker = plan("Persuasion")
        no = guard(speaker, 0)
        paid = guard(speaker, 10)
        spot, arcana = plan("Perception"), plan("Arcana")
        independently_check(spot[:2], arcana[:2])
        return {
            "guardLayout": 1 - no["lost"],
            "guardExtra": no["extra"],
            "paidLayout": 1 - paid["lost"],
            "paidExtra": paid["extra"],
            "outerSeen": chance(spot, 15),
            "bothSeen": chance(spot, 20),
            **wards(spot, arcana),
        }
    require(level == 8, "unreviewed chapter")
    # The buried character must act personally. Another free and capable
    # creature can spend a minute freeing them without making this check.
    actor = party[0]["Athletics"]
    own = dig(checks.probability(actor, 16))
    return {
        "watchers": chance(plan("Persuasion", "Intimidation"), 14),
        "carving": chance(plan("Investigation"), 16),
        "selfEscape": 1 - own["stillBuried"],
        **own,
    }


def team_table(level, rows, info, helpers, prefer_modifier=False):
    source = {(r["key"], r["variant"], r["f"], r["a"]): r for r in rows if r["key"] != "Ref"}
    samples = defaultdict(list)
    fourths = set()
    for arm, ref, peer, slots in field.arrangements(rows):
        fourths.add(arm)
        require([list(s) for s in slots] == info["reference"][arm]["slots"], "changed support options")
        name = "mixed" if arm == "mixed" else "bard"
        mass = (
            F(1) if name == "mixed" else sum(F(str(source["Bard", "same", f, a]["weight"])) for f, a in slots)
        )
        others = [field.convert(actor) for actor in [*ref["helpers"], peer["actor"]]]
        baseline = evaluate(level, [field.convert(ref["actor"]), *others], helpers, prefer_modifier)
        for (key, variant, _, a), row in source.items():
            require(a == 0, "unweighted branch")
            actor = field.convert(row["actor"])
            actual = evaluate(level, [actor, *others], helpers, prefer_modifier)
            solo = evaluate(level, [actor], False, prefer_modifier)
            weight = F(str(row["weight"])) if row["weight"] is not None else F(1)
            for target, p in actual.items():
                if target in PERSONAL:
                    require(p == solo[target], "team entered a personal check")
                samples[key, variant, name, target].append(
                    (weight * mass, (p, baseline[target], solo[target]))
                )
    require(fourths == set(info["reference"]), "missing supporter")
    result = []
    for (key, variant, team, target), sample in sorted(samples.items()):
        current, baseline, solo = field_report.weighted(sample)
        personal = target in PERSONAL
        result.append(
            (
                key,
                variant,
                team,
                target,
                "individual" if personal else "team",
                current,
                baseline,
                current if personal else current - baseline,
                solo,
            )
        )
    return result


def level_table(native, info):
    level = info["level"]
    rows = field.read_level(native, info)
    table = team_table(level, rows, info, True)
    single = team_table(level, rows, info, False)
    by_modifier = team_table(level, rows, info, True, True)
    text = io.StringIO(newline="")
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(
        (
            "key",
            "variant",
            "team",
            "outcome",
            "owner",
            "actual",
            "reference",
            "primary",
            "alone",
            "withoutHelp",
            "referenceWithoutHelp",
            "primaryWithoutHelp",
            "byModifier",
            "referenceByModifier",
            "primaryByModifier",
            "aloneByModifier",
        )
    )
    groups = defaultdict(Counter)
    for r, q, m in zip(table, single, by_modifier, strict=True):
        require(r[:5] == q[:5] == m[:5] and r[8] == q[8], "unpaired control")
        writer.writerow([*r, *q[5:8], *m[5:]])
        counts = groups[r[2] + "/" + r[3]]
        counts["rows"] += 1
        counts["positive"] += int(r[7] > 0)
        counts["negative"] += int(r[7] < 0)
        counts["equal"] += int(r[7] == 0)
        counts["changedWithHelp"] += int(r[7] != q[7])
        counts["changedByModifier"] += int(r[7] != m[7])
        counts["flippedByModifier"] += int(r[7] * m[7] < 0)
        counts["modifierNegative"] += int(m[7] < 0)
    data = text.getvalue().encode("utf-8-sig")
    keys = {(r[0], r[1]) for r in table}
    require(all(c["rows"] == len(keys) for c in groups.values()), "incomplete results")
    return data, {
        "subjects": info["subjects"],
        "routes": len(keys),
        "source": info["native"],
        "sha256": sha(data),
        "counts": dict(groups),
    }


def build(native, out):
    require(not out.exists() and not out.is_relative_to(ROOT), "new external output directory required")
    chapters = sources.catalog()
    facts = sources.source_facts()
    speed = facts["dwarf"]["apply"]["_root"]["speed"]["walk"]
    npc = stairs(speed)
    data = json.loads(RECEIPTS.read_bytes())
    out.mkdir(parents=True)
    write(out / "chapters.csv", sources.table())
    report = {
        "rankEligible": False,
        "scope": "conditional checks only",
        "levels": {},
        "Tonalli": npc,
        "chapters": len(chapters),
        "areas": sha(sources.SHORTLIST.read_bytes()),
        "sources": sha(sources.PINS.read_bytes()),
        "actorSource": sha(RECEIPTS.read_bytes()),
        "scripts": {
            p.name: sha(p.read_bytes())
            for p in (
                Path(__file__),
                Path(sources.__file__),
                Path(field.__file__),
                Path(checks.__file__),
                Path(field_report.__file__),
            )
        },
    }
    for level in (7, 8):
        (info,) = [i for i in data["levels"] if i["level"] == level]
        table, summary = level_table(native, info)
        report["levels"][str(level)] = summary
        write(out / f"L{level:02}.csv", table)
    write(out / "chains.json", encode(report) + b"\n")
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--native", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    print(json.dumps(build(args.native, args.out.resolve()), ensure_ascii=False))
