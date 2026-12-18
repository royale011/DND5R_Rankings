"""Reactions and limited rerolls against the dance and the end-of-turn saves."""

from dataclasses import dataclass, field

from .chain_catalog import require


@dataclass
class Reserve:
    fighter: int
    flash: int
    self_only: bool = False
    uses: int = field(init=False)
    remaining: int = field(init=False)
    events: list = field(default_factory=list)

    def __post_init__(self):
        require(0 <= self.fighter <= 13 and 0 <= self.flash <= 7, "wrong level or ability")
        self.uses = int(self.fighter >= 9) + int(self.fighter >= 13)
        self.remaining = self.flash

    def resolve(self, people, links, index, roll, mod, dc, disabled, dice, event):
        # The player receives the failed-save trigger, not the missing points.
        # Always spend on the first perceived disabling save in the fixed order.
        if roll + mod >= dc:
            return True
        if not index and self.uses:
            self.uses -= 1
            ok = dice.d("indomitable/" + event) + mod + self.fighter >= dc
            self.events.append(("reroll", event, index, ok))
            return ok
        p = people[0]
        if (
            self.remaining
            and p.hp
            and p.reaction
            and not disabled & 1
            and (not self.self_only or index == 0)
            and links[0][index] <= 30
        ):
            self.remaining -= 1
            p.reaction = False
            ok = roll + mod + self.flash >= dc
            self.events.append(("flash", event, index, ok))
            return ok
        return False


def reserve(team, rule):
    require(rule in ("normal", "spent", "self"), "unpriced response")
    require(not any(c.fighter >= 9 or c.flash for c in team[1:]), "check rear-seat reaction")
    lead = team[0]
    if rule == "spent" or not (lead.fighter >= 9 or lead.flash):
        return None
    return Reserve(lead.fighter, lead.flash, rule == "self")
