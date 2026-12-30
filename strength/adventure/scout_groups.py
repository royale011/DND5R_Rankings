"""Exact scope test. The party has arrived unhurt. No combat or quest credit."""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from functools import cache
from itertools import product
from math import prod
from pathlib import Path

from strength.adventure import current_openings as cards
from strength.adventure import (
    giant_posts,
    local_mix,
    road_audit,
    steading_choices,
    watch_cycle,
)
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/scout-groups-20261227"
FIELDS = ("Stealth", "Perception", "Investigation")
TRIALS = ("Hide", "Search wall", "Search floor", "Study barrel image")
ROSTERS = (26, 52, 143, 286)


def tags(t):
    return tuple(
        (
            t["skill"][cards.index.SKILLS.index(name)],
            t["rogue"] >= 7 and name in t["trained"],
        )
        for name in FIELDS
    )


@cache
def die(mod, floor, dc):
    require(
        type(mod) is int and type(floor) is bool and type(dc) is int,
        "undeclared modifier",
    )
    return F(sum(max(10 if floor else 1, j) + mod >= dc for j in range(1, 21)), 20)


@cache
def tests(projection):
    # An initial pass without spells, items or optional redos, even for
    # Hide. Each room has a different check. No re-roll at the same wall.
    return tuple(
        die(*projection[FIELDS.index(road_audit.TESTS[k][0])], road_audit.TESTS[k][1])
        for k in TRIALS
    )


def aptitude(profile):
    # Expected check total in quarter-points, before the scout sees a DC.
    # Reliable Talent raises an eligible d20 mean from 10.5 to 12.75.
    return sum(4 * mod + 9 * int(floor) for mod, floor in profile)


@cache
def team(group):
    highest = max(aptitude(v) for v in group)
    choices = [v for v in group if aptitude(v) == highest]
    return sum(prod(tests(v)) for v in choices) / len(choices)


def project(source):
    roster = {}
    classes = {}
    people = set()
    counts = Counter()
    for name, role, level, variant, sets in cards.records(source, 11):
        key = name, variant
        distinct = Counter()
        for mass, (card,) in sets:
            profile = tags(card)
            w = local_mix.published(mass)
            distinct[profile] += w
            if name != "Ref":
                counts["cards"] += 1
                counts["listsHand"] += int("Mage Hand" in card["known"])
                people.add(digest({k: v for k, v in card.items() if k != "proof"}))
                if name in watch_cycle.teams.CLASSES:
                    counts["baseCards"] += 1
                    counts["baseListed"] += int("Mage Hand" in card["known"])
        require(
            sum(distinct.values()) == 1 and key not in roster and level == 11,
            "missing roster",
        )
        roster[key] = tuple(sorted(distinct.items()))
        classes[key] = role
    require(len(roster) == 548 and counts["cards"] == 3403, "unexpected eleventh level")
    counts["differentSheets"] = len(people)
    return roster, classes, counts


def companions(roster):
    teams = {}
    for trio in sorted(watch_cycle.teams.TRIOS):
        joint = Counter()
        for choices in product(*(roster[k, ""] for k in trio)):
            members, masses = zip(*choices, strict=True)
            joint[tuple(sorted(members))] += prod(masses)
        require(sum(joint.values()) == 1, "trio weights")
        teams[trio] = tuple(sorted(joint.items()))
    require(len(teams) == 286, "incomplete rotation")
    return teams


def mix_roster(roster, classes):
    panels = companions(roster)

    @cache
    def outcome(own, trio):
        return sum(
            w * team(tuple(sorted((*partners, own)))) for partners, w in panels[trio]
        )

    @cache
    def crew(distribution, trio):
        return sum(w * outcome(profile, trio) for profile, w in distribution)

    rows = []
    reserve = roster["Ref", ""]
    one = watch_cycle.sequence(watch_cycle.BATCHES[0])
    base = {t: crew(reserve, t) for t in one}
    for key, distributions in sorted(roster.items()):
        k, variant = key
        if k == "Ref":
            continue
        actual = {t: crew(distributions, t) for t in one}
        simple = sum(w * prod(tests(form)) for form, w in distributions)
        means = {
            n: sum((actual[t] - base[t] for t in one[:n]), F()) / n for n in ROSTERS
        }
        rows.append(
            {
                "identity": k,
                "role": classes[key],
                "variant": variant,
                "forms": len(distributions),
                "alone": simple,
                "party": sum(actual.values(), F()) / 286,
                "control": sum(base.values(), F()) / 286,
                **{"net" + str(n): m for n, m in means.items()},
                "rankEligible": False,
            }
        )
    return rows, len({p for group in panels.values() for p, _ in group})


def summary(rows):
    report = []
    for n in ROSTERS:
        errs = [abs(v["net" + str(n)] - v["net286"]) for v in rows]
        exact = [v["net286"] for v in rows]
        approx = [v["net" + str(n)] for v in rows]
        require(
            all(q["party"] - q["control"] == q["net286"] for q in rows), "wrong sign"
        )
        opposite = sum(x * y < 0 for x, y in zip(exact, approx, strict=True))
        report.append(
            {
                "trios": n,
                "routes": len(rows),
                "medianError": sorted(errs)[len(errs) // 2],
                "maxError": max(errs),
                "abovePoint": sum(x > F(1, 100) for x in errs),
                "opposite": opposite,
                "missed": sum(
                    x != 0 and not y for x, y in zip(exact, approx, strict=True)
                ),
                "rankEligible": False,
            }
        )
    return report


def build(source=None, out=None):
    cards.build()
    proof = {
        "code": sha(Path(__file__).read_bytes()),
        "inputs": sha((cards.PUBLIC / "evidence.json").read_bytes()),
        "trials": digest([road_audit.TESTS[z] for z in TRIALS]),
        "schedule": digest(watch_cycle.sequence(watch_cycle.BATCHES[0])),
        "nativeChoices": digest(steading_choices.CANTRIPS),
        "post": sha((giant_posts.PUBLIC / "evidence.json").read_bytes()),
        "rankEligible": False,
    }
    if source is None:
        old = json.loads((PUBLIC / "evidence.json").read_bytes())
        checks = old.pop("files")
        old.pop("counts")
        require(old == proof, "new opening")
        for (f, n, h), (name, size) in zip(
            checks, (("roles.csv.gz", 547), ("coverage.csv", 4)), strict=True
        ):
            require(
                f == name
                and n == len(data(PUBLIC / f)) == size
                and h == sha((PUBLIC / f).read_bytes()),
                "changed skill panel",
            )
        return
    require(
        out is not None
        and not out.exists()
        and all(not v.resolve().is_relative_to(ROOT.resolve()) for v in (source, out)),
        "outside checkout",
    )
    roster, classes, counts = project(source)
    team.cache_clear()
    rows, num = mix_roster(roster, classes)
    counts.update(
        signatures=len({q for block in roster.values() for q, _ in block}),
        groupedTrios=num,
        jointReads=team.cache_info().misses,
    )
    evidence = summary(rows)
    proof["counts"] = dict(counts)
    out.mkdir()
    proof["files"] = [
        save(out, "roles", rows, compress=True),
        save(out, "coverage", evidence),
    ]
    (out / "evidence.json").write_bytes(encode(proof))
    print(proof["counts"], flush=True)


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
