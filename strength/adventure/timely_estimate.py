"""Test a limited alternative to always buying the largest available heal.

Conditional on allies sharing HP lost in sight. Each enemy contributes
only their most recently witnessed damaging turn, one victim at a time.
No future total, invisible damage, attack score or monster HP is queried.
"""

import json
import sys
from collections import Counter
from pathlib import Path

from . import secure_portal as portal
from . import timely_cost as price
from . import timely_station as station
from . import timely_trials as trial
from .chain_catalog import require
from .roles_loadout import choose
from .station_trials import dispatch
from .timely_follow import Patient
from .validation import digest


def buy(options, need):
    require(type(need) is int and need > 0, "no observed target")
    # Cover the estimated loss in expectation. Prefer a lower slot if
    # enough, then the bonus action. A pool can be sized point by point.
    best = max(options, key=lambda row: (min(need, row[0]), row[2], row[1]))
    return best[3], min(best[4], need) if best[3] == "lay" else best[4]


class Estimate(Patient):
    budget = "sixth"

    def attach(self, *args):
        self.observed = {}
        super().attach(*args)

    def damage(self, p, amount, source, kind, **kwargs):
        old = p.hp
        foe = self.enemy.get(self.owner)
        observers = []
        if (
            foe
            and foe.awake
            and old
            and isinstance(p.i, int)
            and p.i < 4
            and not self.finished
            and not self.committed_trip
        ):
            observers = [
                h.i for h in self.party[:4] if h.awake and self.sight(h, p, 120) and self.sight(h, foe, 120)
            ]
        result = super().damage(p, amount, source, kind, **kwargs)
        if old > p.hp:
            for i in observers:
                k = i, foe.i
                if k not in self.observed or self.observed[k][0] != self.tick:
                    self.observed[k] = self.tick, Counter()
                self.observed[k][1][p.i] += old - p.hp
        return result

    def pay_aid(self, p, q, name, cost):
        threats = station.hazards(self, p, q, p)
        lost = {
            t: max(self.observed[p.i, t][1].values())
            for t in threats
            if self.witnesses[p.i].before(t, q.i) is True and (p.i, t) in self.observed
        }
        if not lost:
            return station.Timing.aid_one(self, p, q)
        need = min(q.life.maximum, 1 + sum(lost.values()))
        kind, actual = buy(price.options_for(self, p, q, self.budget), need)
        first = self.note_case is None
        result = super().pay_aid(p, q, kind, actual)
        if first:
            self.note_case.update(witnessed=lost, need=need, largest=[name, cost])
        return result


def sample(case, jobs, options, panels, cost, screen):
    seed, seats, trio = case
    hero = seats.index(0)
    rng = trial.base.Stream(seed)
    actors = [rng.hand(options[trio[k - 1]], i) if k else None for i, k in enumerate(seats)]
    forms = [""] * 4
    results = []
    for key, hands in jobs:
        h = actors[hero] = rng.hand(hands, hero)
        forms[hero] = choose(key[0], h)
        for m, panel in sorted(panels.items()):
            group = screen[key[0], m]
            # Before the first trigger this policy is identical to standard.
            # With no eligible opportunity in sixth it cannot diverge.
            if not group["sixth"][len(trial.FIELDS) + price.COST.index("high")]:
                continue
            crew = tuple(actors)
            game, route = trial.path(crew, forms, hero, seed, m, panel, cost, False)
            pair = []
            for control in (True, False):
                cls = type("Size", (Estimate,), {"control": control, "hero": hero})
                log = portal.run(game, crew, hero, seed, panel, route, "first", behaviour=cls)
                data = [log[k] for k in (*trial.FIELDS, *price.COST)]
                if control:
                    require(
                        data[: len(trial.FIELDS)] == group["standard"][: len(trial.FIELDS)],
                        "baseline shifted",
                    )
                pair.append(log.get("firstAid"))
            if pair[0]:
                left, right = pair
                events = left.pop("events"), right.pop("events")
                require(left == right, "changed information")
                results.append([key[0], m, data, left, *events])
            else:
                require(
                    pair[1] is None and data[: len(trial.FIELDS)] == group["standard"][: len(trial.FIELDS)],
                    "unpriced difference",
                )
                results.append([key[0], m, data, None, [], []])
    return seed, results


def work(args):
    *folders, health, prior, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    data = json.loads((prior / "sums.json").read_bytes())
    require(
        digest(data)
        == json.loads(Path(__file__).with_name("timely_sources.json").read_bytes())["runs"]["invest"],
        "wrong cost trials",
    )
    inputs = trial.load(folders, health, "old")
    rows = []
    for case, (s, screen) in zip(
        sorted(trial.cases("old") + trial.cases("new"))[i::n], data[i::n], strict=True
    ):
        require(s == case[0], "different seed")
        rows.append(sample(case, *inputs, {(k, m): v for k, m, v in screen}))
    (out / f"{i}.json").write_text(json.dumps(rows, separators=(",", ":")), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("timely_estimate", sys.argv[1:-1], int(sys.argv[-1]))
