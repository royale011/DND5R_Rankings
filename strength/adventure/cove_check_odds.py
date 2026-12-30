"""Exact check probabilities for the campaign example, before B6 responders.
The character observes success/failure, not the d20 or another creature's DC.
"""

from collections import Counter
from fractions import Fraction as F
from itertools import product

from .field_profiles import require


def first_pick(available):
    return F(
        sum(
            d20 + 7 + (gift if available and d20 + 7 < 20 else 0) >= 20
            for d20, gift in product(range(1, 21), range(1, 11))
        ),
        200,
    )


def study(plan):
    require(plan in ("ordinary", "first", "reserve", "tools"), "unknown order")
    cases = Counter()
    for opening, retry, gift in product(range(1, 21), range(1, 21), range(1, 11)):
        credit = plan != "ordinary"
        result = opening + 7
        if result < 15 and plan == "first":
            result += gift
            credit = False
        if result < 15:
            result = retry + 7
            if result < 15 and plan == "reserve":
                result += gift
                credit = False
        if result < 15:
            cases["notHidden"] += 1
        elif result == 15:
            cases["B2"] += 1
        else:
            cases["arrival"] += 1
            cases["total16"] += result == 16
            cases["reserve"] += credit
    require(cases["arrival"] + cases["B2"] + cases["notHidden"] == 4000, "lost die")
    rates = {
        k: F(cases[k], 4000)
        for k in ("notHidden", "B2", "arrival", "total16", "reserve")
    }
    success = rates["reserve"] * first_pick(True) + (
        rates["arrival"] - rates["reserve"]
    ) * first_pick(False)
    return {"plan": plan, **rates, "arrivalAndFirstPickWithoutInterference": success}


def exact():
    return [study(k) for k in ("ordinary", "first", "reserve", "tools")]
