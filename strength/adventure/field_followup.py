"""Consequences of check outcomes; sensitivity branches are never added to each other."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from math import ceil, prod

from . import field_challenges as ck


def participant_skills(actors, *, coherent=False):
    party = tuple({k: ck.Check(*v) for k, v in a["skills"].items()} for a in actors)
    if not coherent:
        return party
    # Separate interpretation of the two fixed NPCs, not a change to signed scores.
    # Keep their explicit specialty values, and mark those proficiencies for Help.
    for i, role, stats, trained in (
        (1, "Guard", (3, 2, 3, 0, 1, 0), {"Athletics"}),
        (2, "Guide", (1, 3, 2, 1, 2, 0), {"Tools", "Perception", "Survival", "Stealth"}),
    ):
        if role not in actors[i]["rank"]:
            raise ValueError("expected fixed comparison NPC")
        for k, a in zip(
            (
                "Athletics",
                "Stealth",
                "Tools",
                "Investigation",
                "Arcana",
                "Perception",
                "Survival",
                "Insight",
                "Persuasion",
                "Deception",
                "Intimidation",
                "Nature",
                "Medicine",
                "Acrobatics",
            ),
            (0, 1, 1, 3, 3, 4, 4, 4, 5, 5, 5, 3, 4, 1),
            strict=True,
        ):
            old = party[i][k]
            party[i][k] = ck.Check(old.modifier if k in trained else stats[a], trained=k in trained)
    return party


def dark_search(s):
    # Magical Darkness explicitly gives Disadvantage on the Search. A source
    # of Advantage cancels once. Reliable Talent applies to the kept d20.
    basic = ck.probability(s._replace(advantage=False), 12)
    return basic if s.advantage else basic * basic


def find_by(rates, n):
    return 1 - prod(1 - r for r in rates[: max(0, n)])


def arrival_trials(rounds, speed, distance):
    """One Search action. Allow movement after it, and Dash on later turns."""
    if any(type(n) is not int or n < 1 for n in (rounds, speed, distance)):
        raise ValueError("physical extent must be positive")
    extra = max(0, distance - speed)
    return max(0, rounds - ceil(F(extra, 2 * speed)))


def recover(actors, party, *, distance=30, light=None):
    """Two preassigned sectors, other two PCs occupied. Local table, no hostile interruption."""
    if light not in (None, "bright"):
        raise ValueError("only magical darkness or bright after all six lanterns")
    ps = tuple(max(ck.probability(s[k], 12) for k in ck.GRAVES) for s in party)
    if max(ps) <= 0:
        raise ValueError("unbounded first-stage search requires progress")
    mass = ck.rescue((*ps, ps[0]))
    chances = []
    for i in (0, 2):
        s = party[i]["Perception"]
        chance = ck.probability(s, 12) if light == "bright" else dark_search(s)
        chances.append((chance, actors[i]["speed"]))
    both = dead = F(0)
    for n, weight in mass.items():
        timely = [find_by([p] * n, arrival_trials(n, speed, distance)) for p, speed in chances]
        both += weight * prod(timely)
        dead += weight * (2 - sum(timely))
    if not (0 <= both <= 1 and 0 <= dead <= 2):
        raise ArithmeticError("rescue event count is inconsistent")
    # Each local loss adds a swarm only if the other tables' casualties leave
    # this branch under the four-death threshold. Here those casualties are 0.
    return both, dead


@dataclass(frozen=True)
class Wind:
    first: F
    second: F
    left: F
    two_successes: F


@lru_cache(maxsize=2048)
def tactical(s1, dc1, s2, dc2, *, uses, save):
    """Spend after a failed roll. No cost on a failed rescue. Same pool on both checks."""
    if type(uses) is not int or uses < 0 or type(save) is not bool:
        raise ValueError("ambiguous Second Wind history")
    a = ck.probability(s1, dc1)
    b = ck.probability(s2, dc2)
    da = 0 if save or not uses else ck.probability(s1, dc1, 10) - a
    db = ck.probability(s2, dc2, 10) - b if uses else 0
    # Three disjoint first outcomes: ordinary success, rescue, unrecovered.
    q = b + db
    q_after = b if uses <= 1 else q
    second = (1 - da) * q + da * q_after
    left = uses - da - db * (1 - da if uses == 1 else 1)
    return Wind(a + da, second, left, a * q + da * q_after)


def inspiration(bard, target, dc, faces, *, same=False, distance=5, senses=True, rounds=1, occupied=False):
    """One target. Reserve an actual Bonus Action, separate grant use from die use."""
    base = ck.probability(target, dc)
    if type(rounds) is not int or rounds < 0 or distance < 0:
        raise ValueError("invalid time or range")
    if (
        same
        or not senses
        or occupied
        or distance > 60
        or not bard["inspire"]
        or not bard["rank"].get("Bard", 0)
    ):
        return base, 0, F(0)
    if rounds >= 600:
        return base, 1, F(0)
    return ck.probability(target, dc, faces), 1, 1 - base


def delivery(speed, *, dash, overlap, distance=300, deadline=84):
    """Compare serialized service and two declared orders of the handoff turns."""
    if (
        any(type(x) is not int or x <= 0 for x in (speed, distance, deadline))
        or type(dash) is not bool
        or overlap not in ("serial", "on-receipt", "same-round")
    ):
        raise ValueError("bad service window")
    # The courier never leaves before release. A handoff by the keeper before the
    # courier acts may leave the courier a full move (and a Dash) in that round.
    n = ceil(F(distance, speed * (1 + int(dash))))
    receipt = 18
    arrival = receipt + 6 * (n - int(overlap != "serial"))
    # Under same-round order keeper -> courier -> receiver each still takes
    # a separate turn. In serial timing confirmation is a further service step.
    finish = arrival + 6 * int(overlap != "same-round")
    return dict(release=receipt, arrival=arrival, accepted=finish, delivered=finish < deadline)
