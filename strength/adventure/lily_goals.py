"""Count four beneficiaries once. Weights are a read of the trace, never an input to player actions."""

from dataclasses import dataclass
from fractions import Fraction as F
from itertools import product

from strength.adventure.chain_catalog import require
from strength.score_ranges import Span

PEOPLE = ("Falthrax", "Gorba", "Glitter", "Sylvarie")
CURE = F(1, 4)
SAFE = 1 - CURE
PRIMARY = "equal"
CONTROL = "lost"
ALLOCATION = (
    ("lost", (F(3, 4), F(1, 12), F(1, 12), F(1, 12))),
    ("equal", (F(1, 4),) * 4),
)
PLANS = tuple(
    (
        policy,
        tuple(
            (stage + "/" + name, share * price)
            for name, share in zip(PEOPLE, shares, strict=True)
            for stage, price in (("cure", CURE), ("safe", SAFE))
        ),
    )
    for policy, shares in ALLOCATION
)
MAIN_PARTS = dict(PLANS)[PRIMARY]
STATES = (
    (True, True),
    (True, False),
    (True, None),
    (False, False),
    (None, False),
    (None, None),
)


def validate(facts):
    require(
        type(facts) is dict
        and set(facts) == set(dict(MAIN_PARTS))
        and all(x is None or type(x) is bool for x in facts.values()),
        "need all eight verdicts",
    )
    for who in PEOPLE:
        require(
            (facts["cure/" + who], facts["safe/" + who]) in STATES,
            "safe completion requires verified release",
        )


@dataclass(frozen=True)
class Receipt:
    """Elapsed seconds. lost_at is a confirmed terminal loss, not a sampling cutoff.
    Freed people may go to safety before or after the painting is destroyed.
    A previous shelter counts only while protection is still effective.
    """

    subject: str
    ended: int | None = None
    sheltered: int | None = None
    exposed_again: int | None = None
    lost_at: int | None = None

    def observed(self, at):
        require(
            self.subject in PEOPLE and type(at) is int and at >= 0,
            "invalid beneficiary or clock",
        )
        require(
            all(
                v is None or (type(v) is int and v >= 0)
                for v in (self.ended, self.sheltered, self.exposed_again, self.lost_at)
            ),
            "missing event order",
        )
        require(
            self.exposed_again is None
            or self.sheltered is not None
            and self.sheltered < self.exposed_again,
            "missing start of protection",
        )
        # A receipt for release is about a living victim. Breaking an object
        # after the victim's death is not an equivalent event.
        require(
            self.lost_at is None
            or all(t is None or t < self.lost_at for t in (self.ended, self.sheltered)),
            "posthumous or simultaneous action without sequence",
        )
        lost = self.lost_at is not None and self.lost_at <= at
        cured = self.ended is not None and self.ended <= at
        helped = (
            cured
            and self.sheltered is not None
            and self.sheltered <= at
            and (self.exposed_again is None or self.exposed_again > self.ended)
        )
        verdict = lambda yes: True if yes else False if lost else None
        return verdict(cured), verdict(helped)


def read(receipts, at):
    evidence = {}
    for r in receipts:
        require(
            isinstance(r, Receipt) and r.subject not in evidence, "duplicate person"
        )
        evidence[r.subject] = r.observed(at)
    require(set(evidence) == set(PEOPLE), "missing beneficiary")
    return flags(evidence)


def flags(evidence):
    require(set(evidence) == set(PEOPLE), "foreign or missing person")
    facts = {
        stage + "/" + who: v
        for who in PEOPLE
        for stage, v in zip(("cure", "safe"), evidence[who], strict=True)
    }
    validate(facts)
    return facts


def paired(target, facts):
    require(
        (target.level, target.key) == (5, "spa")
        and target.choices == PLANS
        and target.parts == MAIN_PARTS
        and target.primary == PRIMARY,
        "wrong chapter",
    )
    validate(facts)
    return {name: target.value(facts, policy=name) for name, _ in PLANS}


def self_check(target):
    # Independent direct oracle, not a second score for the other weighting.
    for states in product(STATES, repeat=4):
        values = flags(dict(zip(PEOPLE, states, strict=True)))
        applied = paired(target, values)
        require(
            target.value(values) == applied[PRIMARY], "incorrect primary allocation"
        )
        for name, shares in ALLOCATION:
            low = high = F()
            for share, (c, s) in zip(shares, states, strict=True):
                low += share * (int(c is True) + 3 * int(s is True)) / 4
                high += share * (int(c is not False) + 3 * int(s is not False)) / 4
            require(
                applied[name] == Span(low, high), "wrong timing or duplicated release"
            )
