"""Follow the same healer and patient. Later enemy choices cannot inform the rescue."""

import json
import sys
from pathlib import Path

from . import relief_station as station
from . import relief_trials as rt
from . import timely_trials as trial
from .chain_catalog import require
from .station_trials import dispatch
from .validation import digest


class Trace:
    def attach(self, *args):
        super().attach(*args)
        self.logbook["trail"] = []

    def record_choice(self, *detail):
        if self.patient is not None and not self.finished:
            self.logbook["trail"].append([self.tick - self.start, self.owner, *detail])

    def target(self, p, *a, **kw):
        q = super().target(p, *a, **kw)
        if q is not None:
            self.record_choice("aim", p.i, q.i, self.dist(p, q))
        return q

    def damage(self, p, amount, source, kind, **kw):
        before = p.hp
        slot = self.patient
        value = super().damage(p, amount, source, kind, **kw)
        if slot is not None and before != p.hp:
            self.record_choice("harm", p.i, source, before, p.hp)
        return value

    def attack(self, p, q, key, *a, **kw):
        self.record_choice("attack", p.i, q.i, key)
        return super().attack(p, q, key, *a, **kw)

    def cast(self, p, spell, rank, key, **kw):
        result = super().cast(p, spell, rank, key, **kw)
        if result:
            self.record_choice("cast", p.i, spell, result)
        return result

    def heal(self, p, q, amount, name):
        before = q.hp
        super().heal(p, q, amount, name)
        if q.hp > before:
            self.record_choice("heal", p.i, getattr(q, "i", "guard"), name, before, q.hp)

    def walk(self, p, route, **kw):
        start = p.pos
        result = super().walk(p, route, **kw)
        if p.pos != start:
            self.record_choice("walk", p.i, start, p.pos)
        return result


def compare(case, record, jobs, options, panels, cost):
    seed, seats, trio = case
    hero = seats.index(0)
    require((seed, hero) == tuple(record[:2]), "wrong replay")
    rng = trial.base.Stream(seed)
    crew = [rng.hand(options[trio[k - 1]], i) if k else None for i, k in enumerate(seats)]
    forms = [""] * 4
    rows = []
    for key, hands in jobs:
        name = key[0]
        card = crew[hero] = rng.hand(hands, hero)
        forms[hero] = trial.choose(name, card)
        for who, m, first, readings in record[2]:
            if name != who or not first:
                continue
            game, route = trial.path(tuple(crew), forms, hero, seed, m, panels[m], cost, False)
            arms = []
            for plan in ("stay", "once"):
                book = station.run(game, tuple(crew), hero, seed, panels[m], route, plan, Trace)
                require(
                    [book[k] for k in rt.FIELDS] == readings[station.PLANS.index(plan)]
                    and digest({**book["relief"], "public": first["public"]}) == digest(first),
                    "changed treatment",
                )
                arms.append(book["trail"])
            rows.append([name, m, arms])
    return seed, rows


def work(args):
    *folders, health, experiment, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    inputs = trial.load(folders, health, "old")
    records = json.loads((experiment / "sums.json").read_bytes())
    cases = sorted(trial.cases("old") + trial.cases("new"))
    rows = [compare(a, b, *inputs) for a, b in zip(cases[i::n], records[i::n], strict=True)]
    (out / f"{i}.json").write_text(json.dumps(rows, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("relief_trace", sys.argv[1:-1], int(sys.argv[-1]))
