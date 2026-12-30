"""Level 7 at Goldwarren. Exact, conditional enumeration of the evidence window.

A second pair of hands is eligible only in the explicitly timed signal control.
Unobserved signals, missing combat and a later investigation have no assigned mass.
"""

import json
from collections import Counter
from dataclasses import replace
from fractions import Fraction as F
from functools import lru_cache
from itertools import product
from math import prod
from typing import NamedTuple

from strength.adventure import inquiry_cards, social_roster, watch_teams
from strength.adventure import volunteer_mine as previous
from strength.adventure.chain_catalog import require
from strength.adventure.field_challenges import Check, probability
from strength.adventure.validation import encode

SKILLS = ("Perception", "Persuasion", "Intimidation", "Sleight")
BASE = ("Ref", "replacement", "")
ROTATION = "trios"
FIXED = previous.old.SUPPORT
TRIOS = watch_teams.TRIOS


class Hand(NamedTuple):
    eye: Check
    speak: Check
    press: Check
    sleight: Check
    speed: int
    swift: bool
    dex: int

    def seat(self):
        # Recover only the checks admitted to this conditional path. No
        # Investigation or Insight roll can introduce new information here.
        skills = dict(zip(SKILLS, self[:4], strict=True))
        checks = tuple(skills.get(k, Check(0)) for k in social_roster.COLUMNS)
        return inquiry_cards.Seat(
            social_roster.Actor(checks), self.speed, 0, 0, self.dex, swift=self.swift
        )


def project(card):
    return Hand(*(card.actor[k] for k in SKILLS), card.speed, card.swift, card.dex_save)


def read(src):
    raw = previous.old.join(
        src / "hands", src / "body", previous.old.sources()["bodies"]
    )
    roster = []
    for (name, role, variant, level), weights in sorted(raw.items()):
        if level != 7:
            continue
        bag = Counter()
        for card, p in weights.items():
            bag[project(card)] += p
        roster.append(
            [[name, role, variant], [[h, str(w)] for h, w in sorted(bag.items())]]
        )
    return encode(roster)


def decode(raw):
    groups = {}
    for k, pairs in json.loads(raw):
        hands = []
        for b, num in pairs:
            h = Hand(*(Check(*s) for s in b[:4]), *b[4:])
            require(
                all(
                    type(s.modifier) is int and s.floor in (1, 10) and not s.advantage
                    for s in h[:4]
                )
                and type(h.swift) is bool
                and type(h.speed) is int
                and h.speed > 0
                and type(h.dex) is int,
                "inadmissible hand",
            )
            hands.append((h, F(num)))
        require(
            len(k) == 3
            and tuple(k) not in groups
            and all(w > 0 for _, w in hands)
            and sum(w for _, w in hands) == 1
            and len(dict(hands)) == len(hands),
            "incomplete or repeated card",
        )
        groups[tuple(k)] = tuple(hands)
    require(
        Counter(k[1] for k in groups)
        == Counter(subclass=521, base=34, build=10, replacement=1)
        and BASE in groups,
        "roster",
    )
    return groups


def supports(groups):
    guard, guide = previous.old.other_seats(7)
    plain = tuple(((project(z), F(1)),) for z in (guard, guide))
    yield "Ref", (*plain, groups[BASE])
    yield "Bard", (*plain, groups["Bard", "base", ""])
    for trio in TRIOS:
        yield trio, tuple(groups[k, "base", ""] for k in trio)


def weighted(order):
    for pack in product(*order):
        yield tuple(h for h, _ in pack), prod(v for _, v in pack)


def priority(c):
    return (40 * c.modifier + c.floor * (c.floor - 1), c.modifier + c.floor)


def mobility(card, scene):
    return (
        card.speed * (1 + int(card.swift and scene.bonus_free)),
        card.speed,
        card.dex if scene.observer_on_table else 0,
    )


def roles(crew, scene):
    # Decide before the roll. When the forecast ties, do not prefer the
    # evaluation seat or a Sleight bonus whose relevance is not known yet.
    ranks = [(priority(h.eye), mobility(h, scene)) for h in crew]
    top = max(ranks)
    speaker = max((c for h in crew for c in (h.speak, h.press)), key=priority)
    for lead, item in enumerate(ranks):
        if item != top:
            continue
        runner = max(
            (i for i in range(4) if i != lead), key=lambda i: mobility(crew[i], scene)
        )
        yield lead, runner, speaker


class Window(NamedTuple):
    order: tuple[str, ...]
    signal: bool = False
    sees_recovery: bool = False
    access: bool = False

    def result(self, seen, first, pair, second_check):
        require(
            type(self.order) is tuple
            and sorted(self.order) == ["kirina", "lookout", "support"]
            and all(type(x) is bool for x in self[1:]),
            "one turn per participant",
        )
        require(
            0 <= first <= pair <= seen <= 1 and 0 <= second_check <= 1, "lost paper"
        )
        # The signal goes out on the lookout's own turn. Going earlier
        # is not permission to move again after the call.
        if self.order.index("lookout") > self.order.index("kirina"):
            taken = F()
        elif self.signal and self.order == TOGETHER.order:
            taken = pair
        else:
            taken = first
        if not (self.sees_recovery and self.access):
            return taken
        # Only the original eyewitness tries once after seeing it taken
        # back. No delayed roll just because somebody else saw the note.
        return taken + (seen - taken) * second_check


SOLO = Window(("lookout", "kirina", "support"))
TOGETHER = Window(("lookout", "support", "kirina"), signal=True)
RETURNED = Window(("kirina", "lookout", "support"), sees_recovery=True, access=True)
REACH = TOGETHER._replace(sees_recovery=True, access=True)


@lru_cache(None)
def rescue(h, second, answer, feet, scene):
    floor = previous.floor
    require(
        scene.before
        and scene.still_holds
        and scene.light == "bright"
        and not scene.steal_later
        and not scene.obstruction
        and scene.trigger == "panel",
        "other contact",
    )
    known = floor.dropped(scene) * probability(h.eye, 12)
    down = floor.shake(h.dex) if scene.observer_on_table else F()
    chances = sum(
        v
        for prone, v in ((True, down), (False, 1 - down))
        if floor.move(scene, feet, h.speed, down=prone, swift=h.swift) != "miss"
    )
    kept = known * chances
    backup = replace(scene, observer_on_table=False)
    ready = floor.move(backup, feet, second[0], swift=second[1]) != "miss"
    passed = known if ready else kept
    late = probability(h.sleight, 14)
    first, pair, returning, follow = (
        t.result(known, kept, passed, late) for t in (SOLO, TOGETHER, RETURNED, REACH)
    )
    proof = probability(answer, 14, attitude="friendly")
    return (
        known,
        first,
        pair,
        proof,
        proof * first,
        proof * pair,
        returning,
        follow,
        proof * returning,
        proof * follow,
    )


def evidence(cards, scene, feet):
    outcomes = [
        rescue(cards[a], (cards[b].speed, cards[b].swift), c, feet, scene)
        for a, b, c in roles(cards, scene)
    ]
    if len(outcomes) == 1:
        return outcomes[0]
    return tuple(sum(c) / len(outcomes) for c in zip(*outcomes, strict=True))


def crosscheck(cards, scene, feet):
    # Independently enumerate the saves and compare both hearings to the
    # existing state machine, including the intervening time.
    seats = tuple(h.seat() for h in cards)
    pool = list(roles(cards, scene))
    lead, runner, answer = pool[0]
    who = previous.select(seats, "mobile", scene)
    require({i for i, _, _ in pool} == set(who), "not the same lookout")
    party = tuple(s.actor for s in seats)
    i, k = previous.social_actions.assign(party, previous.social_actions.PRESS)
    require(party[i][k] == answer, "different negotiator")
    saw, got, passed, proof, paper, fast, returned, follow, late, mixed = evidence(
        cards, scene, feet
    )
    check = F()
    for i, _, _ in pool:
        skill = cards[i].sleight
        check += F(
            sum(max(skill.floor, v) + skill.modifier >= 14 for v in range(1, 21)),
            20 * len(pool),
        )
    require(
        returned == saw * check and follow == passed + (saw - passed) * check,
        "misplaced second attempt",
    )
    require(got == previous.get_copy(seats, lead, scene, feet), "changed pickup")
    backup = seats[runner]
    speed = backup.speed * (
        1 + int(backup.swift and scene.bonus_free) + int(scene.spare_action)
    )
    require(
        lead != runner
        and passed == (saw if speed >= feet else got)
        and 0 <= got <= passed <= saw <= 1,
        "invalid transfer",
    )
    route = previous.route
    for take, now in ((got, paper), (passed, fast), (returned, late), (follow, mixed)):
        for meeting in (route.OPEN, route.PRIVATE):
            result = route.conclude(
                party, meeting, route.NEUTRAL, "friendly", F(), take
            )
            require(
                result["detained"] == (proof if meeting == route.OPEN else now)
                and result["delay"]
                == (34 * (proof - now) if meeting == route.OPEN else 0),
                "hearing changed",
            )


def board():
    paths, decision = previous.old.routes()
    return [
        (g, k, scene, t[location]["travel"])
        for g, t in paths.items()
        if g not in decision["quarantined"]
        for k, location, scene in previous.TESTS
    ], decision
