"""Capacity to reach ONE observable injury on the first own turn.
No assumption of an age, competency or support rate from party level.
"""

import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import combinations, permutations, product
from pathlib import Path

from ..storage import ROOT
from .chain_catalog import require
from .chapter_hands import EXTRA, full_vocabulary, options, patch
from .decision_policy import boundaries
from .rally_knowledge import ETA, Ally, partner
from .validation import digest

CORE = (
    "Artificer",
    "Barbarian",
    "Bard",
    "Cleric",
    "Druid",
    "Fighter",
    "Monk",
    "Paladin",
    "Ranger",
    "Rogue",
    "Sorcerer",
    "Warlock",
    "Wizard",
)
TIERS = (range(1, 5), range(5, 11), range(11, 17), range(17, 21))
HABITS = ("common", "familiar", "rehearsed")


def aide(p):
    # One adjacent ally after coming up the well. No race, subclass,
    # off-sheet bonus, aid from the target or simultaneous second action.
    cls, level = p["cls"], p["level"]
    known = set(p["known"]) - set(p["free"]) - set(p["arcanum"])

    def can(name, n):
        return name in known and any(p["slots"][n - 1 :])

    return Ally(
        -1,
        p["speed"],
        cls == "Ranger" and level >= 6,
        cls in ("Monk", "Rogue") and level >= 2,
        can("Healing Word", 1) or can("Mass Healing Word", 3),
        can("Cure Wounds", 1) or can("Heal", 6),
        cls == "Paladin" and bool(p["lay"]),
        True,
        False,
        True,
        p["hp"],
    )


def profiles():
    result = {}
    with full_vocabulary() as stack, patch.dict(stack[2].inputs.SKILLS, EXTRA):
        for level in range(1, 21):
            jobs = {}
            for name in CORE:
                records = []
                cards = options(name, level, 0, 0)
                for cost, (profile,) in cards:
                    require(
                        profile["level"] == level and profile["cls"] == name and not profile["short"],
                        "wrong shelf",
                    )
                    if name == "Paladin":
                        require(profile["lay"], "missing touch")
                    if name == "Ranger" and level >= 6:
                        require(profile["speed"] >= 40, "check armor")
                    weight = F(str(cost)).limit_denominator(10**8)
                    records.append([str(weight), digest(profile), list(vars(aide(profile)).values())])
                require(sum(F(row[0]) for row in records) == 1, "missing mass")
                jobs[name] = records
            result[str(level)] = jobs
    return result


def rates(rows):
    import dataclasses
    from functools import lru_cache

    @lru_cache(None)
    def actions(team):
        offsets = {i: 0 for i in range(1, 4)}
        picked = [partner(team, 0, h, offsets) for h in HABITS]
        return tuple(
            (int(bool(a)), int(bool(a) and ETA(a, 0) == 1), int(bool(a) and ETA(a, 0, prone=True) == 1))
            for a in picked
        )

    for level in range(1, 21):
        jobs = rows[str(level)]
        require(set(jobs) == set(CORE), "incomplete roster")
        menus = defaultdict(Counter)
        for name, variants in jobs.items():
            for weight, fingerprint, fields in variants:
                menus[name][Ally(*fields)] += F(weight)
            require(sum(menus[name].values()) == 1, "reweighted choice")
        combined = [Counter() for h in HABITS]
        for trio in combinations(CORE, 3):
            for sample in product(*(menus[key].items() for key in trio)):
                # Seating is used only to resolve actual ties. Enumerating
                # all six orders prevents an alphabetical class advantage.
                mass = sample[0][1] * sample[1][1] * sample[2][1] / 6
                for order in permutations(sample):
                    actors = tuple(dataclasses.replace(p, seat=i) for i, (p, _) in enumerate(order, 1))
                    for j, (has, fast, slip) in enumerate(actions(actors)):
                        combined[j].update(mass=mass, able=mass * has, normal=mass * fast, prone=mass * slip)
        for j, values in enumerate(combined):
            require(
                values["mass"] == 286 and 0 <= values["prone"] <= values["normal"] <= values["able"] <= 286,
                "bad window",
            )
            yield {
                "level": level,
                "habit": HABITS[j],
                "n": 286,
                **{key: values[key] / 286 for key in ("able", "normal", "prone")},
            }


def summary(profiles, tables):
    values = {}
    for r in rates(profiles):
        values[r["level"], r["habit"]] = r
        tables["levels"].append({k: float(v) * 100 if isinstance(v, F) else v for k, v in r.items()})
    for metric in ("normal", "prone"):
        for advanced in HABITS[1:]:
            pairs = []
            for tier, levels in enumerate(TIERS, 1):
                avg = tuple(
                    sum(values[l, h][metric] for l in levels) / len(levels) for h in ("common", advanced)
                )
                pairs.append(tuple(v / 4 for v in avg))
                tables["tiers"].append(
                    {
                        "tier": tier,
                        "metric": metric,
                        "habit": advanced,
                        "common": float(avg[0] * 100),
                        "prepared": float(avg[1] * 100),
                        "difference": float((avg[1] - avg[0]) * 100),
                    }
                )
            for k, value in zip(("0000", "0001", "0011", "0111", "1111"), boundaries(pairs), strict=True):
                tables["limits"].append(
                    {
                        "metric": metric,
                        "habit": advanced,
                        "switch": k,
                        "rate": float(100 * value),
                        "numerator": value.numerator,
                        "denominator": value.denominator,
                    }
                )


if __name__ == "__main__":
    path = Path(sys.argv[1])
    require(not path.exists() and not path.resolve().is_relative_to(ROOT.resolve()), "new external receipt")
    data = profiles()
    path.write_text(json.dumps(data, separators=(",", ":"), sort_keys=True))
    print(digest(data), sum(len(v) for x in data.values() for v in x.values()), flush=True)
    t = defaultdict(list)
    summary(data, t)
    for r in t["tiers"][:4]:
        print(r)
