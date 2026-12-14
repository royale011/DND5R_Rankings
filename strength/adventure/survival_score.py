"""One outcome for each original party member. Experimental only, in percentage points."""

from dataclasses import dataclass
from fractions import Fraction as F

from .field_profiles import require

CARDS = tuple(f"{tier}{letter}" for tier in range(1, 5) for letter in "ABCDE")
# Only these two card objectives already require the original adventurers
# to get out alive. Detention, NPC survival and opening a route differ.
EXIT_INCLUDED = frozenset({"1E", "3D"})
WEIGHTS = (0, 10, 20)
Status = bool | None


@dataclass(frozen=True)
class Member:
    seat: str
    alive: Status
    escaped: Status
    revived: bool | None = None

    def __post_init__(self):
        require(
            type(self.seat) is str
            and self.seat
            and all(
                type(x) is bool or x is None
                for x in (self.alive, self.escaped, self.revived)
            ),
            "invalid outcome",
        )
        require(self.escaped is not True or self.alive is True, "no living exit")
        # 'revived' records a paid recovery earlier in the day. A later
        # death is possible. Never add the recovery as a fifth survivor.


def end_state(hp, dead, stable, *, safe=False, pending=False):
    """No inferred survival from a missing death flag or a zero-HP safe location."""
    require(
        type(hp) in (int, float)
        and hp >= 0
        and all(type(x) is bool for x in (dead, stable, safe, pending)),
        "invalid terminal evidence",
    )
    require(not dead or hp == 0, "living HP on death")
    if dead:
        return "D"
    if safe and stable and hp == 0:
        return "H"
    if hp > 0 and not pending:
        return "A"
    return "S" if stable else "U"


def bounds(alive, unknown, count):
    require(
        all(type(x) is int for x in (alive, unknown, count))
        and count > 0
        and 0 <= alive <= alive + unknown <= count
        and unknown >= 0,
        "bad outcome count",
    )
    return F(100 * alive, count), F(100 * (alive + unknown), count)


def score(values):
    return bounds(
        sum(v is True for v in values), sum(v is None for v in values), len(values)
    )


def team(original, members, subject):
    roster = tuple(original)
    require(
        len(roster) == len(set(roster)) == 4
        and len(members) == 4
        and set(roster) == {p.seat for p in members}
        and subject in roster,
        "not the four original seats",
    )
    peers = [p for p in members if p.seat != subject]

    def all_of(xs):
        return False if False in xs else None if None in xs else True

    living = [p.alive for p in members]
    withdrawal = [p.escaped for p in members]
    return {
        "survival": score(living),
        "self": score([p.alive for p in members if p.seat == subject]),
        "allies": score([p.alive for p in peers]),
        "together": score([all_of(living)]),
        "exit": score(withdrawal),
        "allOut": score([all_of(withdrawal)]),
    }


def facts(names, labels, out, subject):
    require(len(labels) == 4 and set(labels) <= set("ADHSU?"), "unknown state")
    return team(
        names,
        [
            Member(n, True if c in "AH" else False if c == "D" else None, v)
            for n, c, v in zip(names, labels, out, strict=True)
        ],
        subject,
    )


def compare(value, peer):
    require(
        all(0 <= lo <= hi <= 100 for lo, hi in (value, peer)), "not absolute outcomes"
    )
    return value[0] - peer[1], value[1] - peer[0]


def combine(card, task, survival, weight, *, protect=True):
    require(
        card in CARDS
        and type(weight) is int
        and weight in WEIGHTS
        and type(protect) is bool,
        "undeclared sensitivity trial",
    )
    require(
        all(-100 <= lo <= hi <= 100 for lo, hi in (task, survival)),
        "invalid net outcome",
    )
    w = F(0 if protect and card in EXIT_INCLUDED else weight, 100)
    return tuple((1 - w) * a + w * b for a, b in zip(task, survival, strict=True))


def trial(card, task, survival):
    return {
        "task": task,
        "survival": survival,
        **{
            f"uniform{w}": combine(card, task, survival, w, protect=False)
            for w in WEIGHTS[1:]
        },
        **{f"protected{w}": combine(card, task, survival, w) for w in WEIGHTS[1:]},
    }


def sign(pair):
    l, h = pair
    return "gain" if l > 0 else "loss" if h < 0 else "tie" if l == h else "open"
