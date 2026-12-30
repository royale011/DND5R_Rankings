"""Keep the initiative position of every actual death, including after the last enemy.
The observer never acts during the two original fights or their cleanup.
"""

from collections import Counter
from unittest.mock import patch

from . import choice_battle as battle
from .chain_catalog import require
from .choice_continue import Remainder
from .relay_rescue import Moment
from .rescue_targets import Casualty


class LastStand(battle.Clash):
    def __init__(self, *args):
        super().__init__(*args)
        self.deaths = {}
        self.at_clear = None

    def observe(self, uid):
        self.last_acted = Moment(self.tick, self.order.index(uid))
        for t in self.party:
            if t.life.dead:
                self.deaths.setdefault(t.i, self.last_acted)

    def round_turn(self, uid):
        super().round_turn(uid)
        self.observe(uid)
        self.at_clear = self.last_acted

    def turn_end(self, p):
        super().turn_end(p)
        if self.finished == "cleared":
            self.observe(p.i)


class Expedition(Remainder):
    cautious = False
    first_risk = ()

    def gather(self):
        super().gather()
        if hasattr(self, "scene") and self.steps["mouth"] and not self.first_risk:
            self.first_risk = tuple(p.i for p in self.party if p.bolt and 0 < p.hp <= 8)
            if self.cautious:
                for i in self.first_risk:
                    self.party[i].bolt = False

    def care_before(self, phase):
        if phase != "mouth" or not hasattr(self, "scene"):
            return super().care_before(phase)
        # In the original, out-of-combat regroup, death saves run in
        # seat order. A casualty after extraction did not die in combat.
        prior = Casualty.kill

        def loss(life, cause):
            prior(life, cause)
            i = next(p.i for p in self.party if p.life is life)
            self.scene.deaths.setdefault(i, Moment(self.tick, self.owner))

        with patch.object(Casualty, "kill", loss):
            return super().care_before(phase)

    def cycle(self, site):
        if site != "mouth":
            return super().cycle(site)

        def observe(*args):
            self.scene = LastStand(*args)
            return self.scene

        with patch.object(battle, "Clash", observe):
            result = super().cycle(site)
        if self.cautious:
            for i in self.first_risk:
                self.party[i].bolt = True
        if not result and self.steps["mouth"]:
            g = self.scene
            require(g.at_clear and g.finished == "cleared", "unsettled contact")
            self.order = tuple(g.order)
            self.deaths = g.deaths
            self.previous = g.last_acted
            self.cleared = g.at_clear
            self.traps_over = all(end <= self.tick for end in g.traps.values())
            # A later bolt extraction happens AFTER the L27 aftercare.
            # The first full turn thereafter is a lower bound on access.
            self.regrouped = all(len(h.pos) == 3 for h in self.party)
            if self.regrouped:
                self.order = tuple(range(4))
                self.previous = Moment(self.tick, 3)
            require(set(self.deaths) == {t.i for t in self.party if t.life.dead}, "missing death")
            require(
                len(self.order) == len(set(self.order)) and set(range(4)) <= set(self.order), "lost turns"
            )
        del self.scene
        return result


def mask(people):
    return sum(1 << p.i for p in people)


def dead(game):
    return mask(p for p in game.party if p.life.dead)


def stable(game):
    return mask(p for p in game.party if p.life.stable)


def passed(game):
    if not game.steps["delivered"]:
        return 0
    if game.teleported:
        present = mask(p for p in game.party if p.awake)
    else:
        present = sum(1 << i for i in game.out)
    require(present.bit_count() == game.steps["crossed"] and not present & dead(game), "unconfirmed traveler")
    return present


def settle(game):
    """Actual wait as in Remainder.restart, with no restored slots or rest."""
    longest = 0
    for p in game.party:
        if p.life.stable:
            longest = max(longest, game.rng.number(f"mouth/stable/{p.i}", 4))
            p.life.heal(1)
    if longest:
        game.tick += 600 * longest
        for p in game.party:
            p.inspired = None
    return longest


def resume(game):
    if game.steps["mouth"] and not game.steps["engine"]:
        game.restart(Counter())
