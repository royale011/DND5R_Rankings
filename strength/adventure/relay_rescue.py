"""Play the unspent turns of the last combat round and the actual rescue window."""

from collections import Counter
from copy import copy, deepcopy
from dataclasses import dataclass, replace

from .chain_catalog import require
from .fort_map import shortest
from .relay_stock import Satchels
from .rescue_targets import Casualty
from .watch_trail import Ambush


class Raised(Casualty):
    """Raise Dead's penalty applies to D20 Tests, not the actual d20 face."""

    def death_save(self, roll, bonus=0):
        super().death_save(roll, bonus - 4)


def penalize(p):
    p.saves = tuple(z - 4 for z in p.saves)
    p.init -= 4
    p.ordeal = True
    hand = p.aid.hand
    seat = hand.entry.seat
    abilities = replace(
        seat.actor, checks=tuple(c._replace(modifier=c.modifier - 4) for c in seat.actor.checks)
    )
    p.aid = p.aid._replace(hand=hand._replace(entry=hand.entry._replace(seat=seat._replace(actor=abilities))))


@dataclass(frozen=True, order=True)
class Moment:
    rnd: int
    order: int

    def timely(self, now):
        require(self <= now, "future death")
        return now < Moment(self.rnd + 10, self.order)


def duplicate(p):
    q = copy(p)
    for label in ("stock", "held", "slots", "used", "refilled", "available", "life"):
        if hasattr(p, label):
            setattr(q, label, copy(getattr(p, label)))
    return q


class Rescue(Ambush):
    """A checkpoint is taken *before* healing or advancing the siege clock."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fallen = {}
        self.review = Counter()
        self.actions = []
        self.declined = set()

    def record_loss(self):
        for p in self.party:
            if p.life.dead and p.i not in self.fallen:
                self.fallen[p.i] = self.now

    def equip(self, supplies):
        require(not hasattr(self, "goods") and not self.tick, "choice before the fight")
        self.goods = Satchels(self.team, supplies)
        return self

    def turn_start(self, p):
        super().turn_start(p)
        p.handled = False

    def call(self, p):
        if p.i < 4 and p.awake and self.goods.rule.access == "call" and sum(self.goods.bottles):
            self.goods.informed.update(q.i for q in self.men if q.awake and self.accessible(p, q, 30))

    def aid_one(self, p, q, *, commander=False):
        if (
            hasattr(self, "goods")
            and not commander
            and p.bonus
            and not p.stock["lay"]
            and not (p.aid.heal is not None and (p.slot(1) or p.stock["slotless"]))
            and self.dose(p, q)
        ):
            return True
        return super().aid_one(p, q, commander=commander)

    def player_turn(self, p):
        if hasattr(self, "goods"):
            self.call(p)
            if p.i >= 4 and p.awake and self.goods.holder(self, p, "potion") is not None:
                down = next(
                    (t for t in self.team if not t.hp and not t.life.dead and self.accessible(p, t, 5)), None
                )
                if down:
                    self.dose(p, down)
        return super().player_turn(p)

    def round_turn(self, uid):
        self.now = Moment(self.tick, self.queue.index(uid))
        super().round_turn(uid)
        self.record_loss()

    def rescue(self):
        self.last = self.now
        self.review["fightDose"] = self.review["dose"]
        self.note("cleared-at", self.last.rnd, self.last.order)
        self.review["deadAtClear"] = sum(t.life.dead for t in self.team)
        self.review["dyingAtClear"] = sum(t.life.dying for t in self.team)
        self.review["stableAtClear"] = sum(t.life.stable for t in self.team)

    def branch(self, supplies):
        require(self.finished == "cleared", "continuing combat")
        s = copy(self)
        s.party = [duplicate(t) for t in self.party]
        s.team, s.men = s.party[:4], s.party[4:]
        s.enemy = {k: duplicate(p) for k, p in self.enemy.items()}
        s.fallen = dict(self.fallen)
        s.review = self.review.copy()
        s.record = self.record.copy()
        s.nonces = self.nonces.copy()
        s.dice = copy(self.dice)
        s.dice.cache = self.dice.cache.copy()
        s.actions = []
        s.declined = set()
        if s.log is not None:
            s.log = list(self.log)
        if hasattr(self, "goods"):
            require(self.goods.rule == supplies, "cannot swap stocks after combat")
            s.goods = deepcopy(self.goods)
        else:
            s.goods = Satchels(s.team, supplies)
        for p in s.party:
            p.divine = int(p.level("Cleric") >= 10)
            p.ordeal = False
            p.handled = False
            p.boosted = False
        return s

    def accessible(self, p, q, limit):
        # A corpse remains on the ground even though it is not a legal
        # creature target. A failed sight(p,dead) cannot erase that body.
        return p.active and q.active and self.sight_at(p.pos, p.size, q.pos, q.size, limit)

    def go(self, p, q, limit=5):
        if self.accessible(p, q, limit):
            return True
        occupied = tuple(sorted(t for u in self.present() if u is not p for t in u.tiles))
        route = shortest(
            self.mode, p.pos, p.size, q.pos, q.size, 5, (), occupied, p.parity, 170, floor=self.floor
        )
        self.walk(p, route)
        return self.accessible(p, q, limit)

    def restore(self, p, q):
        if not p.awake or not p.main or p.rage or not q.life.dead or q.i in self.declined:
            return False
        short = self.fallen[q.i].timely(self.now)
        paid = (
            short
            and "Revivify" in p.available
            and p.slot(3)
            and self.goods.holder(self, p, "diamond") is not None
        )
        if not paid and not p.divine:
            return False
        if not self.accessible(p, q, 5):
            return False
        method = "Revivify" if short else "Raise Dead"
        if not self.goods.rule.accept:
            # This branch models an explicit advance refusal. Never learn
            # about a future decision from a different branch.
            self.declined.add(q.i)
            self.review["refused"] += 1
            return False
        if paid:
            rank = p.pay(method, 3)
            require(rank >= 3, "slot not paid")
            self.goods.spend(self, p, "diamond", q)
            self.review["diamond"] += 1
        else:
            p.divine -= 1
            self.review["divine"] += 1
            rank = 0
        p.main = False
        # No missing organs, undeath or old-age death in the modeled fight.
        q.life = (Casualty if short else Raised)(q.life.maximum, 1, q.i >= 4, character=q.i < 4)
        q.life.prone = True
        q.dead_at = None
        if not short:
            penalize(q)
        self.restore_position(q)
        self.review[method] += 1
        self.actions.append((self.tick, self.now.order, p.i, method, q.i, rank, self.fallen.pop(q.i).rnd))
        return True

    def dose(self, p, q):
        if not (p.awake and p.bonus and not q.hp and not q.life.dead and self.accessible(p, q, 5)):
            return False
        if self.goods.holder(self, p, "potion") is None:
            return False
        self.goods.spend(self, p, "potion", q)
        p.bonus = False
        amount = self.total(f"potion/{q.i}", 2, 4) + 2
        self.heal(p, q, amount, "potion")
        self.review["dose"] += 1
        self.review["patrolDose"] += p.i >= 4
        self.actions.append((self.tick, self.now.order, p.i, "potion", q.i, amount))
        return True

    def bolster(self, p, down):
        targets = [q for q in down if not q.boosted and self.accessible(p, q, 30)]
        if not targets or p.rage or not p.main or not p.awake:
            return False
        rank = p.pay("Aid", 2)
        if not rank:
            return False
        p.main = False
        for q in targets[:3]:
            q.boosted = True
            q.life.maximum += 5 * (rank - 1)
            self.heal(p, q, 5 * (rank - 1), "Aid")
        self.actions.append((self.tick, self.now.order, p.i, "Aid", [q.i for q in targets[:3]], rank))
        self.review["aid"] += 1
        return True

    def tend(self, p):
        down = [q for q in self.party if not q.hp and not q.life.dead and (q.i < 4 or q.life.dying)]
        down.sort(key=lambda q: (not q.life.dying, q.i >= 4, q.i not in self.unplayed, self.dist(p, q), q.i))
        corpses = [q for q in self.team if q.life.dead and q.i not in self.declined]
        corpses.sort(
            key=lambda q: (not self.fallen[q.i].timely(self.now), self.dist(p, q), self.fallen[q.i], q.i)
        )
        if down and down[0].life.dying:
            self.go(p, down[0])
            if p.i < 4:
                if len(down) >= 2 and self.bolster(p, down):
                    return
                if self.aid_one(p, down[0]):
                    return
            if self.dose(p, down[0]):
                return
            if p.i >= 4 and self.help_fallen(p):
                return
        if (
            p.i < 4
            and corpses
            and (p.divine or "Revivify" in p.available and p.slot(3) and sum(self.goods.gems))
        ):
            target = corpses[0]
            if self.go(p, target) and self.restore(p, target):
                return
        if not down:
            return
        q = down[0]
        if p.i < 4 or sum(self.goods.bottles):
            self.go(p, q)
        if p.i < 4 and self.aid_one(p, q):
            return
        if self.dose(p, q):
            return
        if p.i < 4:
            self.bolster(p, down)

    def after_turn(self, i):
        self.now = Moment(self.tick, self.queue.index(i))
        self.owner = i
        self.unplayed.discard(i)
        p = self.party[i]
        if p.life.dead:
            return
        p.spent = p.handled = False
        self.turn_start(p)
        if p.life.dying:
            p.life.death_save(self.roll("death"), self.aura(p))
        self.record_loss()
        if p.awake:
            self.call(p)
            p.main = True
            self.tend(p)
        self.turn_end(p)
        self.record_loss()

    def fingerprint(self):
        return tuple(
            (
                p.hp,
                p.life.stable,
                p.life.dead,
                p.pos,
                p.stun,
                p.life.prone,
                p.divine,
                p.rage,
                p.life.failed,
                p.life.passed,
                len(p.used),
                p.stock.get("lay"),
            )
            for p in self.party
        )

    def settle_trail(self):
        # A full idle round is sufficient only after all mandatory saving
        # throws are settled. Never poll a known impossible Medicine check.
        require(self.tick == self.last.rnd, "already settled")
        for j in range(24):
            if not any((not q.hp and not q.life.dead) or (q.stun and q.hp) for q in self.party) and not any(
                q.life.dead for q in self.team
            ):
                break
            self.tick = self.last.rnd + j
            order = self.queue[self.last.order + 1 :] if not j else self.queue
            start = self.fingerprint()
            self.unplayed = {k for k in order if type(k) is int}
            for k in order:
                if type(k) is int:
                    self.after_turn(k)
            self.audit()
            forced = any(p.life.dying or p.hp and p.stun for p in self.party)
            if j and not forced and self.fingerprint() == start:
                break
        self.goods.check()
        require(not any(q.life.dying for q in self.party), "unfinished death saves")
        self.review["extraRounds"] = self.tick - self.last.rnd
        self.review["awake"] = sum(p.awake for p in self.team)
        self.review["dead"] = sum(p.life.dead for p in self.team)
        self.review["stable"] = sum(p.life.stable for p in self.team)
        self.review["patrolDead"] = sum(p.life.dead for p in self.men)
        self.review["sameRound"] = int(any(a[0] == self.last.rnd for a in self.actions))
        self.review["castAtClear"] = int(
            any(a[0] == self.last.rnd and a[3] in ("Raise Dead", "Revivify") for a in self.actions)
        )
        self.review["slots"] = sum(len(p.used) for p in self.team)
        self.review["allWalk"] = int(all(p.awake for p in self.team))
        return self.review
