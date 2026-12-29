"""Read-only check of the 2026-12-26 level-7 mine subproblem, Python 3.10+.

Run with: python3 -IB audit_mine.py /path/to/DND5R_Rankings
Only the four published files under docs/work-notes/mine-groups-20261226
are read. The check covers the conditional ten probabilities and the 25
trio statistics. Counts are evaluations, not timings or complete adventures.
"""

import csv
import gzip
import json
import math
import sys
from collections import Counter
from fractions import Fraction
from functools import cache
from itertools import combinations, product
from pathlib import Path

METRICS = [
    "noticed",
    "take",
    "pass",
    "verified",
    "direct",
    "early",
    "returned",
    "follow",
    "late",
    "mixed",
]
CLASSES = [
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
]
BASE = ("Ref", "replacement", "")
SCALE = 12 * 20**6


def check(condition, detail):
    if not condition:
        raise ValueError(detail)


def card(raw):
    skills, speed, swift, dex = raw[:4], *raw[4:]
    check(not any(s[2] for s in skills), "unexpected advantage")
    return tuple((s[0], s[1]) for s in skills), speed, swift, dex


def deck(rows):
    weights = [Fraction(w) for raw, w in rows]
    check(min(weights) > 0 and sum(weights) == 1, "invalid weights")
    d = math.lcm(*(w.denominator for w in weights))
    return d, tuple((card(raw), int(d * w)) for (raw, _), w in zip(rows, weights))


def fixed(dex):
    # Guard and guide, in that order. Only the four tested checks are read.
    skills = (1, 0, 0, 2) if dex == 2 else (5, 0, 0, 3)
    return 1, (((tuple((x, 1) for x in skills), 30, False, dex), 1),)


@cache
def dice(check_pair):
    mod, floor = check_pair
    return tuple(max(i, floor) + mod for i in range(1, 21))


def priority(c):
    return sum(dice(c)), min(dice(c))


@cache
def offer(person, scene):
    (eye, speak, press, hand), speed, swift, dex = person
    feet, bonus, dash, trip = scene
    move = speed * (1 + int(swift and bonus))
    mobility = (move, speed, dex if trip else 0)
    distance = move + speed * dash
    reach = distance >= feet
    available = sum(
        distance >= feet + (speed // 2 if trip and roll + dex < 16 else 0)
        for roll in range(1, 21)
    )
    speaker = max((speak, press), key=priority)
    proof = 400 - sum(x < 14 for x in dice(speaker)) ** 2
    noticed = 14 * sum(x >= 12 for x in dice(eye))
    late = sum(x >= 14 for x in dice(hand))
    return (
        (priority(eye), mobility),
        (priority(speaker), proof),
        (noticed, available, late),
        reach,
    )


def helpers(crew):
    # Only these consequences can be observed by the visitor to this scene.
    # Keep the number of tied leads, and the backup when each one is leading.
    def runner(skip):
        winner = max(
            (x for i, x in enumerate(crew) if i != skip), key=lambda x: x[0][1]
        )
        return winner[0][1], winner[3]

    top = max(x[0] for x in crew)
    speaker = max((x[1] for x in crew), key=lambda y: y[0])
    branches = tuple(
        sorted((x[2], runner(i)) for i, x in enumerate(crew) if x[0] == top)
    )
    return top, speaker, runner(None)[1], branches


def mix(decks, scene, pool):
    den = math.prod(d for d, _ in decks)
    rows = Counter()
    for trio in product(*(cards for _, cards in decks)):
        key = helpers(tuple(offer(p, scene) for p, w in trio))
        rows[pool.setdefault(key, len(pool))] += math.prod(w for p, w in trio)
    return tuple(sorted((i, Fraction(w, den)) for i, w in rows.items()))


@cache
def outcomes(actor, line):
    (rank, talk, effects, reach), (lead, speaker, aid, ties) = actor, line
    proof = max((talk, speaker), key=lambda x: x[0])[1]
    choices = [(effects, aid)] if rank >= lead else []
    if rank <= lead:
        for eff, (mob, backup) in ties:
            choices.append((eff, reach if rank[1] >= mob else backup))
    total = [0] * 10
    for (seen, can_move, late), backup in choices:
        # All pickup quantities use denominator 20^4, including the late roll.
        notice = seen * 400
        take = seen * can_move * 20
        pair = notice if backup else take
        back = seen * 20 * late
        follow = pair + (notice - pair) // 20 * late
        values = (
            notice * 400,
            take * 400,
            pair * 400,
            proof * 20**4,
            take * proof,
            pair * proof,
            back * 400,
            follow * 400,
            back * proof,
            follow * proof,
        )
        for j, v in enumerate(values):
            total[j] += v * (12 // len(choices))
    return tuple(total)


def stats(x, ref):
    a, b = x[2] - x[1], ref[2] - ref[1]
    return tuple(z for v, w in zip(x, ref) for z in (v > w, v < w)) + (
        x[1] < ref[1] and x[2] >= ref[2],
        x[0] > ref[0] and x[1] < ref[1],
        x[1] > ref[1] and x[3] == ref[3],
        a > 0,
        a > 0 and a < b,
    )


def audit(root):
    folder = root / "docs/work-notes/mine-groups-20261226"
    roster = {
        tuple(k): deck(v)
        for k, v in json.loads((folder / "projections.json").read_bytes())
    }
    check(len(roster) == 566, "unsupported roster")
    with (folder / "roster.csv").open(encoding="utf-8-sig") as src:
        ids = {
            (x["identity"], x["role"], x["variant"]): int(x["profile"])
            for x in csv.DictReader(src)
        }
    profiles = {ids[k]: v for k, v in roster.items()}
    check(all(profiles[ids[k]] == v for k, v in roster.items()), "ambiguous profile")

    def base(who):
        return roster[(who, "base", "")]

    fixed_teams = [(fixed(2), fixed(3), p) for p in (roster[BASE], base("Bard"))]
    teams = fixed_teams + list(combinations(map(base, CLASSES), 3))
    lines = sum(math.prod(len(v) for _, v in t) for t in teams)
    scenes = {}
    with gzip.open(folder / "routes.csv.gz", "rt", encoding="utf-8-sig") as src:
        routes = list(csv.DictReader(src))
    for r in routes:
        k = r["case"]
        s = (int(r["feet"]), k != "spentBonus", k == "dash", k == "observerFalls")
        check(scenes.setdefault((r["mode"], k), s) == s, "scene changed")
    result = {}
    details = {}
    calls = previous = 0
    for s in sorted(set(scenes.values())):
        outcomes.cache_clear()
        pool = {}
        forms = [mix(t, s, pool) for t in teams]
        index = list(pool)
        people = {offer(c, s) for _, cards in profiles.values() for c, _ in cards}
        previous += len(people) * lines
        frequencies = Counter(forms[2:])
        table = {}
        for i, (d, cards) in profiles.items():
            one = [([outcomes(offer(c, s), h) for h in index], w) for c, w in cards]
            den = d * SCALE
            sums = [
                tuple(sum(v * w for v, (_, w) in zip(vs, one)) for vs in zip(*rows))
                for rows in zip(*(sums for sums, _ in one))
            ]
            for form in set(forms):
                mult = math.lcm(*(w.denominator for j, w in form))
                nums = [(j, int(mult * w)) for j, w in form]
                table[i, form] = tuple(
                    Fraction(sum(sums[j][a] * w for j, w in nums), den * mult)
                    for a in range(10)
                )
            result[s, i, "Ref"] = table[i, forms[0]]
            result[s, i, "Bard"] = table[i, forms[1]]
            result[s, i, "trios"] = tuple(
                sum(table[i, f][a] * n for f, n in frequencies.items()) / 286
                for a in range(10)
            )
        for i in profiles:
            changes = [
                (stats(table[i, f], table[ids[BASE], f]), n)
                for f, n in frequencies.items()
            ]
            details[s, i] = tuple(sum(z[j] * n for z, n in changes) for j in range(25))
        check(
            outcomes.cache_info().misses == len(people) * len(pool),
            "missed combination",
        )
        calls += outcomes.cache_info().misses
        print(
            "condition",
            s,
            "actor types",
            len(people),
            "helper types",
            len(pool),
            "distinct mixtures among 286",
            len(frequencies),
        )
    nroute = 0
    seen = set()
    for r in routes:
        k = (r["mode"], r["case"])
        who = (r["identity"], r["role"], r["variant"])
        v = result[scenes[k], ids[who], r["team"]]
        check(tuple(Fraction(r[x]) for x in METRICS) == v, (k, who, r["team"]))
        seen.add((k, who, r["team"]))
        nroute += 10
    check(len(seen) == len(scenes) * len(roster) * 3 == len(routes), "missing route")
    fields = [m + suffix for m in METRICS for suffix in ("Plus", "Minus")]
    fields += [
        "recovered",
        "lostDespiteNotice",
        "pickupAndProof",
        "roleChange",
        "reverse",
    ]
    seen = set()
    with gzip.open(folder / "trios.csv.gz", "rt", encoding="utf-8-sig") as src:
        for r in csv.DictReader(src):
            k = (r["mode"], r["case"])
            v = details[scenes[k], int(r["profile"])]
            check(
                int(r["trios"]) == 286 and tuple(int(r[x]) for x in fields) == v,
                (k, r["profile"]),
            )
            seen.add((k, r["profile"]))
    check(len(seen) == len(scenes) * len(profiles), "missing profile")
    multiplicity = Counter(ids.values())
    sub = [ids[k] for k in roster if k[1] == "subclass"]
    print(
        "original helper rows including two controls",
        lines,
        "candidate profiles",
        len(profiles),
    )
    print("interaction counts before/after folding helpers", previous, calls)
    print(
        "verified probabilities",
        nroute,
        "verified trio statistics",
        len(seen) * len(fields),
    )
    print(
        "subclasses with another matching profile",
        sum(multiplicity[x] > 1 for x in sub),
        "of",
        len(sub),
    )


if __name__ == "__main__":
    audit(Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd())
