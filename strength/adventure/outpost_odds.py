"""Independent checks on high success rates. No random draws, policy calls or rerating."""

from collections import Counter
from fractions import Fraction as F
from functools import cache
from itertools import product
from math import prod

from .decision_trials import table
from .field_profiles import require


@cache
def shot(cover, dodge):
    crit = 1 if dodge else 39
    faces = 20 if dodge else 400
    miss = (7 + cover) ** (1 if dodge else 2)
    p = Counter({0: F(miss, faces)})
    for num, times in [(1, faces - miss - crit), (2, crit)]:
        dice = num if dodge else 10 * num
        counts = Counter({0: 1})
        for _ in range(dice):
            work = Counter()
            for d, n in counts.items():
                for face in range(1, 7):
                    work[d + face] += n
            counts = work
        for x, n in counts.items():
            p[(x + 5) // 2] += F(n * times, faces * 6**dice)
    require(sum(p.values()) == 1, "missing shot outcomes")
    return p


def clear(cover, policy):
    # Track current HP only; overkill never transfers to the other sentry.
    # For Web, disregard shot one and treat any new save as freedom to
    # Dodge even if still restrained. This gives a conservative bound.
    strong = shot(cover, False)
    weak = shot(cover, True)
    dist = weak if policy == "dodge" else strong
    if policy == "web":
        dist = {k: (9 * strong[k] + weak[k]) / 10 for k in strong.keys() | weak.keys()}
    p = [(i, float(w)) for i, w in dist.items()]
    alive = [0.0] * 95
    alive[94] = 1.0
    first = [0.0] * 21
    for n in range(1, 21):
        nxt = [0.0] * 95
        for hp in range(1, 95):
            if alive[hp] == 0:
                continue
            for amount, chance in p:
                nxt[max(0, hp - amount)] += alive[hp] * chance
        first[n] = nxt[0]
        alive = nxt
    limit = 19 if policy == "web" else 20
    return sum(
        first[i] * first[j]
        for i, j in product(range(1, 21), repeat=2)
        if i + j <= limit
    )


def hide(chance, attempts):
    return 1 - (1 - chance) ** attempts


def chances(traits):
    def p(d):
        count = sum(max(i, d["floor"]) + d["modifier"] >= 15 for i in range(1, 21))
        rate = F(count, 20)
        if d["advantage"] == d["armor"]:
            return rate
        return rate**2 if d["armor"] else 1 - (1 - rate) ** 2

    rates = {agent: p(d) for agent, d in traits.items()}

    def both(n):
        return prod(
            hide(v, n) ** (1 if agent == "rogue" else 2) for agent, v in rates.items()
        )

    return [float(both(t)) for t in (1, 5, 20, 100)]


def tables(cards):
    sentries = [["coverBonus", "defense", "arrows", "twoCleared", "bound"]]
    for cover, mode in product((0, 2, 5), ("block", "dodge", "web")):
        sentries.append(
            [
                cover,
                mode,
                20,
                round(clear(cover, mode), 10),
                "lower" if mode == "web" else "model",
            ]
        )
    approaches = [["class", "one", "five", "twenty", "hundred"]]
    for who, traits in sorted(cards.items()):
        approaches.append([who, *[round(v, 10) for v in chances(traits)]])
    return {"guard-odds.csv": table(sentries), "stealth.csv": table(approaches)}
