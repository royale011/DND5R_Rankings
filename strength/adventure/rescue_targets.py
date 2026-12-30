"""Mortality is determined by the mission and current event, never by an NPC's name."""

from dataclasses import dataclass, field
from enum import Enum

from .chain_catalog import require


class Ruling(str, Enum):
    MISSION = "mission"
    INSTANT = "instant"


def rolls_saves(*, objective, character=False, ruling=Ruling.MISSION):
    require(isinstance(ruling, Ruling) and type(objective) is type(character) is bool, "classify rescue role")
    return character or objective and ruling == Ruling.MISSION


@dataclass
class Casualty:
    maximum: int
    hp: int
    objective: bool
    ruling: Ruling = Ruling.MISSION
    character: bool = False
    passed: int = field(default=0, init=False)
    failed: int = field(default=0, init=False)
    stable: bool = field(default=False, init=False)
    dead: bool = field(default=False, init=False)
    prone: bool = field(default=False, init=False)
    saves: bool = field(init=False)
    cause: str | None = field(default=None, init=False)

    def __post_init__(self):
        require(
            type(self.maximum) is type(self.hp) is int and 0 < self.hp <= self.maximum, "unresolved entry"
        )
        self.saves = rolls_saves(objective=self.objective, character=self.character, ruling=self.ruling)

    @property
    def dying(self):
        return not (self.hp or self.stable or self.dead)

    def kill(self, cause):
        require(isinstance(cause, str) and cause, "need cause")
        if self.dead:
            return
        self.hp = self.passed = self.failed = 0
        self.stable = False
        self.prone = self.dead = True
        self.cause = cause

    def stabilize(self):
        require(self.dying, "not dying")
        self.stable = True
        self.passed = self.failed = 0

    def harm(self, damage, *, critical=False):
        require(type(damage) is int and damage >= 0 and not self.dead, "invalid hit")
        if not damage:
            return
        before = self.hp
        self.hp = max(0, self.hp - damage)
        if self.hp:
            return
        self.prone = True
        if damage - before >= self.maximum:
            self.kill("massive")
        elif not self.saves:
            self.kill("instant")
        elif not before:
            self.stable = False
            self.failed += 1 + int(critical)
            if self.failed >= 3:
                self.kill("injury")

    def heal(self, points):
        require(type(points) is int and points > 0, "nonpositive treatment")
        if self.dead:
            return False
        self.hp = min(self.maximum, self.hp + points)
        self.passed = self.failed = 0
        self.stable = False
        return True

    def death_save(self, roll, bonus=0):
        require(self.dying and type(roll) is int and 1 <= roll <= 20, "invalid death save")
        if roll == 20:
            self.heal(1)
        elif roll != 1 and roll + bonus >= 10:
            self.passed += 1
            if self.passed == 3:
                self.stabilize()
        else:
            self.failed += 2 if roll == 1 else 1
            if self.failed >= 3:
                self.kill("failed")
