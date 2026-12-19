"""Apply the signed Hit Dice and pact pool for the selected character, including multiclasses."""

import json
from dataclasses import dataclass

from .chain_catalog import require
from .fort_units import Body
from .validation import digest

SIGNATURE = "12d86f0aa58554ba3be0d0a6bf4c3aaa3e6a76b6ce05b3da70b3763724761455"


@dataclass(frozen=True)
class Profile:
    dice: tuple
    rank: int
    pact: int


def key(card):
    sheet = card.kit.apply().hand
    return sheet.cls, sheet.hp, card.school, card.training


def catalogue(path, cards):
    rows = json.loads((path / "sums.json").read_bytes())
    require(digest(rows) == SIGNATURE and len(rows) == len(dict(rows)) == 4366, "changed source cards")
    result = {}
    for _, (cls, hp, dice, template, short, training, pact) in rows:
        k = cls, hp, short, tuple(map(tuple, training)) if training else ((cls, 13),)
        rank, n = pact or ((5, 3) if cls == "Warlock" else (0, 0))
        require(sum(y for _, y in k[-1]) == 13 and (len(dice) == 13 or template), "wrong career level")
        stats = Profile(tuple(dice), rank, n)
        require(result.setdefault(k, stats) == stats, "ambiguous Hit Dice")
    require({key(c) for group in cards.values() for c in group} == result.keys(), "unpriced build")
    return result


class Adventurer(Body):
    def __init__(self, i, pos, card, info):
        self.profile = info
        self.pact_left = 0
        super().__init__(i, pos, card)
        hand = card.kit.apply().hand
        if info.pact:
            require(info.rank == min(5, (self.level("Warlock") + 1) // 2), "wrong pact rank")
            self.pact_left = info.pact
            rank = info.rank - 1
            if info.rank < 5:
                require(len(card.training) > 1 and not hand.pact, "double-counted low rank pact")
                self.slots.extend([0] * max(0, info.rank - len(self.slots)))
                self.slots[rank] += info.pact
                self.slots0 = tuple(self.slots)
                require(not self.used, "mixed pact armor must be paid explicitly")
            elif len(card.training) > 1:
                require(hand.pact == info.pact, "different pact inventory")
            else:
                require(self.slots0[4] == info.pact, "missing warlock slots")
        self.stock["smite"] = int(self.level("Paladin") >= 2)
        self.check()

    def pay(self, spell, minimum, *, up=False):
        paid = super().pay(spell, minimum, up=up)
        if paid and paid == self.profile.rank and self.pact_left:
            self.pact_left -= 1
        return paid

    def check(self):
        super().check()
        if self.profile.pact:
            j = self.profile.rank - 1
            require(
                0 <= self.pact_left <= min(self.slots[j], self.profile.pact)
                and 0 <= self.slots[j] - self.pact_left <= self.slots0[j] - self.profile.pact,
                "wrong pool",
            )


def recover(break_, q):
    require(q.i not in break_.targets and q.hp, "repeat prayer")
    break_.targets.add(q.i)
    for faces in q.profile.dice:
        if q.hp >= q.life.maximum:
            break
        left = break_.hd[q.i]
        require(left > 0, "hit dice exhausted")
        break_.hd[q.i] -= 1
        break_.count["spentDice"] += 1
        amount = break_.rng.number(f"after/hit/{q.i}/{left}", faces) + q.card.stats[2]
        break_.heal(q, amount)
    restore = q.profile.pact - q.pact_left
    if restore:
        rank = q.profile.rank
        q.slots[rank - 1] += restore
        q.refilled.extend([rank] * restore)
        q.pact_left += restore
        break_.count["pact"] += restore
    monk = q.level("Monk")
    if monk >= 2:
        break_.count["focus"] += monk - q.stock["focus"]
        q.stock["focus"] = monk
    fighter = q.level("Fighter")
    if fighter >= 2:
        break_.count["surge"] += 1 - q.stock["surge"]
        q.stock["surge"] = 1
    if fighter:
        q.stock["wind"] = min(4 if fighter >= 10 else 3 if fighter >= 4 else 2, q.stock["wind"] + 1)
    if q.level("Barbarian") == 13:
        q.stock["rage"] = min(5, q.stock["rage"] + 1)
        q.relentless = 10
    if hasattr(q, "after_rest"):
        q.after_rest()
    q.check()
