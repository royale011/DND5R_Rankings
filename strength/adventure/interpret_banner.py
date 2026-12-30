"""An isolated Banneret test, paid from the same Second Wind pool as Tactical Mind."""

import gzip
import json
import sys
from pathlib import Path

from . import interpret_bank as bank
from . import interpret_options as options
from .chain_catalog import require
from .station_trials import dispatch

PLANS = ("down", "hurt", "early")


def assist(plan, own, maximum, hp, cap):
    require(plan in PLANS and 0 <= hp <= cap and 0 <= own <= maximum, "invalid casualty")
    if not 0 < own < maximum or hp == cap:
        return False
    return (
        not hp
        or plan == "hurt"
        and own * 2 <= maximum
        or plan == "early"
        and min(own * cap, hp * maximum) * 2 <= cap * maximum
    )


class Banner(bank.Mind):
    # Only this predeclared, charisma -1 card. One beneficiary in the original four.
    group_policy = "down"

    def turn_start(self, p):
        if p.i == self.hero:
            self.shouts.pop(p.i, None)
        super().turn_start(p)

    def check_request(self, test, uid):
        if self.owner in self.shouts.get(self.hero, ()):
            test = test._replace(advantage=True)
        return super().check_request(test, uid)

    def roll(self, event, n=20):
        first = super().roll(event, n)
        if event in ("death", "arrival-save", "medicine") and self.owner in self.shouts.get(self.hero, ()):
            require(n == 20, "not a d20")
            return max(first, super().roll(event + "/team", 20))
        return first

    def player_turn(self, p):
        if (
            p.i == self.hero
            and not self.finished
            and not self.committed_trip
            and p.awake
            and p.bonus
            and p.stock["wind"]
            and "group" not in self.receipt
            and self.live()
        ):
            require(
                p.level("Fighter") == 13 and p.card.school == "Banneret" and p.card.stats[5] == -1,
                "wrong fighter",
            )
            choices = [
                q
                for q in self.team
                if q is not p
                and not q.life.dead
                and self.sight(p, q, 30)
                and assist(self.group_policy, p.hp, p.life.maximum, q.hp, q.life.maximum)
            ]
            if choices:
                q = min(choices, key=lambda h: (h.hp > 0, not h.life.dying, h.hp, h.i))
                before = (p.hp, q.hp, p.stock["wind"])
                p.debit("wind")
                p.bonus = False
                own = self.roll("wind", 10)
                ally = self.roll("group-recovery", 4)
                self.heal(p, p, 13 + own, "Second Wind")
                self.heal(p, q, 13 + ally, "Group Recovery")
                self.shouts[p.i] = {q.i}
                self.receipt["group"] = [
                    self.tick,
                    p.i,
                    q.i,
                    p.pos,
                    q.pos,
                    before,
                    (p.hp, q.hp, p.stock["wind"]),
                    p.life.maximum,
                    q.life.maximum,
                    own,
                    ally,
                ]
        return super().player_turn(p)


def replay(case, inputs, stored):
    s, order, trio = case
    hero = order.index(0)
    jobs, options_, panels, cost = inputs
    rng = bank.trial.base.Stream(s)
    crew = [rng.hand(options_[trio[k - 1]], i) if k else None for i, k in enumerate(order)]
    forms = [""] * 4
    base = list(bank.expand(stored[2]))
    require(stored[:2] == [s, hero], "incorrect seats")
    j = next(j for j, (k, deck) in enumerate(jobs) if k[0] == options.BANNER)
    crew[hero] = rng.hand(jobs[j][1], hero)
    records = []
    for m, (mode, panel) in enumerate(sorted(panels.items())):
        r, updated = base[2 * j + m]
        start = updated or r
        trials = []
        for plan in PLANS:
            cls = type("Recovery", (Banner,), {"group_policy": plan})
            row = bank.fight.attempt(crew, forms, hero, s, mode, panel, cost, bank.ARM, battle=cls)
            if "group" not in row[1]:
                require(bank.digest(row) == bank.digest(start), "change without recovery")
            trials.append(row)
        records.append([mode, start, trials])
    return s, hero, records


def part(args):
    *folders, health, prior, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    inputs = bank.trial.load(folders, health, "whole")
    result = []
    for case in sorted(bank.trial.cases("whole"))[i::n]:
        stored = json.loads(gzip.decompress((prior / f"{case[0]}.json.gz").read_bytes()))
        result.append(replay(case, inputs, stored))
    (out / f"{i}.json").write_text(json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        part(sys.argv[2:])
    else:
        dispatch("interpret_banner", sys.argv[1:-1], int(sys.argv[-1]))
