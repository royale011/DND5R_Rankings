"""L28. Test the actual interval between picking up the rod and leaving together.

This is a local choice at a known common formation. When the bounded
attempt ends, retain a checkpoint for the shaft. Never award an escape
for standing at the top of it.
"""

from collections import Counter
from types import SimpleNamespace

from .chain_catalog import require
from .roles_flight import Departure
from .roles_loadout import uses
from .timely_aid import methods

POLICIES = ("forced", "initiative", "recover", "unwarned", "again", "agreed")
READOUT = (
    "released",
    "qualified",
    "tried",
    "paid",
    "fizzled",
    "arrived",
    "early",
    "savedAfterDown",
    "roundTwo",
    "passengersDown",
    "departedDown",
    "carriedOut",
    "fallen",
    "downBeforeAttempt",
    "gotTurn",
    "raised",
    "healedTooLate",
    "dropped",
    "retrieved",
    "loss",
    "saves",
    "dead",
    "stage",
    "stageTurns",
    "remaining",
    "ward",
    "attacks",
    "spentAid",
    "source",
    "otherSource",
)


class Gate(Departure):
    """A planned extraction in a stationary group under real sentinel pressure."""

    def __init__(self, *args, policy, hero):
        require(policy in POLICIES, "unregistered attempt")
        super().__init__(*args, method="formedPortal", hero=hero)
        self.policy = policy
        self.stats = Counter()
        self.turn = 0
        self.logbook = []
        self.lifted = set()
        self.hit_first = set()
        self.guards = [
            SimpleNamespace(
                i=f"guard/{j}", card=None, active=True, pos=item["guard"], life=SimpleNamespace(dead=False)
            )
            for j, item in enumerate(self.shaft)
        ]
        require(len({tuple(p.pos) for p in [*self.party, *self.guards]}) == 8, "occupied position")

    def roll(self, key, n=20):
        if self.turn and key in ("medicine", "hands"):
            key = f"r/{self.turn}/{self.owner}/{key}"
        return super().roll(key, n)

    def total(self, key, n, faces):
        return super().total(f"{self.turn}/{key}", n, faces)

    def counter(self, source, key):
        # No other opponent or spell storage has been established here.
        require(source.card, "unpriced spell")
        return False

    def turn_order(self):
        # The four constructs have one shared roll. Resolve ties by their
        # side going first; no player knows the actual comparison in advance.
        g = self.roll("window/defenders") - 1
        scores = []
        for p in self.party:
            face = self.advantage(
                f"window/initiative/{p.i}", p.card.kit.origin.advantage, self.policy == "unwarned"
            )
            scores.append((-(face + p.init), 1, p.i))
        scores.append((-g if self.policy != "forced" else -100, 0, "defenders"))
        return [uid for _, _, uid in sorted(scores)]

    def fall(self, q):
        self.stats["fallen"] |= 1 << q.i
        q.dodge = False
        if q.carry:
            self.stats["dropped"] += 1
            q.carry = False
            self.loose = True
        if not self.stats["tried"]:
            self.stats["downBeforeAttempt"] |= 1 << q.i
        if q.i in self.lifted:
            self.stats["healedTooLate"] |= 1 << q.i
        self.logbook.append(["down", self.turn, q.i])

    def defenders(self):
        self.stats["ward"] += 1
        for j, g in enumerate(self.guards):
            # The printed override makes these sentinels Medium. Defend
            # the same sector, retarget an active intruder within reach.
            for k in range(2):
                options = [q for q in self.party if q.hp and self.sight(g, q, 10)]
                if not options:
                    break
                q = min(options, key=lambda t: (t.i != j, self.dist(g, t), t.i))
                self.stats["attacks"] += 1
                key = f"sentinel/{j}/{k}" if self.turn == 1 else f"following/{j}/{k}"
                close = self.dist(g, q) <= 5
                face = self.advantage(
                    key + "/hit",
                    q.life.prone and close,
                    q.dodge or q.life.prone and not close or uses(q, "Hunter") and (j, q.i) in self.hit_first,
                )
                ac = q.ac + 5 * q.shield
                total = face + 7
                total = self.contest(
                    g, q, key, None, face, 20, total, face == 20 or face != 1 and total >= ac
                )
                if (
                    (face == 20 or face != 1 and total >= ac)
                    and q.react
                    and not q.shield
                    and self.spell(q, "Shield", 1)
                ):
                    q.react = False
                    q.shield = True
                    ac += 5
                if face == 1 or face != 20 and total < ac:
                    continue
                self.hit_first.add((j, q.i))
                n = 4 if face == 20 else 2
                damage = self.rng.dice(key + "/fist", n, 6) + 4 + self.rng.dice(key + "/force", n, 6)
                if q.react and q.level("Rogue") >= 5:
                    q.react = False
                    damage //= 2
                elif q.react and q.level("Monk") >= 3:
                    q.react = False
                    damage = max(
                        0, damage - self.roll(key + "/deflect", 10) - q.card.stats[1] - q.level("Monk")
                    )
                self.wound(q, damage, key, "fist")
                if not q.hp:
                    self.fall(q)

    def raise_one(self, p):
        for q in sorted(self.party, key=lambda q: (not q.life.dying, self.dist(p, q), q.i)):
            if q.hp or q.life.dead:
                continue
            can = next(
                (k for k, r in methods(p, current=True, main=p.main, bonus=p.bonus) if self.sight(p, q, r)),
                None,
            )
            if not can:
                continue
            if can == "hands" and p.bonus:
                p.debit("focus")
                p.bonus = False
                self.heal(p, q, self.roll("hands", 10) + p.card.stats[4], "hands")
            elif can == "mass":
                rank = self.cast(p, "Mass Healing Word", 3, "mass")
                require(rank > 0, "unpaid rescue")
                p.bonus = False
                amount = self.total("mass", rank - 1, 4) + p.aid.mass
                for h in self.party:
                    if not h.hp and self.sight(p, h, 60):
                        self.heal(p, h, amount, "mass")
            else:
                require(self.aid_one(p, q), "no rescue spent")
            self.stats["spentAid"] += 1
            return

    def heal(self, p, q, amount, name):
        down = not q.hp
        super().heal(p, q, amount, name)
        if down and q.hp:
            self.stats["raised"] |= 1 << q.i
            self.lifted.add(q.i)
            self.logbook.append(["raised", self.turn, p.i, q.i, name])

    def take(self, p):
        if self.loose and self.dist(p, self.party[self.holding]) <= 5:
            p.carry = True
            self.holding = p.i
            self.loose = False
            self.stats["retrieved"] += 1

    def can_read(self, p):
        return (
            p.awake
            and "Teleport" in p.available
            and p.slot(7)
            and all(self.sight(p, q, 10) for q in self.party)
        )

    def send(self, p):
        if not p.main or not self.can_read(p) or self.loose:
            return False
        down = sum(not q.hp for q in self.party)
        if down and self.policy != "agreed":
            return False
        if self.stats["paid"] and (self.policy not in ("again", "agreed") or self.stats["paid"] >= 2):
            return False
        p.main = False
        require(
            self.spell(p, "Teleport", 7) == 7 and p.spent and sum(q.carry for q in self.party) == 1,
            "unpaid passage",
        )
        self.stats["tried"] = 1
        self.stats["paid"] += 1
        self.stats["source" if self.hero == p.i else "otherSource"] += 1
        self.stats["passengersDown"] += down
        ok = self.save(p, 2, 15, f"portal/{p.i}", important=True)
        self.logbook.append(["transport", self.turn, p.i, down, int(ok)])
        if not ok:
            self.stats["fizzled"] += 1
            return True
        self.stats.update(
            arrived=1,
            early=int(not self.stats["ward"]),
            savedAfterDown=int(bool(self.stats["fallen"])),
            roundTwo=int(self.turn == 2),
            departedDown=down,
            carriedOut=int(bool(down)),
        )
        return True

    def act(self, p):
        p.reset()
        p.main = True
        if p.life.dying:
            self.stats["saves"] += 1
            p.life.death_save(self.roll(f"window/save/{self.turn}/{p.i}"), self.aura(p))
        if not p.awake:
            return
        # Stay in the declared formation, with sufficient speed to stand.
        require(p.can_move and p.speed >= 5, "unable to stand")
        p.life.prone = False
        if p.i in self.lifted:
            self.lifted.remove(p.i)
            self.stats["gotTurn"] |= 1 << p.i
        self.take(p)
        if self.send(p):
            return
        self.raise_one(p)
        if not self.send(p) and p.main:
            p.main = False
            p.dodge = True

    def checkpoint(self):
        state = self.release_piece()
        if not state:
            return self.stats
        require(state.held and state.alert, "not holding the piece")
        self.stats["released"] = 1
        for p in self.party:
            p.carry = p.i == self.holding and bool(p.hp)
            if not p.hp:
                self.fall(p)
            p.life.prone = not p.hp or not self.save(p, 1, 14, f"shake/{p.i}", important=True)
        # Only test crews that reached this condition with a known route
        # to the oval. Others owe a physical retreat and stay in the denominator.
        if not any(self.can_read(p) for p in self.party):
            return self.stats
        self.stats["qualified"] = 1
        order = self.turn_order()
        self.logbook.append(order)
        for j in (1, 2):
            self.turn = j
            self.tick += 1
            for i in order:
                self.owner = i
                for p in self.party:
                    p.spent = False
                if i == "defenders":
                    self.hit_first.clear()
                    self.defenders()
                else:
                    self.act(self.party[i])
                if self.stats["arrived"]:
                    break
            if self.stats["arrived"] or self.policy in ("forced", "initiative"):
                break
            if self.stats["paid"] and self.policy == "recover":
                break
            if not any(p.hp or p.life.dying for p in self.party):
                break
            if not any("Teleport" in p.available and p.slot(7) for p in self.party):
                break
        r = self.stats
        if not r["arrived"]:
            r["loss"] = int(self.loose)
            r["stage"] = int(not self.loose and all(p.awake for p in self.party))
            r["stageTurns"] = self.turn * r["stage"]
            r["remaining"] = (9 - self.turn) * r["stage"]
        for p in self.party:
            p.check()
            r["dead"] += int(p.life.dead)
        require(
            r["arrived"] + r["fizzled"] == r["paid"] == r["source"] + r["otherSource"]
            and r["arrived"] <= r["tried"] <= r["qualified"] <= r["released"]
            and not (r["arrived"] and (r["dead"] or self.loose))
            and r["stage"] + r["arrived"] <= 1
            and r["stageTurns"] + r["remaining"] == r["stage"] * 9,
            "unverified return",
        )
        return r
