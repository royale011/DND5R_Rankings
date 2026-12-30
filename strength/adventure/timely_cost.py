"""A larger heal is a separate decision, not free protection for the minimum payment."""

import json
import sys
from collections import Counter
from pathlib import Path

from . import secure_portal as portal
from . import timely_order as turns
from . import timely_station as station
from . import timely_trials as base
from .chain_catalog import require
from .roles_loadout import choose
from .station_trials import dispatch

# Maximum slot and pool per intervention. Never recycle the seventh.
BUDGET = {"standard": (0, 0), "pool": (0, 65), "third": (3, 25), "sixth": (6, 65), "exposed": (6, 65)}
COST = (
    "watch",
    "high",
    "poolSize",
    "rank",
    "mainPaid",
    "bonusPaid",
    "stoppedHeal",
    "restored",
    "dieCount",
    "first",
    "second",
    "third",
    "fourth",
    "fifth",
    "sixth",
    "lay",
    "word",
    "touch",
    "heal",
    "focal",
)


def options_for(g, p, q, policy):
    cap, amount = BUDGET[policy]
    close = g.sight(p, q, 5)
    options = []
    if p.bonus and p.stock["lay"] and close and amount:
        points = min(p.stock["lay"], amount, q.life.maximum)
        if points > 1:
            options.append((points, 1, 0, "lay", points))
    if not p.rage and not p.silenced and not p.spent and cap:
        for rank, num in enumerate(p.slots[:cap], 1):
            if not num:
                continue
            if p.main and "Heal" in p.available and rank >= 6:
                options.append((70, 0, -rank, "heal", rank))
            if p.main and "Cure Wounds" in p.available and close:
                options.append((9 * rank + p.card.dc - 13, 0, -rank, "touch", rank))
            if p.bonus and p.aid.heal is not None and "Healing Word" in p.available:
                options.append((5 * rank + p.aid.heal, 1, -rank, "word", rank))
    return options


def choice(g, p, q, policy):
    return max(
        options_for(g, p, q, policy), default=None, key=lambda v: (min(v[0], q.life.maximum), v[1], v[2])
    )


class Invest(station.Timing):
    tendency = "standard"

    def attach(self, *args):
        super().attach(*args)
        for h in self.party[:4]:
            if h.active:
                self.witnesses.setdefault(h.i, turns.Order(h.i))

    def aid_one(self, p, q, *, commander=False):
        if (
            self.budget != "standard"
            and not commander
            and not self.finished
            and not self.committed_trip
            and p.i < 4
            and q.i < 4
            and p.awake
            and p.main
            and self.owner == p.i
            and not q.hp
            and self.sight(p, q, 60)
        ):
            group = [h for h in self.party[:4] if h.active]
            if (
                sum(not h.hp for h in group) == 1
                and station.severe(group)
                and station.visible(self, p, group)
            ):
                threats = station.hazards(self, p, q, p)
                if threats and (
                    self.budget == "exposed"
                    or any(self.witnesses[p.i].before(t, q.i) is True for t in threats)
                ):
                    self.logbook["watch"] += 1
                    plan = choice(self, p, q, self.budget)
                    if plan:
                        return self.pay_aid(p, q, *plan[-2:])
        return super().aid_one(p, q, commander=commander)

    def pay_aid(self, p, q, name, cost):
        require(
            p.awake
            and not q.life.dead
            and not q.hp
            and self.sight(p, q, 5 if name in ("lay", "touch") else 60),
            "unreachable patient",
        )
        bonus = name in ("lay", "word")
        require((p.bonus if bonus else p.main) and self.owner == p.i, "absent action")
        self.logbook["high"] += 1
        self.logbook["focal"] += int(self.hero == p.i)
        self.logbook[name] += 1
        self.logbook["bonusPaid" if bonus else "mainPaid"] += 1
        if bonus:
            p.bonus = False
        else:
            p.main = False
        if name == "lay":
            p.debit("lay", cost)
            self.logbook["poolSize"] += cost
            amount = cost
        else:
            spell = {"word": "Healing Word", "touch": "Cure Wounds", "heal": "Heal"}[name]
            paid = self.cast(p, spell, cost, name)
            require(paid in (cost, -1), "different spend")
            if paid < 0:
                self.logbook["stoppedHeal"] += 1
                return True
            self.logbook["rank"] += paid
            self.logbook[COST[8 + paid]] += 1
            if name == "heal":
                amount = 70
            else:
                self.logbook["dieCount"] += 2 * paid
                amount = self.total(name, 2 * paid, 4 if bonus else 8) + (
                    p.aid.heal if bonus else p.card.dc - 13
                )
        self.heal(p, q, amount, name)
        self.logbook["restored"] += q.hp
        return True


def one(case, jobs, options, panels, cost):
    seed, seats, trio = case
    hero = seats.index(0)
    rng = base.base.Stream(seed)
    crew = [rng.hand(options[trio[k - 1]], i) if k else None for i, k in enumerate(seats)]
    forms = [""] * 4
    rec = []
    for key, weights in jobs:
        h = crew[hero] = rng.hand(weights, hero)
        forms[hero] = choose(key[0], h)
        for m, panel in sorted(panels.items()):
            game, route = base.path(tuple(crew), forms, hero, seed, m, panel, cost, False)
            output = {}
            for policy in BUDGET:
                if route and route.ready:
                    cls = type("Investment", (Invest,), {"budget": policy, "hero": hero})
                    log = portal.run(game, tuple(crew), hero, seed, panel, route, "first", behaviour=cls)
                else:
                    state, n = portal.frame(None, game)
                    log = Counter(safe=state.safe, dead=state.dead, slots=n)
                output[policy] = [log[k] for k in (*base.FIELDS, *COST)]
            rec.append([key[0], m, output])
    return [seed, rec]


def work(args):
    *folders, health, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    inputs = base.load(folders, health, "old")
    rows = [one(case, *inputs) for case in (base.cases("old") + base.cases("new"))[i::n]]
    (out / f"{i}.json").write_text(json.dumps(rows, separators=(",", ":")), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("timely_cost", sys.argv[1:-1], int(sys.argv[-1]))
