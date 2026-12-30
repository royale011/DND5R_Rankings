"""Allocate four different people to concurrent jobs before applying their DCs."""

from itertools import permutations, combinations
from .field_challenges import Check
from .chain_checks import expected, chance


def _validate(team):
    def valid(v):
        return (
            isinstance(v, Check)
            and type(v.modifier) is int
            and type(v.floor) is int
            and 1 <= v.floor <= 20
            and type(v.trained) is bool
            and type(v.advantage) is bool
        )

    if (
        not isinstance(team, tuple)
        or len(team) != 4
        or any(
            not isinstance(t, tuple) or len(t) != 3 or not all(map(valid, t))
            for t in team
        )
    ):
        raise ValueError("need four (Athletics, Persuasion, Intimidation) triples")


def choose(team, bars, habit):
    """Quick commits the strongest speaker first. Compare checks the joint cost."""
    _validate(team)
    if (
        type(bars) is not int
        or bars not in (0, 1, 2)
        or habit not in ("quick", "compare")
    ):
        raise ValueError("unexpected gear or coordination")
    # Once a speaker is chosen, its better skill cannot change another
    # person's check. Compare both skills of EACH prospective speaker.
    voices = [max((expected(a[i], False), -i) for i in (1, 2)) for a in team]
    scores = [(expected(a[0], False), expected(a[0], True)) for a in team]
    if habit == "quick":
        speaker = max(range(4), key=lambda i: voices[i][0])
        beam, door, wake = sorted(
            (i for i in range(4) if i != speaker), key=lambda i: -scores[i][0]
        )
        held = tuple(i for i in (beam, door) if scores[i][1] > scores[i][0])[:bars]
        return speaker, -voices[speaker][1], beam, door, wake, held

    best = None
    for speaker, beam, door, wake in permutations(range(4)):
        speech, index = voices[speaker]
        for count in range(bars + 1):
            for held in combinations((beam, door), count):
                lift = scores[beam][beam in held]
                frame = scores[door][door in held]
                allocation = (speaker, -index, beam, door, wake, held)
                order = (-(speech + lift + frame), count, -speech, -lift, allocation)
                if best is None or order < best:
                    best = order
    return best[-1]


def outcomes(team, plan):
    """One opportunity per job. A fourth actor uses Help to wake the bartender."""
    _validate(team)
    if not isinstance(plan, tuple) or len(plan) != 6:
        raise ValueError("invalid plan")
    speaker, skill, beam, door, wake, held = plan
    if (
        not all(type(n) is int for n in plan[:5])
        or skill not in (1, 2)
        or set((speaker, beam, door, wake)) != {0, 1, 2, 3}
        or not isinstance(held, tuple)
        or not all(type(i) is int for i in held)
        or held != tuple(i for i in (beam, door) if i in held)
    ):
        raise ValueError("invalid seats or tools")
    speech = chance((team[speaker][skill], False), 12)
    lift = chance((team[beam][0], beam in held), 12)
    frame = chance((team[door][0], door in held), 15)
    return speech, lift, frame, speech * lift * frame
