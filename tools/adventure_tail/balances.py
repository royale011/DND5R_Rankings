"""Exact slot queries for two continuations of the same paid action.

This small kernel knows nothing about persistence or controllers. A caller must
establish an identical world outside the stated payment, including policies,
initiative, spell permissions, effects, opportunities, information and dice.
If this cannot be proved, run separately. Pacts, charge pools, refunds, changes
of owner and rest are not ordinary slot payments.
"""

from dataclasses import dataclass
from enum import Enum


class Read(Enum):
    RANK = "rank"
    AVAILABLE = "available"
    LOW_ONLY = "one to three"
    SECOND_OR_THIRD = "two or three"


def accepts(kind, rank):
    if kind is Read.RANK:
        return rank
    if kind is Read.AVAILABLE:
        return rank > 0
    if kind is Read.LOW_ONLY:
        return 0 < rank <= 3
    if kind is Read.SECOND_OR_THIRD:
        return 2 <= rank <= 3
    raise ValueError("unknown decision")


def pick(balances, minimum, *, highest=False, spent=False):
    if type(minimum) is not int or minimum < 1:
        raise ValueError("invalid minimum")
    if spent:
        return 0
    indices = range(minimum - 1, len(balances))
    if highest:
        indices = reversed(indices)
    return next((i + 1 for i in indices if balances[i]), 0)


@dataclass(frozen=True, slots=True)
class Payment:
    source: int
    alternative: int

    def __post_init__(self):
        if (
            not all(type(n) is int and 1 <= n <= 9 for n in (self.source, self.alternative))
            or self.source == self.alternative
        ):
            raise ValueError("distinct spell levels required")

    def restore(self, paid):
        if (
            len(paid) < max(self.source, self.alternative)
            or len(paid) > 9
            or not all(type(n) is int and n >= 0 for n in paid)
        ):
            raise ValueError("malformed ledger")
        if paid[self.alternative - 1] == 0:
            raise ValueError("no such payment")
        result = list(paid)
        result[self.source - 1] += 1
        result[self.alternative - 1] -= 1
        return tuple(result)

    def verify(self, opening, paid, other):
        if self.restore(paid) != tuple(other) or len(opening) != len(paid):
            raise ValueError("different payments")
        for index, n in enumerate(opening, 1):
            if type(n) is not int or n < 0 or n - paid[index - 1] != int(index == self.source):
                raise ValueError("more than one change")

    def compare(self, paid, minimum, actual, *, highest=False, spent=False, kind=Read.RANK):
        if type(actual) is not int or pick(paid, minimum, highest=highest, spent=spent) != actual:
            raise ValueError("unrecognised slot selector")
        alt = pick(self.restore(paid), minimum, highest=highest, spent=spent)
        return alt, accepts(kind, actual) == accepts(kind, alt)


def decision(module, function):
    """Only narrow the comparison at reviewed uses in a version-locked engine."""
    if (module, function) in {
        ("watch_signal.py", "reach"),
        ("fort_heroes.py", "area"),
        ("fort_heroes.py", "offense"),
        ("fort_aid.py", "protect"),
        ("fort_attack.py", "cast"),
        ("fort_attack.py", "attack"),
        ("relay_station.py", "aid_one"),
        ("relay_rescue.py", "aid_one"),
        ("patrol_call.py", "respond"),
    }:
        return Read.AVAILABLE
    if (module, function) in {("watch_recovery.py", "ordinary"), ("relay_march.py", "ordinary")}:
        return Read.LOW_ONLY
    return Read.RANK
