"""An urgent stop after the ambush. Benefits and payments stay attached to their owners."""

from collections import Counter
from functools import lru_cache

from .chain_catalog import read, require
from .landro_return import Stream
from .watch_join import Approach


@lru_cache(None)
def die(name):
    # The nonclass reserve has no Hit Die entry. A second probe explicitly
    # gives it a 13d8 pool instead of inheriting a tested character's dice.
    if name == "Ref":
        return None
    entry = read("class/class-" + name.lower() + ".json", "/class/1")
    require(entry["source"] in ("XPHB", "EFA") and entry["name"] == name, "wrong Hit Dice")
    return entry["hd"]["faces"]


def restore(q, n):
    require(q.level("Warlock") == 13 and 0 < n <= q.slots0[4] - q.slots[4], "pact overdraw")
    q.slots[4] += n
    q.refilled.extend([5] * n)
    q.check()


class Care:
    def __init__(self, crew, seed, *, reserve_hd=False):
        self.crew = crew
        self.rng = Stream(seed)
        self.count = Counter()
        self.rounds = 0
        self.targets = set()
        self.used_by = set()
        self.hd = {q.i: 13 if q.name != "Ref" or reserve_hd else 0 for q in crew}
        require(len(crew) == 4 and len(self.hd) == 4 and all(q.awake for q in crew), "not assembled")

    def heal(self, q, amount):
        old = q.hp
        q.life.heal(max(1, amount))
        self.count["restoredHP"] += q.hp - old

    def rest(self, q):
        require(q.i not in self.targets and q.hp, "another prayer or absent target")
        self.targets.add(q.i)
        while self.hd[q.i] and q.hp < q.life.maximum:
            left = self.hd[q.i]
            self.hd[q.i] -= 1
            self.count["spentDice"] += 1
            amount = self.rng.number(f"after/hit/{q.i}/{left}", die(q.name) or 8) + q.card.stats[2]
            self.heal(q, amount)
        if q.level("Warlock") and (n := q.slots0[4] - q.slots[4]):
            restore(q, n)
            self.count["pact"] += n
        if q.level("Monk"):
            self.count["focus"] += 13 - q.stock["focus"]
            q.stock["focus"] = 13
        if q.level("Fighter"):
            self.count["surge"] += 1 - q.stock["surge"]
            q.stock["surge"] = 1
            q.stock["wind"] = min(4, q.stock["wind"] + 1)
        if q.level("Barbarian"):
            q.stock["rage"] = min(5, q.stock["rage"] + 1)
            q.relentless = 10
        # Do not also grant features that ask the caster to perform
        # another activity during an actual hour of rest.

    def prayer(self, priest):
        # Positions are the adjacent 2x2 muster formation. All four
        # targets remain within 30 feet for the entire Magic action.
        require(
            priest in self.crew
            and priest.level("Cleric") == 13
            and priest.awake
            and priest.i not in self.used_by
            and not self.targets,
            "invalid intervention",
        )
        self.used_by.add(priest.i)
        self.rounds += 1
        self.count["prayer"] += 1
        shared = self.rng.dice("after/prayer", 2, 8)
        for q in self.crew:
            self.heal(q, shared)
            self.rest(q)

    def ordinary(self):
        # Six rounds at most, one paid recovery per actor per turn.
        # Protect high slots and at least five points of Lay on Hands.
        for turn in range(6):
            spent = False
            for q in self.crew:
                q.spent = False
                low = [h for h in self.crew if h.hp * 2 <= h.life.maximum]
                if not low:
                    break
                wanted = min(low, key=lambda h: (h.hp / h.life.maximum, h.i))
                if q in low and q.stock["wind"]:
                    q.debit("wind")
                    self.count["wind"] += 1
                    self.heal(q, 13 + self.rng.number(f"after/wind/{turn}/{q.i}", 10))
                elif q.stock["lay"] > 5:
                    paid = min(q.stock["lay"] - 5, wanted.life.maximum * 3 // 4 - wanted.hp)
                    q.debit("lay", paid)
                    self.heal(wanted, paid)
                    self.count["lay"] += paid
                else:
                    name = next((key for key in ("Cure Wounds", "Healing Word") if key in q.available), None)
                    if not name or not 0 < q.slot(1) <= 3:
                        continue
                    rank = q.pay(name, 1)
                    dice = 8 if name == "Cure Wounds" else 4
                    modifier = q.card.dc - 13 if dice == 8 else q.aid.heal
                    require(rank >= 1 and modifier is not None, "unknown healing modifier")
                    amount = self.rng.dice(f"after/{name}/{turn}/{q.i}", 2 * rank, dice)
                    self.heal(wanted, amount + modifier)
                    self.count["careSlots"] += 1
                spent = True
            if not spent:
                break
            self.rounds += 1
        for q in self.crew:
            q.spent = False
            q.check()

    def apply(self, policy):
        require(policy in ("raw", "treat", "prayer", "spareDice", "fresh"), "unknown follow-up")
        if policy in ("prayer", "spareDice"):
            eligible = next((q for q in self.crew if q.level("Cleric") == 13), None)
            if eligible and any(q.hp * 2 <= q.life.maximum for q in self.crew):
                self.prayer(eligible)
        if policy not in ("fresh", "raw"):
            self.ordinary()
        return self.rounds


class March(Approach):
    def __init__(self, *args, metabolism=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.metabolism = metabolism
        self.recovered = set()

    def rolls(self):
        super().rolls()
        if self.metabolism:
            for p in self.party:
                if p.level("Monk") == 13 and p.stock["focus"] < 13 and p.hp and p.i not in self.recovered:
                    self.recovered.add(p.i)
                    p.stock["focus"] = 13
                    p.life.heal(13 + self.roll("metabolism/" + str(p.i), 10))
