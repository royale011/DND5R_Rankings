"""Opening evidence and one shared Divine Intervention counter.

All counters measure only *completed* long rests. A missing roll for a
known use and a missing history are deliberately different data types.
The decision engine receives availability, never a sampling weight.
"""

from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import product

from strength.adventure.chain_catalog import require

DICE = tuple(product(range(1, 5), repeat=2))
READY = "grand-or-ordinary"
BUSY = "cooling"


def _natural(x):
    return type(x) is int and x >= 0


def _level(n):
    require(type(n) is int and 10 <= n <= 20, "intervention level")


def _payment(use, level, faces=None):
    _level(level)
    if use == "ordinary":
        require(faces is None, "ordinary use cannot roll 2d4")
        return 1
    require(
        use == "grand"
        and level == 20
        and type(faces) in (tuple, list)
        and len(faces) == 2
        and all(type(v) is int and 1 <= v <= 4 for v in faces),
        "missing or invalid Wish roll",
    )
    return sum(faces)


@dataclass(frozen=True)
class Branch:
    """A branch is advanced only after the real event, never on a quote."""

    left: int
    weight: F | None
    faces: tuple[int, int] | None = None

    def __post_init__(self):
        require(_natural(self.left) and self.left <= 8, "invalid remaining rests")
        require(
            self.weight is None or (type(self.weight) is F and 0 < self.weight <= 1),
            "invalid probability",
        )
        if self.faces is not None:
            require(
                type(self.faces) is tuple
                and self.left <= _payment("grand", 20, self.faces),
                "bad witness",
            )

    def options(self, level):
        _level(level)
        require(
            level == 20 or (self.left <= 1 and self.faces is None), "Wish before 20"
        )
        if self.left:
            return ()
        return ("ordinary", "grand") if level == 20 else ("ordinary",)

    def rest(self, *, completed_long_rests):
        require(_natural(completed_long_rests), "count completed long rests only")
        return Branch(max(0, self.left - completed_long_rests), self.weight, self.faces)

    def spend(self, level, use, faces=None):
        require(use in self.options(level), "shared use is unavailable")
        return Branch(
            _payment(use, level, faces),
            self.weight,
            tuple(faces) if use == "grand" else None,
        )


@dataclass(frozen=True)
class Opening:
    basis: str
    branches: tuple[Branch, ...]

    def __post_init__(self):
        require(
            self.branches
            and (
                all(z.weight is None for z in self.branches)
                or all(z.weight is not None for z in self.branches)
                and sum(z.weight for z in self.branches) == 1
            ),
            "missing or mixed histories",
        )

    def advance(self, long_rests):
        advanced = tuple(z.rest(completed_long_rests=long_rests) for z in self.branches)
        if self.basis in ("mid-20", "mid-20-after-rest", "upgrade", "mid-ordinary"):
            # Unknown histories describe possible balances, not probability mass.
            if all(not row.left for row in advanced):
                return Opening("recovered", (Branch(0, F(1)),))
            advanced = tuple(dict.fromkeys(advanced))
        return Opening(
            "mid-20-after-rest"
            if self.basis == "mid-20" and long_rests
            else self.basis,
            advanced,
        )

    @property
    def dues(self):
        return tuple(sorted(set(q.left for q in self.branches)))

    def readiness(self):
        if self.dues == (0,):
            return F(1)
        if 0 not in self.dues:
            return F(0)
        if self.branches[0].weight is None:
            return None
        return sum((q.weight for q in self.branches if q.left == 0), F(0))

    def sensitivity(self, ready, cooling, *, later_rests):
        # A point-in-time stress test is not a law for evolving the state.
        require(
            self.basis == "mid-20"
            and self.readiness() is None
            and _natural(later_rests)
            and later_rests == 0,
            "no history-free mixing across rests",
        )
        require(
            type(ready) in (int, F) and type(cooling) in (int, F),
            "exact observations required",
        )
        return (3 * ready + 2 * cooling) * F(1, 5)


def opening(
    *, level, history=None, independent=False, first_twenty=False, elapsed=0, known=None
):
    """Resolve the nearest admissible history. A direct balance is already
    measured at the handoff. 'elapsed' counts rests after that handoff.
    A history's 'rests' is counted between its last use and the handoff.
    """
    _level(level)
    require(
        type(independent) is bool
        and type(first_twenty) is bool
        and _natural(elapsed)
        and (not first_twenty or level == 20),
        "invalid opening",
    )
    cap = 1 if level < 20 or first_twenty else 8

    def sure(basis, n, faces=None):
        return Opening(basis, (Branch(n, F(1), faces),)).advance(elapsed)

    if known is not None:
        require(
            history is None and _natural(known) and known <= cap,
            "bad or ambiguous ledger",
        )
        return sure("balance", known)
    if history is not None:
        require(
            type(history) is dict
            and type(history.get("key")) is str
            and history["key"].strip()
            and _natural(history.get("rests")),
            "unsigned history",
        )
        use = history.get("uses")
        pending = history["rests"]
        if use == "none":
            require(
                history.get("proof") == "first-at-20"
                and level == 20
                and history.get("priorDailyReady") is True
                and history.get("faces") is None
                and history.get("usedAt") is None
                and history.get("noLaterUse", True) is True,
                "unverified previous level",
            )
            return sure("fresh-with-proof", 0)
        paid_at = history.get("usedAt")
        _level(paid_at)
        require(
            paid_at <= level and (not first_twenty or paid_at < 20), "incompatible use"
        )
        faces = history.get("faces")
        if use == "grand" and faces is None:
            require(
                paid_at == 20
                and history.get("proof") == "only-faces-missing"
                and history.get("noLaterUse") is True,
                "incomplete prior Wish",
            )
            # Bind this pair once; keep the branch during all later handoffs.
            result = Opening(
                "known-wish", tuple(Branch(sum(f), F(1, 16), f) for f in DICE)
            )
            return result.advance(pending + elapsed)
        require(
            history.get("proof") != "only-faces-missing"
            and history.get("noLaterUse", True) is True,
            "later use or contradictory record",
        )
        amount = _payment(use, paid_at, faces)
        return sure(
            "paid-" + use, max(0, amount - pending), tuple(faces) if faces else None
        )
    if independent and not first_twenty:
        return sure("independent", 0)
    reason = "mid-20" if cap == 8 else "upgrade" if first_twenty else "mid-ordinary"
    # Nearby history narrows the uncertainty at this first observation.
    # Subsequent advance() calls must never reapply a cross-section.
    return Opening(reason, tuple(Branch(n, None) for n in range(cap + 1))).advance(
        elapsed
    )


def reference():
    """Historical explanation only. No phase of this cycle is a policy."""
    cycle = Counter(sum(p) for p in DICE)
    waits = [
        sum(count for total, count in cycle.items() if total > left)
        for left in range(1, 8)
    ]
    interval = sum(length * frequency for length, frequency in cycle.items()) / F(16)
    require(sum(waits) == 64 and interval == 5, "2d4 frequency")
    return dict(
        cycleMean=str(interval),
        legacyReady=str(F(1, 2) + F(1, 2) / interval),
        conditionalResidual=waits,
    )
