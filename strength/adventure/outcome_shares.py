"""Count task outcomes on a single actual timeline; unresolved evidence stays an interval."""

from dataclasses import dataclass
from fractions import Fraction as F

from strength.adventure.chain_catalog import require
from strength.adventure.repeated_scoring import Leaf


@dataclass(frozen=True)
class OutcomeRule:
    targets: tuple[str, ...]
    share: F
    linked: bool = False

    def __post_init__(self):
        require(
            type(self.targets) is tuple
            and 0 < len(self.targets) == len(set(self.targets))
            and all(type(k) is str and k.strip() for k in self.targets),
            "identify distinct beneficiaries",
        )
        require(
            type(self.share) is F
            and 0 <= self.share <= 1
            and type(self.linked) is bool,
            "use an exact preselected share",
        )

    def read(self, progress, completed):
        """Accept actual verdicts only. The scenario must certify causation and timing."""
        require(
            type(progress) is dict and set(progress) == set(self.targets),
            "missing subject",
        )
        require(
            all(type(x) is bool or x is None for x in (*progress.values(), completed)),
            "not a verdict",
        )
        done = sum(v is True for v in progress.values())
        pending = sum(v is None for v in progress.values())
        return self.bounds(done, pending, completed)

    def bounds(self, done, pending, completed):
        n = len(self.targets)
        require(
            type(done) is int
            and type(pending) is int
            and min(done, pending) >= 0
            and done + pending <= n,
            "inconsistent counts",
        )
        require(type(completed) is bool or completed is None, "missing terminal status")
        if self.linked:
            require(completed is not True or done == n, "missing prerequisite")
            if done + pending < n:
                completed = False
        low = self.share * F(done, n) + (1 - self.share) * int(completed is True)
        high = self.share * F(done + pending, n) + (1 - self.share) * int(
            completed is not False
        )
        require(0 <= low <= high <= 1, "outside task")
        return low, high

    def leaf(self, receipt, progress, completed):
        # A named receipt and matched opening are necessary but do not by
        # themselves certify the entire rating path.
        return Leaf(receipt, *self.read(progress, completed))


def tally(n, earned, completed, units, points, *, linked=False):
    """Sum in % × number of beneficiaries, without rounding thirds or inferring missing results."""
    require(
        all(type(x) is int for x in (n, earned, completed, units, points))
        and n > 0
        and units > 0
        and 0 <= earned <= units * n
        and 0 <= completed <= n
        and 0 <= points <= 100,
        "bad task ledger",
    )
    require(
        type(linked) is bool and (not linked or earned >= completed * units),
        "invalid milestone",
    )
    return (100 - points) * units * completed + points * earned


def legacy(n, earned, completed, residual, units, points):
    """Old sensitivity only: a handoff used to override a failed independent objective."""
    tally(n, earned, completed, units, points)
    require(
        type(residual) is int
        and 0 <= residual <= min(earned, units * (n - completed))
        and earned - residual <= units * completed,
        "overlapping credit",
    )
    return 100 * units * completed + points * residual
