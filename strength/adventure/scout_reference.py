"""Uncompressed 3A check. Every original card and assignment keeps its mass."""

import sys
from fractions import Fraction as F
from itertools import product
from math import lcm
from pathlib import Path

from strength.adventure import current_openings, local_mix, watch_cycle
from strength.adventure import scout_groups as small
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require


def direct(card):
    # Independent enumeration. Compare by expected total, not success at
    # the later DC. Count successful faces as integers until final division.
    face = {}
    total = 0
    for idx, skill in ((5, "Perception"), (3, "Investigation"), (1, "Stealth")):
        minimum = 10 if skill in card["trained"] and card["rogue"] >= 7 else 1
        v = [card["skill"][idx] + max(roll, minimum) for roll in range(1, 21)]
        total += sum(v)
        face[idx, 15] = sum(z >= 15 for z in v)
        if idx == 5:
            face[idx, 20] = sum(z >= 20 for z in v)
    return total, face[5, 20] * face[5, 15] * face[3, 15] * face[1, 15]


def inspect(source, public=small.PUBLIC):
    raw = {
        (name, v): [(local_mix.published(p), *direct(c)) for p, (c,) in choices]
        for name, _, _, v, choices in current_openings.records(source, 11)
    }
    require(
        len(raw) == 548
        and all(sum(p for p, _, _ in family) == 1 for family in raw.values()),
        "incomplete deck",
    )
    people = {k: raw[k, ""] for k in watch_cycle.teams.CLASSES}
    unit = lcm(*(p.denominator for members in people.values() for p, _, _ in members))
    weights = []
    stop = {}
    for i, trio in enumerate(watch_cycle.sequence(watch_cycle.BATCHES[0]), 1):
        for a, b, c in product(*(people[t] for t in trio)):
            best = max(a[1], b[1], c[1])
            hits = [v for _, m, v in (a, b, c) if m == best]
            size = len(hits)
            mass = a[0] * b[0] * c[0] * unit**3
            require(mass.denominator == 1, "invalid companion mass")
            weights.append((mass.numerator, best, sum(hits), size))
        if i in (26, 52, 143, 286):
            stop[len(weights)] = i
    # Four people at most can tie. Twelve is divisible by 1, 2, 3 and 4.
    control = None
    expected = {(z["identity"], z["variant"]): z for z in data(public / "roles.csv.gz")}
    n = 0
    for key, group in sorted(raw.items(), key=lambda item: item[0] != ("Ref", "")):
        result = {m: F() for m in stop.values()}
        alone = F()
        for weight, candidate, success in group:
            acc = 0
            alone += weight * F(success, 20**4)
            for j, (mass, best, points, number) in enumerate(weights, 1):
                if candidate < best:
                    value = points * (12 // number)
                elif candidate > best:
                    value = success * 12
                else:
                    value = (success + points) * (12 // (number + 1))
                acc += mass * value
                if j in stop:
                    count = stop[j]
                    result[count] += weight * F(acc, count * unit**3 * 12 * 20**4)
            n += len(weights)
        if key == ("Ref", ""):
            control = result
            continue
        y = expected.pop(key)
        require(
            F(y["alone"]) == alone
            and F(y["party"]) == result[286]
            and F(y["control"]) == control[286]
            and all(F(y["net" + str(i)]) == result[i] - control[i] for i in result),
            "expanded mismatch " + key[0],
        )
    require(not expected, "missing rows")
    print(len(weights), n, "expanded comparisons, all panels equal")


if __name__ == "__main__":
    inspect(*map(Path, sys.argv[1:]))
