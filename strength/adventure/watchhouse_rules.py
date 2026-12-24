"""Shared pursuit decisions. No attack roll, player HP or objective weight is an input."""

from dataclasses import dataclass

from .chain_catalog import require


@dataclass(frozen=True)
class Contact:
    in_reach: bool
    hand: bool
    controls: bool
    ally_holds: bool
    resistance_seen: bool
    incapacitated: bool = False
    yielded: bool = False
    action: bool = True

    @property
    def eligible(self):
        return self.incapacitated or self.yielded

    def decide(self, *, force=True, assist=True):
        if not self.in_reach:
            return "approach"
        if self.eligible:
            return "secure" if self.controls or self.hand and self.action else "cover"
        if not self.action:
            return "cover"
        if self.controls or self.ally_holds and assist:
            if self.resistance_seen and force:
                return "subdue"
            return "cover"
        return "grapple" if self.hand else "cover"


def melee(hp, damage, *, nonlethal):
    """KO leaves 1 HP even on a large final hit. The next step still needs a captor."""
    require(hp > 0 and damage >= 0, "invalid damage")
    out = nonlethal and hp <= damage
    return (1 if out else max(0, hp - damage)), out


@dataclass(frozen=True)
class Tactic:
    north: bool = True
    assist: bool = True
    force: bool = True
    armed: bool = True
    disengage: bool = False
    healing: bool = False
    yield_bloodied: bool = False
    ac: int = 13
    delay: int = 0
    personal: bool = False
    ordinal: bool = False


VARIANTS = {
    "relief": Tactic(),
    "single": Tactic(north=False),
    "grip": Tactic(assist=False, force=False),
    "both": Tactic(assist=False),
    "empty": Tactic(armed=False),
    "armor": Tactic(ac=14),
    "avoid": Tactic(disengage=True),
    "cure": Tactic(healing=True),
    "yield": Tactic(yield_bloodied=True),
    "late": Tactic(delay=1),
    "witness": Tactic(personal=True),
    "witness-cure": Tactic(personal=True, healing=True),
    "ordinal": Tactic(ordinal=True),
    "ordinal-cure": Tactic(ordinal=True, healing=True),
    "alone": Tactic(north=False, assist=False, force=False),
}
