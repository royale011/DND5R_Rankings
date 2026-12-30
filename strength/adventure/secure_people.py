"""Observable outcomes at a named checkpoint. No assumptions about a future rescue."""

from dataclasses import dataclass
from fractions import Fraction as F

from .chain_catalog import require


@dataclass(frozen=True, slots=True)
class Status:
    # Seat bits stay attached to the original actors, even when the group splits.
    safe: int
    dead: int
    open: int

    def __post_init__(self):
        require(
            all(type(x) is int and x >= 0 for x in (self.safe, self.dead, self.open))
            and not (self.safe & self.dead or self.safe & self.open or self.dead & self.open),
            "overlapping outcomes",
        )

    @property
    def roster(self):
        return self.safe | self.open | self.dead

    def check(self, mask):
        require(type(mask) is int and mask > 0 and self.roster == mask, "lost or extra member")
        return self

    def part(self, mask):
        require(type(mask) is int and mask > 0 and mask & self.roster == mask, "foreign cohort")
        return Status(self.safe & mask, self.dead & mask, self.open & mask)

    @classmethod
    def reconcile(cls, mask, secured, dead):
        require(not secured & dead, "deceased at a confirmed living exit")
        return cls(secured, dead, mask & ~(secured | dead)).check(mask)

    @classmethod
    def observe(cls, people, cleared, *, unsafe=0):
        # Cleared is a location/transfer certificate, not a team's HP total.
        mask = (1 << len(people)) - 1
        require(0 <= cleared <= mask and 0 <= unsafe <= mask, "outside roster")
        safe = dead = 0
        for i, x in enumerate(people):
            bit = 1 << i
            require(
                not (x.stable and (x.dead or x.hp)) and not (x.dead and x.hp) and x.hp >= 0, "invalid life"
            )
            if x.dead:
                dead |= bit
            elif cleared & bit and not unsafe & bit and (x.stable or x.hp):
                safe |= bit
        return cls.reconcile(mask, safe, dead)

    def replace(self, more):
        # This updates the later checkpoint alone. The old one is immutable.
        require(more.roster and not more.roster & ~self.roster, "foreign arrival")
        keep = self.roster & ~more.roster
        return Status(
            (self.safe & keep) | more.safe, (self.dead & keep) | more.dead, (self.open & keep) | more.open
        ).check(self.roster)

    def labels(self):
        self.check((1 << self.roster.bit_length()) - 1)
        return "".join(
            "S" if self.safe >> i & 1 else "D" if self.dead >> i & 1 else "?"
            for i in range(self.roster.bit_length())
        )


def transition(left, right):
    """Left is the evaluated party. Bounds are logical, not sampling intervals."""
    require(left.roster == right.roster != 0, "unmatched pairs")
    counts = {
        a + b: (x & y).bit_count()
        for a, x in zip("SDU", (left.safe, left.dead, left.open), strict=True)
        for b, y in zip("SDU", (right.safe, right.dead, right.open), strict=True)
    }
    counts["observed"] = counts["SD"] + counts["SU"] - counts["DS"] - counts["US"]
    counts["low"] = counts["observed"] - right.open.bit_count()
    counts["high"] = counts["observed"] + left.open.bit_count()
    return counts


def rate(n, total):
    require(type(n) is int and type(total) is int and total > 0 and abs(n) <= total, "bad denominator")
    return format(float(F(100 * n, total)), ".6f")
