"""Identify a completed rescue before evaluating later fighting or a separate escort duty."""

from dataclasses import dataclass

from strength.adventure.chain_catalog import require
from strength.adventure.secure_people import Status


@dataclass(frozen=True)
class Checkpoint:
    """Bits use the original people on ONE route. Unknown release is not a safe exit."""

    route: str
    tick: int
    roster: tuple[str, ...]
    alive: int
    stable: int
    dead: int
    cleared: int
    arrived_safe: int
    pursuit: int = 0
    ongoing: int = 0
    uncertain: int = 0

    def __post_init__(self):
        require(
            type(self.route) is str
            and self.route.strip()
            and type(self.tick) is int
            and self.tick >= 0,
            "invalid clock or route",
        )
        require(
            type(self.roster) is tuple
            and self.roster
            and all(type(q) is str and q.strip() for q in self.roster)
            and len(set(self.roster)) == len(self.roster),
            "beneficiary list",
        )
        require(
            all(
                type(m) is int and 0 <= m <= self.mask
                for m in (
                    self.alive,
                    self.stable,
                    self.dead,
                    self.cleared,
                    self.arrived_safe,
                    self.pursuit,
                    self.ongoing,
                    self.uncertain,
                )
            ),
            "foreign actor",
        )
        require(
            not self.dead & (self.alive | self.stable) and not self.stable & self.alive,
            "contradictory health",
        )

    @property
    def mask(self):
        return (1 << len(self.roster)) - 1

    def status(self):
        secured = (self.cleared | self.arrived_safe) & (self.alive | self.stable)
        return Status.reconcile(
            self.mask,
            secured & ~(self.pursuit | self.ongoing | self.uncertain),
            self.dead,
        )


@dataclass(frozen=True)
class Rescue:
    """An immutable receipt and an optional independent later observation."""

    rescue: Checkpoint
    later: Checkpoint | None = None

    def __post_init__(self):
        a, b = self.rescue, self.later
        require(
            isinstance(a, Checkpoint)
            and (
                b is None
                or isinstance(b, Checkpoint)
                and a.route == b.route
                and a.roster == b.roster
                and a.tick <= b.tick
            ),
            "different route, people or reversed time",
        )

    def accepted(self):
        # The caller supplies the first genuinely secure result, not an interrupted chase.
        return self.rescue.status()

    def escort(self, *, present, conditions_met, failed=0):
        """Only use for a specified endpoint. Conditions can include an uninterrupted duty."""
        mask = self.rescue.mask
        require(
            all(
                type(m) is int and 0 <= m <= mask
                for m in (present, conditions_met, failed)
            )
            and not failed & conditions_met,
            "contradictory endpoint",
        )
        if self.later is None:
            require(not present and not conditions_met, "missing destination")
            return self.verdict(0, failed)
        return self.verdict(self.later.status().safe & present & conditions_met, failed)

    def verdict(self, earned, failed):
        require(
            type(earned) is int
            and 0 <= earned <= self.rescue.mask
            and type(failed) is int
            and 0 <= failed <= self.rescue.mask
            and not earned & failed,
            "contradictory evidence",
        )
        return {
            name: True if earned >> i & 1 else False if failed >> i & 1 else None
            for i, name in enumerate(self.rescue.roster)
        }

    def result(self, *, closed=0):
        # A recorded death and an irreversible failure may differ, e.g. pending revival.
        return self.verdict(self.accepted().safe, closed)
