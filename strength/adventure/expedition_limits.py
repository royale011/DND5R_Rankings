"""Bound the still-open measures for this four-member conditional run only."""

from collections import defaultdict
from fractions import Fraction as F

from .field_profiles import require


def halves(entered, dead, complete):
    """No additional resurrection in this comparison. A dead member who
    already arrived does not erase a valid entry. A reserve is not a PC."""
    require(not complete or len(entered) == 4 and not dead, "invalid return")
    earned = int(len(entered) == 4) + int(complete)
    upper = 2 if not dead else 0 if set(dead) - set(entered) else 1
    require(earned <= upper, "inconsistent evidence")
    return [earned, upper]


def measures(r, marks):
    result = []
    crossed = [p for p in r["passages"] if p["to"] == "kitchen7" and p["living"]]
    for t in [*marks, None]:
        reached = {p["id"] for p in crossed if t is None or p["at"] < t}
        if t is not None and r["at"] >= t:
            # Observed all the way to the cutoff. A later success cannot
            # retroactively add credit, and an ongoing wait isn't a defeat.
            known = int(len(reached) == 4)
            result.append([known, known])
        else:
            result.append(
                halves(
                    reached,
                    [p["id"] for p in r["final"] if p["dead"]],
                    r["withdrawal"] is True,
                )
            )
    return result


def combine(gates, cases, marks):
    """Every extension replaces one opening at most once; never sum plans."""
    by = defaultdict(list)
    for x in cases:
        by[x["choice"], x["plan"]].append(x)
    key = {(v["choice"], v["seed"]): v for v in gates if v["stage"] == "prior"}
    result = {}
    for stage in ("prior", "movement", "signal"):
        refs = defaultdict(dict)
        for v in gates:
            if v["stage"] == stage:
                refs[v["choice"]][v["seed"]] = v
        result[stage] = {}
        for choice, original in refs.items():
            require(len(original) == 512, "different denominator")
            bounds = {
                n: halves(r["occupants"], r["dead"], r["clear"])
                for n, r in original.items()
            }
            low, high = map(sum, zip(*bounds.values(), strict=True))
            readings = {}
            for (mode, plan), scenes in by.items():
                if mode != choice:
                    continue
                changes = []
                for s in scenes:
                    n = s["seed"]
                    # Comparing two different entry policies may only reuse
                    # a continuation when every actual pre-handover event matches.
                    if original[n]["prefix"] != key[mode, n]["prefix"]:
                        continue
                    require(
                        bounds[n] == [0, 2]
                        and original[n]["stopped"] == "regroup-at-outer-edge",
                        "duplicate objective or invalid transfer",
                    )
                    changes.append(s["parts"])
                require(
                    len(changes) == len(scenes),
                    "different opening: rerun before combining",
                )
                readings[plan] = [
                    [
                        str(F(low + sum(p[j][0] for p in changes), 1024)),
                        str(
                            F(
                                high - 2 * len(changes) + sum(p[j][1] for p in changes),
                                1024,
                            )
                        ),
                    ]
                    for j in range(len(marks) + 1)
                ]
            result[stage][choice] = {
                "denominator": 512,
                "pending": sum(a != b for a, b in bounds.values()),
                "entryOnly": [str(F(low, 1024)), str(F(high, 1024))],
                "windows": [*marks, "through-stop"],
                "continuations": readings,
            }
    return result
