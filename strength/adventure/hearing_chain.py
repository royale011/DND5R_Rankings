"""Carry actual charges through the first answer and a possible rebuttal.

One *remaining* use per eligible giver in this conditional comparison.
No time to short rest, reassign a granted die, or buy a new use. A
second speaker needs an independent basis at the start of the exchange.
"""

from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from typing import NamedTuple

from strength.adventure.chain_catalog import require
from strength.adventure.field_challenges import probability

if __package__:
    from . import hearing_roles as rules
else:
    import hearing_roles as rules


class Reserve(NamedTuple):
    donations: tuple
    reactions: tuple
    winds: tuple
    holding: tuple


def resources(party, ready):
    def indices(field):
        return tuple(
            i for i, p in enumerate(party) if ready and getattr(p.supply, field)
        )

    return Reserve(indices("grants"), indices("flash"), indices("wind"), ())


def remove(ids, i):
    require(i in ids, "spent twice")
    return tuple(k for k in ids if k != i)


@lru_cache(None)
def outcomes(ability, advantage, dc, kind, faces):
    skill = ability._replace(advantage=advantage)
    p = probability(skill, dc)
    a = (
        probability(skill, dc - faces)
        if kind == "flash"
        else probability(skill, dc, faces)
    )
    require(0 <= p <= a <= 1, "invalid opportunity")
    if dc == 14 and advantage:
        require(a == rules.check(ability, kind, faces).success, "first opportunity")
    return p, a - p, 1 - a


def respond(group, num, order, stock, *, advantage, dc, expired=False):
    """One speaker. Spend an offered die only on a failure. Distinct costs for granting and rolling."""
    if expired:
        stock = stock._replace(holding=())
    carried = dict(stock.holding)
    donors = [i for i in stock.donations if i != num]
    after = stock
    paid = 0
    if num in stock.winds:
        kind, faces = "wind", 10
    elif num in carried or donors:
        kind = "inspire"
        if num not in carried:
            donor = max(
                donors,
                key=lambda i: (
                    group[i].supply.die,
                    -order.index(i) if i in order else -5,
                ),
            )
            paid = 1
            carried[num] = group[donor].supply.die
            after = stock._replace(
                donations=remove(stock.donations, donor),
                holding=tuple(sorted(carried.items())),
            )
        faces = carried[num]
    elif stock.reactions:
        kind = "flash"
        actor = stock.reactions[0]
        faces = group[actor].supply.flash
    else:
        kind, faces = "normal", 0
    for index, weight in enumerate(
        outcomes(group[num].check, advantage, dc, kind, faces)
    ):
        if not weight:
            continue
        remaining = after
        cost = Counter(offer=paid, checks=1)
        if index:
            if kind == "wind":
                cost["tried"] = 1
                if index == 1:
                    cost["wind"] = 1
                    remaining = after._replace(winds=remove(after.winds, num))
            elif kind == "inspire":
                cost["die"] = 1
                remaining = after._replace(
                    holding=tuple((i, d) for i, d in after.holding if i != num)
                )
            elif kind == "flash":
                cost["react"] = 1
                remaining = after._replace(reactions=remove(after.reactions, actor))
        yield weight, index != 2, remaining, cost


METRICS = (
    "admission",
    "detained",
    "checks",
    "offer",
    "die",
    "react",
    "tried",
    "wind",
    "reused",
)


@lru_cache(65536)
def conversation(group, voices, simbon, ready, expired=False):
    require(
        type(simbon) is bool
        and type(ready) is bool
        and type(expired) is bool
        and len(group) == 4,
        "unknown support",
    )
    window = rules.Window(voices, "ready" if ready else "checks")
    window.validate()
    talk = rules.order(group, window)
    start = resources(group, ready)
    pending = {start: F(1)}
    total = Counter()

    def add(mass, book):
        for k, v in book.items():
            total[k] += mass * v

    failed = F()
    for speaker in talk:
        if not pending:
            break
        next_speaker = Counter()
        for balance, prob in pending.items():
            for w, won, remainder, log in respond(
                group, speaker, talk, balance, advantage=simbon, dc=14
            ):
                mass = w * prob
                add(mass, log)
                if not won:
                    next_speaker[remainder] += mass
                    continue
                total["admission"] += mass
                if simbon:
                    total["detained"] += mass
                    continue
                # Unused Inspiration remains with its owner. Even after the
                # conditional 34 minute inquiry it can be good for the defense.
                for q, ok, _, cost in respond(
                    group,
                    talk[0],
                    talk,
                    remainder,
                    advantage=False,
                    dc=12,
                    expired=expired,
                ):
                    add(q * mass, cost)
                    if cost["die"] and not cost["offer"]:
                        total["reused"] += q * mass
                    if ok:
                        total["detained"] += q * mass
        pending = next_speaker
    failed = sum(pending.values())
    require(
        total["admission"] + failed == 1
        and 0 <= total["detained"] <= total["admission"]
        and total["wind"] <= total["tried"]
        and total["die"] <= total["offer"] <= len(start.donations)
        and total["react"] <= len(start.reactions)
        and total["wind"] <= len(start.winds),
        "missing source or repeated spend",
    )
    if simbon:
        check = rules.party(group, window)
        require(
            tuple(total[k] for k in METRICS[1:-1]) == check[:-1],
            "different first stage or price",
        )
    return tuple(F(total[k]) for k in METRICS)


def timeline(method, direct):
    """The paper's physical status is known before the interrogation. A second topic
    here is a control, not a guaranteed retry on a refusal. No link to player skill."""
    require(
        method in ("one", "note", "two", "four") and 0 <= direct <= 1,
        "different question",
    )
    if method == "note":
        return ((1, 1 - direct), (2, direct))
    return (({"one": 1, "two": 2, "four": 4}[method], F(1)),)
