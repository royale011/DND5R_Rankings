"""An exact social window after the mine. Set the participants and payment policy before rolling."""

from fractions import Fraction as F
from functools import lru_cache
from itertools import product
from typing import NamedTuple

from strength.adventure import field_followup
from strength.adventure.chain_catalog import require
from strength.adventure.field_challenges import probability

if __package__:
    from . import hearing_stock as stock
else:
    import hearing_stock as stock
REGULAR = "checks"
WAYS = ("checks", "wind", "inspire", "flash", "ready", "briefed", "guidance")
BREADTH = (1, 2, 4)


class Window(NamedTuple):
    # All witnesses already have a distinct, timely line of questioning.
    voices: int
    method: str
    reaction: bool = True
    sight: bool = True
    bonus: bool = True
    hears_or_sees: bool = True
    distance: int = 10
    elapsed: int = 1
    contact: bool = True
    cast: bool = True
    concentration: bool = True
    tools: bool = True

    def validate(self):
        require(
            type(self.voices) is int
            and self.voices in BREADTH
            and self.method in WAYS
            and type(self.elapsed) is int
            and self.elapsed >= 0
            and type(self.distance) is int
            and self.distance >= 0
            and all(type(b) is bool for b in (*self[2:6], *self[8:])),
            "unknown window",
        )

    def give(self):
        return (
            self.bonus
            and self.distance <= 60
            and self.hears_or_sees
            and self.elapsed < 600
        )

    def react(self, same):
        return self.reaction and (same or self.distance <= 30 and self.sight)

    def touch(self, grant):
        return (
            self.method == "guidance"
            and self.contact
            and self.cast
            and self.concentration
            and self.elapsed < 10
            and (grant == "initiate" or grant == "tools" and self.tools)
        )


class Outcome(NamedTuple):
    success: F
    questions: F
    granted: F
    rolled: F
    flash: F
    tactical: F
    wind: F
    guidance: F


class Attempt(NamedTuple):
    success: F
    failure: F
    rescued: F


@lru_cache(None)
def check(skill, way, n):
    # Simbon already gives Advantage. Never award a third d20 for Help.
    require(
        not skill.advantage
        and (way, n)
        in (
            ("normal", 0),
            ("wind", 10),
            ("flash", 4),
            ("inspire", 6),
            ("inspire", 8),
            ("guidance", 4),
        ),
        "unexpected ability",
    )
    base = skill._replace(advantage=True)
    plain = probability(base, 14)
    if way == "flash":
        p = probability(base, 14 - n)
    else:
        p = probability(base, 14, n)
    # Independent enumeration counts both d20s. There is no automatic
    # success or failure on a natural 20 or 1 for this check.
    v = 0
    for a, b in product(range(1, 21), repeat=2):
        total = max(a, b, skill.floor) + skill.modifier
        if way == "flash":
            v += int(total + n >= 14)
        else:
            v += sum(total + boost >= 14 for boost in (range(1, n + 1) if n else (0,)))
    require(p == F(v, 400 * (1 if way == "flash" else max(n, 1))), "wrong added roll")
    if way == "inspire":
        alt = field_followup.inspiration(
            {"rank": {"Bard": 5 if n == 8 else 4}, "inspire": 1}, base, 14, n
        )
        require(alt == (p, 1, 1 - plain), "inspiration")
    if way == "wind":
        funds = field_followup.tactical(base, 14, base, 14, uses=1, save=False)
        require(funds.first == p, "wind")
    return Attempt(p, 1 - plain, p - plain)


def die_for(party, who, window):
    if window.method not in ("inspire", "ready", "briefed") or not window.give():
        return 0
    return max(
        (c.supply.die for i, c in enumerate(party) if i != who and c.supply.grants),
        default=0,
    )


def order(party, window):
    def key(i):
        p = party[i]
        strength, floor = stock.mine_groups.trial.priority(p.check)
        # Compare two pre-announced policies. The alternate values a
        # possible rescue by its mean die size, without asking for the DC.
        projected = 0
        if window.method == "briefed":
            projected = 20 * (
                11
                if p.supply.wind
                else die_for(party, i, window) + 1
                if die_for(party, i, window)
                else 0
            )
        return (
            strength + projected,
            strength,
            floor,
            int(bool(p.supply.wind and window.method in ("ready", "wind", "briefed"))),
            p,
        )

    return tuple(sorted(range(len(party)), key=key, reverse=True)[: window.voices])


@lru_cache(32768)
def evaluate(people, window):
    window.validate()
    require(len(people) == 4, "four participants")
    slots = order(people, window)
    uses = window.method in ("ready", "briefed")
    flashes = {
        i
        for i, p in enumerate(people)
        if p.supply.flash and (uses or window.method == "flash")
    }
    # Reserve one bonus action per giver and one reaction per artificer.
    # A rolled Inspiration, Tactical Mind and Flash are alternative
    # recoveries here. This is not a claim that the features cannot stack.
    donors = {
        i
        for i, p in enumerate(people)
        if p.supply.die
        and p.supply.grants
        and window.give()
        and (uses or window.method == "inspire")
    }
    enchant = any(window.touch(t.supply.spell) for t in people)
    todo = F(1)
    questions = given = spent = flash = tried = wind = F()
    for j, s in enumerate(slots):
        if not todo:
            break
        pc = people[s]
        questions += todo
        give = [i for i in donors if i != s]
        help_ = [i for i in flashes if window.react(i == s)]
        if enchant and j == 0:
            v = check(pc.check, "guidance", 4)
        elif pc.supply.wind and (uses or window.method == "wind"):
            v = check(pc.check, "wind", 10)
            tried += todo * v.failure
            wind += todo * v.rescued
        elif give:
            # An actual grant to this speaker, before their check. The
            # opening permits one such preparation per available Bard.
            donor = max(
                give,
                key=lambda i: (
                    people[i].supply.die,
                    -slots.index(i) if i in slots else -5,
                ),
            )
            donors.remove(donor)
            v = check(pc.check, "inspire", people[donor].supply.die)
            given += todo
            spent += todo * v.failure
        elif help_:
            i = max(help_, key=lambda i: people[i].supply.flash)
            flashes.remove(i)
            v = check(pc.check, "flash", people[i].supply.flash)
            flash += todo * v.failure
        else:
            v = check(pc.check, "normal", 0)
        # Only branches on which Kirina has not yet answered continue.
        todo *= 1 - v.success
    require(
        1 <= questions <= len(slots)
        and 0 <= spent <= given
        and 0 <= wind <= tried
        and 0 <= todo <= 1,
        "negative charge",
    )
    return Outcome(
        1 - todo, questions, given, spent, flash, tried, wind, F(int(enchant))
    )


def party(cards, window):
    # Exchange matching seats freely. A name or seat number cannot break a tie.
    return evaluate(tuple(sorted(cards)), window)
