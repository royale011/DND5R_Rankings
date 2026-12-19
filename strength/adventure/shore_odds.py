"""An independent check on high stabilization rates, not a replacement for played outcomes."""

from collections import Counter
from fractions import Fraction as F
from functools import lru_cache

from .field_profiles import require


def chance(arrival, *, helpers=2):
    """Conditional on a safe shore, no more damage, and available Help actions.

    Stop at stable, dead or conscious. Only the guard helps in the one-person
    sensitivity, even if another main action is available. This never changes
    already-rolled outcomes or anticipates the outcome of a roll.
    """
    order = tuple(v["id"] for v in arrival["order"])
    subject = arrival["id"]
    require(
        len(order) == 3
        and set(order) == {"wizard", "cleric", subject}
        and helpers in (1, 2),
        "different aid team",
    )
    hp, dead, stable, lost, passed = arrival["initial"]
    require(
        not hp and not stable and not dead and 0 <= lost < 3 and 0 <= passed < 3,
        "not an unstable arrival",
    )

    @lru_cache(None)
    def survive(i, bad, good):
        if bad >= 3:
            return F(0)
        if good >= 3:
            return F(1)
        nxt = (i + 1) % len(order)
        if order[i] == subject:
            # 20 restores a hit point. A 1 costs two failures.
            return (
                1
                + 10 * survive(nxt, bad, good + 1)
                + 8 * survive(nxt, bad + 1, good)
                + survive(nxt, bad + 2, good)
            ) / 20
        if order[i] == "wizard" and helpers == 1:
            return survive(nxt, bad, good)
        return F(12, 20) + F(8, 20) * survive(nxt, bad, good)

    return survive((order.index("wizard") + 1) % len(order), lost, passed)


def estimate(cases):
    """Group locations in initiative order only. The denominator includes every patient."""
    samples = Counter()
    probabilities = {}
    for row in cases:
        t = row["shore"]["trip"]
        if t is None:
            continue
        key = (tuple(x["id"] for x in t["order"]), tuple(t["initial"]))
        samples[key] += 1
        if key not in probabilities:
            probabilities[key] = chance(t, helpers=1), chance(t)
    require(samples.total() > 0, "no evacuation")
    return [
        sum((n * probabilities[k][j] for k, n in samples.items()), F()) for j in (0, 1)
    ]
