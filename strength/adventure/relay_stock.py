"""Owned supplies between AUD T13a and the station. All quantities are per actual owner."""

from dataclasses import dataclass
from functools import lru_cache

from .burden_sheets import kit
from .chain_catalog import require


@dataclass(frozen=True)
class Provision:
    recovered: int = 0
    spent_before: int = 0
    sold_topaz: bool = False
    diamond_available: bool = False
    lend: bool = True
    accept: bool = True
    access: str = "call"

    def __post_init__(self):
        require(self.access in ("call", "private", "marked"), "unknown transfer")
        require(
            type(self.recovered) is int
            and type(self.spent_before) is int
            and self.recovered in (0, 8)
            and 0 <= self.spent_before <= self.recovered,
            "unverified T13a cache",
        )
        require(
            all(type(v) is bool for v in (self.sold_topaz, self.diamond_available, self.lend, self.accept)),
            "unclear access",
        )


STOCK = {
    "ordinary": Provision(),
    "twoLeft": Provision(8, 6),
    "shared": Provision(8),
    "marked": Provision(8, access="marked"),
    "squad": Provision(8, access="private"),
    "personal": Provision(8, lend=False),
    "gem": Provision(0, 0, True, True),
    "supplied": Provision(8, 0, True, True),
    "refuse": Provision(accept=False),
}


@lru_cache(None)
def space(name):
    gear = kit(name, 13)
    return gear["normal100"] - gear["load100"]


class Satchels:
    def __init__(self, team, rule):
        require(len(team) == 4, "four original supply shares")
        self.rule = rule
        self.bottles = [0] * 4
        for j in range(rule.recovered - rule.spent_before):
            self.bottles[j % 4] += 1
        self.gems = [0] * 4
        self.cost = 0
        # The four advance gems in chapter 3 are topazes. A conditional
        # purchase uses one actual willing seller and a successful exchange.
        if rule.sold_topaz and rule.diamond_available:
            owner = next((q.i for q in team if "Revivify" in q.available), 0)
            self.gems[owner] = 1
            self.cost = 300
        self.before = tuple(self.bottles), tuple(self.gems)
        self.history = []
        self.informed = set()
        require(
            all(
                not (self.bottles[q.i] or self.gems[q.i])
                or space(q.name) >= 50 * self.bottles[q.i] + 10 * self.gems[q.i]
                for q in team
            ),
            "excess load",
        )

    def owners(self, kind):
        require(kind in ("potion", "diamond"), "unknown supply")
        return self.bottles if kind == "potion" else self.gems

    def holder(self, game, p, kind):
        stocks = self.owners(kind)
        if p.i < 4 and stocks[p.i]:
            return p.i
        if (
            p.i >= 4
            and self.rule.access != "marked"
            and (self.rule.access == "private" or p.i not in self.informed)
        ):
            return None
        if not self.rule.lend or getattr(p, "handled", False):
            return None
        for j, units in enumerate(stocks):
            other = game.party[j]
            if units and game.accessible(p, other, 5):
                return j
        return None

    def spend(self, g, p, kind, patient):
        owner = self.holder(g, p, kind)
        require(
            owner is not None and p.awake and g.accessible(p, patient, 5), "unreachable supply or patient"
        )
        pool = self.owners(kind)
        if owner != p.i:
            p.handled = True
        pool[owner] -= 1
        self.history.append((kind, owner, p.i, patient.i, g.tick))
        self.check()

    def check(self):
        require(all(n >= 0 for n in self.bottles + self.gems), "double spending")
        for k, stock in enumerate((self.bottles, self.gems)):
            for j, value in enumerate(stock):
                used = sum(a == ("potion", "diamond")[k] and b == j for a, b, *_ in self.history)
                require(value + used == self.before[k][j], "stock not conserved")
