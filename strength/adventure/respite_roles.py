"""After the jobs have been identified, compare one attempt by each of four people.

This is a conditional division-of-labour check. It cannot stand in for actual
movement, spells, retries, recruitment, fire outcomes or a full paired day.
"""

import argparse
import json
from collections import defaultdict
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path

from . import field_experiments as field, field_report, storm_edition
from .decision_trials import table
from .field_profiles import require
from .live_pilot import HERE, sha, write
from .respite_assignment import choose, outcomes
from .school_receipts import ACTORS
from .validation import encode, digest

SKILLS = ("Athletics", "Persuasion", "Intimidation")
HABITS = ("quick", "compare")
CHECKS = ("rally", "beam", "kitchen", "all")
PLANS = tuple((n, h) for n in (0, 1, 2) for h in HABITS)


def card(actor):
    s = field.convert(actor)
    return tuple(s[k] for k in SKILLS)


@lru_cache(8192)
def allocate(people, bars, habit):
    plan = choose(people, bars, habit)
    return outcomes(people, plan), plan


def summary(rows, info):
    options = {
        (r["key"], r["variant"], r["f"], r["a"]): r for r in rows if r["key"] != "Ref"
    }
    require(
        len(options) == len(rows) - 1 and all(k[3] == 0 for k in options),
        "ambiguous alternative",
    )
    seen = set()
    piles = defaultdict(list)
    witness = []
    for tag, ref, peer, slots in field.arrangements(rows):
        require(
            tag not in seen
            and [list(pair) for pair in slots] == info["reference"][tag]["slots"],
            "changed supporting cards",
        )
        seen.add(tag)
        team = "mixed" if tag == "mixed" else "bard"
        mass = (
            F(1)
            if team == "mixed"
            else sum(F(str(options["Bard", "same", f, a]["weight"])) for f, a in slots)
        )
        others = tuple(map(card, (*ref["helpers"], peer["actor"])))
        control = (card(ref["actor"]), *others)
        baseline = [allocate(control, *p) for p in PLANS]
        witness.append((tag, "Ref", mass, control, tuple(plan for _, plan in baseline)))
        for key, person in options.items():
            group = key[:2]
            party = (card(person["actor"]), *others)
            weight = mass * (
                F(str(person["weight"])) if person["weight"] is not None else F(1)
            )
            measurements = [allocate(party, *p) for p in PLANS]
            witness.append(
                (tag, key, weight, party, tuple(plan for _, plan in measurements))
            )
            flattened = tuple(
                val
                for (a, _), (r, _) in zip(measurements, baseline, strict=True)
                for val in (*a, *r)
            )
            piles[group + (team,)].append((weight, flattened))
    require(seen == set(info["reference"]), "incomplete supports")
    header = [
        "key",
        "variant",
        "team",
        "crowbars",
        "habit",
        *[f"{k}-{arm}" for arm in ["actor", "ref"] for k in CHECKS],
        "netAll",
    ]
    lines = [header]
    scores = {}
    for key, samples in sorted(piles.items()):
        merged = field_report.weighted(samples)
        for index, condition in enumerate(PLANS):
            block = merged[8 * index : 8 * (index + 1)]
            require(
                len(block) == 8 and all(0 <= n <= 1 for n in block),
                "bad exact outcomes",
            )
            net = block[3] - block[7]
            scores[key + condition] = (block[3], block[7], net)
            lines.append([*key, *condition, *block, net])
    identities = {k[:2] for k in piles}
    require(len(piles) == len(identities) * 2, "missing paired team")
    rolls = {}
    for team in ["mixed", "bard", "equal"]:
        for n in (0, 1, 2):

            def read(k, h):
                tags = ("mixed", "bard") if team == "equal" else (team,)
                return tuple(
                    sum(scores[(*k, t, n, h)][i] for t in tags) / len(tags)
                    for i in range(3)
                )

            pairs = [(read(k, "quick"), read(k, "compare")) for k in sorted(identities)]
            rolls[team + "/" + str(n)] = dict(
                n=len(pairs),
                partyUp=sum(a[0] < b[0] for a, b in pairs),
                partyDown=sum(a[0] > b[0] for a, b in pairs),
                changeUp=sum(a[2] < b[2] for a, b in pairs),
                changeDown=sum(a[2] > b[2] for a, b in pairs),
                opposite=sum((a[0] - b[0]) * (a[2] - b[2]) < 0 for a, b in pairs),
                signReversal=sum(a[2] * b[2] < 0 for a, b in pairs),
            )
    return table(lines), dict(
        cases=rolls,
        entries=len(lines) - 1,
        identities=len({k[0] for k in identities}),
        routes=len(identities),
        allocations=len(witness) * len(PLANS),
        witnesses=digest([(*r[:2], str(r[2]), *r[3:]) for r in witness]),
    )


def render(native):
    auth = json.loads(ACTORS.read_bytes())
    (info,) = [v for v in auth["levels"] if v["level"] == 10]
    require(
        auth["rankingEligible"] is False
        and info["native"]
        == "1613f723418ded90e27631402b133d90d065c6f18cf794ba44a921f2bcb81660",
        "changed roster",
    )
    rows = field.read_level(native, info)
    spells = storm_edition.rules()
    source = {
        name: {k: spells[name][k] for k in ["ref", "sha256"]}
        for name in ["fire", "beam", "kitchen", "bartender", "Crowbar"]
    }
    data, stats = summary(rows, info)
    return data, dict(
        rankEligible=False,
        native=info["native"],
        source=source,
        options=info["options"],
        sha256=sha(data),
        implementation={
            n: sha((HERE / n).read_bytes())
            for n in [
                "respite_assignment.py",
                "respite_roles.py",
                "field_challenges.py",
                "chain_checks.py",
            ]
        },
        **stats,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("native", type=Path)
    p.add_argument("work", type=Path)
    args = p.parse_args()
    require(not args.work.exists(), "new output required")
    data, report = render(args.native)
    write(args.work / "roles.csv", data)
    write(args.work / "roles.json", encode(report))
