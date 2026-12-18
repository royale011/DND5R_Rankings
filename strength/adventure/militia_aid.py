"""Carry injuries, reactions, paralysis, and paid rescue into each seat's next turn."""

from dataclasses import dataclass

from . import militia_hands as cards
from .chain_catalog import require
from .social_actions import flags


@dataclass(frozen=True)
class Response:
    order: tuple = (0, 1, 2, 3)
    aid: bool = True
    healing: bool = True

    def __post_init__(self):
        require(tuple(sorted(self.order)) == (0, 1, 2, 3), "one turn per ally")
        flags(self.aid, self.healing)


class Triage:
    """A bounded bonus-action response. Nothing here spends an unused main action."""

    def __init__(self, state, party, board, dice, policy, stunned=0):
        self.state = state
        self.people = state.people
        self.cards = party
        self.links = board["links"]
        self.dice = dice
        self.plan = policy
        self.stunned = stunned
        self.lay = [x.pool for x in party]
        self.initiate = [x.initiate for x in party]
        self.ops = []
        self.acted = self.revived = self.restored = self.saved_actions = 0
        self.death_fails = [0] * 4
        self.death_successes = [0] * 4

    def disabled(self):
        return self.stunned | self.state.frozen | self.state.down()

    def save(self, i, stat):
        p = self.people[i]
        return (
            getattr(p.h.entry.seat, stat)
            - p.h.aura
            + max(
                (
                    q.h.aura
                    for j, q in enumerate(self.people)
                    if not self.disabled() >> j & 1 and self.links[i][j] <= 10
                ),
                default=0,
            )
        )

    def priority(self, i, remaining):
        # Act on visible incapacity. A character need not know the DC or die.
        return i not in remaining, i != 1, self.plan.order.index(i)

    def spell(self, i, name, minimum):
        if name == cards.HEAL and self.initiate[i]:
            self.initiate[i] = False
            return 1
        p = self.people[i]
        return p.uses[-1][1] if p.spend(name, minimum) else 0

    def recover(self, i, j, points, source):
        p = self.people[j]
        require(not p.hp and points > 0, "no fallen ally")
        p.hp = min(p.h.hp, points)
        p.prone = True
        self.death_fails[j] = self.death_successes[j] = 0
        self.revived |= 1 << j
        self.ops.append((i, j, source))

    def act(self, i, remaining):
        if not self.plan.aid:
            return
        q = self.cards[i]
        fallen = [j for j, p in enumerate(self.people) if not p.hp and self.links[i][j] <= 60]
        fallen.sort(key=lambda j: self.priority(j, remaining))
        if self.plan.healing and fallen:
            if len(fallen) > 1 and q.mass is not None:
                rank = self.spell(i, cards.MASS, 3)
                if rank:
                    n = max(1, self.dice.damage(f"mass/{i}", rank - 1, 4) + q.mass)
                    for j in fallen:
                        self.recover(i, j, n, cards.MASS)
                    return
            for j in fallen:
                if self.lay[i] and self.links[i][j] <= 5:
                    self.lay[i] -= 1
                    self.recover(i, j, 1, "Lay on Hands")
                    return
                if q.heal is not None:
                    rank = self.spell(i, cards.HEAL, 1)
                    if rank:
                        n = max(1, self.dice.damage(f"heal/{i}/{j}", 2 * rank, 4) + q.heal)
                        self.recover(i, j, n, cards.HEAL)
                        return
        targets = [
            j
            for j, p in enumerate(self.people)
            if p.hp and self.links[i][j] <= 5 and self.state.frozen >> j & 1
        ]
        if targets and self.spell(i, "Lesser Restoration", 2):
            j = min(targets, key=lambda j: self.priority(j, remaining))
            self.state.frozen &= ~(1 << j)
            self.restored |= 1 << j
            self.ops.append((i, j, "Lesser Restoration"))

    def again(self, i, stat, dc, key):
        event = f"{key}/{i}"
        roll, mod = self.dice.d(event), self.save(i, stat)
        q = self.state.reserve
        if q is None:
            return roll + mod >= dc
        return q.resolve(self.people, self.links, i, roll, mod, dc, self.disabled(), self.dice, event)

    def begin(self, i):
        p = self.people[i]
        p.reaction = True
        p.shielded = False
        if not p.hp:
            d = self.dice.d(f"death/{i}")
            if d == 20:
                self.recover(i, i, 1, "death-20")
            elif d >= 10:
                self.death_successes[i] += 1
            else:
                self.death_fails[i] += 2 if d == 1 else 1
        return not self.disabled() >> i & 1

    def end(self, i):
        # These saves never restore the turn just lost.
        if self.state.frozen >> i & 1 and self.again(i, "wis_save", 18, "again"):
            self.state.frozen &= ~(1 << i)
        if self.stunned >> i & 1 and self.again(i, "con_save", 16, "stun"):
            self.stunned &= ~(1 << i)

    def play(self):
        initial = self.disabled()
        for t, i in enumerate(self.plan.order):
            if self.begin(i):
                self.acted |= 1 << i
                self.act(i, self.plan.order[t + 1 :])
            self.end(i)
        self.saved_actions = self.acted & initial
        return self
