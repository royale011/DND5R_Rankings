"""Blind, pre-briefing preparation from one authenticated spellbook prefix.

This is a decision, not an authorization to cast, to learn a spell or to rest.
Original manuscript selections must be supplied in locked. A change after this
opening goes through the party's normal preparation planner and physical clock.
"""

from dataclasses import dataclass
from hashlib import sha256

LANGUAGE = "Comprehend Languages"
ATTACK = "Magic Missile"
FAMILIAR = "Find Familiar"


@dataclass(frozen=True, slots=True)
class Assignment:
    # These are commitments made by the party before the task is selected.
    immediate_translation: bool = False
    interpreter_available: bool = False
    quiet_infiltration: bool = False

    def __post_init__(self):
        if any(
            type(v) is not bool
            for v in (self.immediate_translation, self.interpreter_available, self.quiet_infiltration)
        ):
            raise ValueError("a commitment must be explicit")


@dataclass(frozen=True, slots=True)
class WizardOpening:
    book: frozenset[str]
    ordinary: frozenset[str]
    granted: frozenset[str]
    capacity: int
    locked: frozenset[str] = frozenset()
    reserve: tuple[str, ...] = ()

    def __post_init__(self):
        for names in (self.book, self.ordinary, self.granted, self.locked):
            if not isinstance(names, frozenset) or any(
                not isinstance(n, str) or not n.strip() for n in names
            ):
                raise ValueError("need distinct printed spell names")
        if (
            type(self.reserve) is not tuple
            or len(set(self.reserve)) != len(self.reserve)
            or not set(self.reserve) <= self.book
        ):
            raise ValueError("reserve must contain distinct spells already acquired")
        if type(self.capacity) is not int or not 0 < self.capacity <= 25:
            raise ValueError("invalid ordinary limit")
        if (
            not self.locked <= self.ordinary
            or not self.ordinary <= self.book
            or self.ordinary & self.granted
        ):
            raise ValueError("unearned or double-counted preparation")
        if len(self.ordinary) > self.capacity or len(self.book - self.granted) < self.capacity:
            raise ValueError("cannot account for ordinary positions")


@dataclass(frozen=True, slots=True)
class Decision:
    ordinary: tuple[str, ...]
    reasons: tuple[tuple[str, str], ...]
    withheld: tuple[str, ...]


def prepare_wizard(
    opening: WizardOpening, assignment: Assignment, *, unavailable: frozenset[str], flexible: bool = True
) -> Decision:
    """Use the same routine at every encounter. Preserve fixed picks even if unusable.

    unavailable is positive knowledge of a missing prerequisite before preparing.
    It is not inferred from the absence of a later payment or a missing log.
    """
    if (
        type(opening) is not WizardOpening
        or type(assignment) is not Assignment
        or type(flexible) is not bool
    ):
        raise ValueError("unrecognised decision input")
    if not isinstance(unavailable, frozenset) or not unavailable <= opening.book:
        raise ValueError("unavailable requirements must refer to this book")
    held = opening.ordinary
    locked = opening.locked
    allowed = opening.book - opening.granted
    chosen = set(locked)
    reasons = [(n, "fixed") for n in sorted(locked)]

    def offer(names, why, *, blocked=False):
        for n in names:
            if len(chosen) == opening.capacity:
                break
            if n in allowed and n not in chosen and (blocked or n not in unavailable):
                chosen.add(n)
                reasons.append((n, why))

    # This comparison frees only the stated discretionary position. Never
    # displace a different job merely because the comparison spell is absent.
    immediate = assignment.immediate_translation and not assignment.interpreter_available
    pair = (LANGUAGE, ATTACK) if immediate else (ATTACK, LANGUAGE)
    free_pair = flexible and {LANGUAGE, ATTACK} <= allowed - unavailable
    adjustable = {LANGUAGE, ATTACK} if free_pair else set()
    offer(sorted(held - adjustable), "existing", blocked=not flexible)
    if free_pair and held & adjustable:
        offer(pair, "interpreter on call" if immediate else "direct attack with ritual fallback")
    if immediate:
        offer((LANGUAGE,), "cover translation")
    # Missing components do not unlock a new spell. Use another existing book entry.
    if assignment.quiet_infiltration:
        offer(("Invisibility", "Arcane Eye", "Greater Invisibility", "Misty Step"), "quiet scouting")
    offer(
        (
            "Shield",
            "Magic Missile",
            "Misty Step",
            "Web",
            "Invisibility",
            "Arcane Eye",
            "Knock",
            "Greater Invisibility",
            "Burning Hands",
            "Feather Fall",
            "Counterspell",
            "Dispel Magic",
        ),
        "ordinary reserve",
    )
    offer(opening.reserve, "existing study plan")
    if len(chosen) < opening.capacity and allowed - unavailable - chosen:
        raise ValueError("missing preference among eligible spells")
    # It may be impossible to fill every slot with usable spells. Keep a real,
    # unavailable choice instead of inventing materials, a scroll or a refund.
    offer(sorted(held), "retained without components", blocked=True)
    offer(opening.reserve, "unavailable book option", blocked=True)
    if not locked <= chosen <= allowed or len(chosen) != opening.capacity:
        raise ValueError("incomplete legal opening")
    return Decision(tuple(sorted(chosen)), tuple(reasons), tuple(sorted(chosen & unavailable)))


def reserve_order(journal, level, *, recent=True):
    # No knowledge beyond the current acquisition window. Same-level ties
    # are deliberately outcome-blind and tested separately from real choices.
    if type(level) is not int or not 1 <= level <= 20 or type(recent) is not bool:
        raise ValueError("invalid study plan")
    acquisition = {}
    for row in journal[:level]:
        for name in row["class"] + row["school"]:
            if name in acquisition:
                raise ValueError("duplicated book entry")
            acquisition[name] = row["level"]
    if [r["level"] for r in journal[:level]] != list(range(1, level + 1)):
        raise ValueError("missing level")

    def key(n):
        return (-1 if recent else 1) * acquisition[n], sha256(n.encode()).digest()

    return tuple(sorted(acquisition, key=key))


@dataclass(frozen=True, slots=True)
class PurchaseOptions:
    keep: Decision
    reconsider: Decision


def after_purchase(
    opening: WizardOpening, assignment: Assignment, *, before: frozenset[str], after: frozenset[str]
) -> PurchaseOptions:
    """A larger purse adds legal options before departure, not obligations.

    An existing role or a known unmet need can motivate a change. The receipt
    itself neither reopens a past selection nor buys a rest or a casting.
    """
    if type(before) is not frozenset or type(after) is not frozenset or not after <= before:
        raise ValueError("lost stock or a changed duty requires a new decision")
    prior = prepare_wizard(opening, assignment, unavailable=before)
    keep = Decision(prior.ordinary, prior.reasons, tuple(sorted(after.intersection(prior.ordinary))))
    return PurchaseOptions(keep, prepare_wizard(opening, assignment, unavailable=after))
