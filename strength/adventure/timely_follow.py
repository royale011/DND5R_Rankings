"""Revisit the first optional expenditure on each branch. One patient, same prefix."""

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
from .validation import digest


class Patient(price.Invest):
    def attach(self, *args):
        self.note_case = None
        self.watch_patient = False
        super().attach(*args)

    def pay_aid(self, p, q, name, cost):
        if self.note_case is None:
            self.watch_patient = True
            self.note_case = self.logbook["firstAid"] = {
                "when": self.tick - self.start,
                "actor": p.i,
                "target": q.i,
                "distance": self.dist(p, q),
                "planned": name,
                "price": cost,
                "available": list(p.slots),
                "pool": p.stock["lay"],
                "stunned": int(bool(q.stun)),
                "hp": [h.hp if h.active else -1 for h in self.party[:4]],
                "events": [],
            }
        if self.control:
            return station.Timing.aid_one(self, p, q)
        return super().pay_aid(p, q, name, cost)

    def patient(self, h):
        return self.watch_patient and not self.finished and getattr(h, "i", None) == self.note_case["target"]

    def player_turn(self, p):
        if self.patient(p):
            self.note_case["events"].append(["turn", int(p.awake), p.hp])
            self.watch_patient = False
        return super().player_turn(p)

    def damage(self, p, *args, **kwargs):
        old = p.hp
        r = super().damage(p, *args, **kwargs)
        if old > p.hp and self.patient(p):
            self.note_case["events"].append(["hit", self.owner, old, p.hp])
        return r

    def heal(self, p, q, amount, name):
        old = q.hp
        super().heal(p, q, amount, name)
        if self.patient(q) and q.hp > old:
            self.note_case["events"].append(["aid", p.i, name, q.hp])

    def landing(self):
        if self.watch_patient:
            self.note_case["events"].append(["depart", self.party[self.note_case["target"]].hp])
            self.watch_patient = False
        return super().landing()


def replay(case, jobs, options, panels, cost, screen):
    seed, seats, trio = case
    pos = seats.index(0)
    rng = trial.base.Stream(seed)
    actors = [rng.hand(options[trio[k - 1]], i) if k else None for i, k in enumerate(seats)]
    forms = [""] * 4
    out = []
    for key, hands in jobs:
        h = actors[pos] = rng.hand(hands, pos)
        forms[pos] = choose(key[0], h)
        crew = tuple(actors)
        for m, panel in sorted(panels.items()):
            arms = screen[key[0], m]
            chosen = [p for p, x in arms.items() if x[len(trial.FIELDS) + price.COST.index("high")]]
            if not chosen:
                continue
            game, route = trial.path(crew, forms, pos, seed, m, panel, cost, False)
            for plan in chosen:
                witnesses = []
                for control in (True, False):
                    cls = type("First", (Patient,), {"control": control, "hero": pos, "budget": plan})
                    result = portal.run(game, crew, pos, seed, panel, route, "first", behaviour=cls)
                    fields = trial.FIELDS if control else (*trial.FIELDS, *price.COST)
                    expected = arms["standard" if control else plan][: len(fields)]
                    require([result[k] for k in fields] == expected, "additional observation changed outcome")
                    witnesses.append(result["firstAid"])
                header = [{k: v for k, v in r.items() if k != "events"} for r in witnesses]
                require(header[0] == header[1], "different aid opportunities")
                out.append([key[0], m, plan, header[0], witnesses[0]["events"], witnesses[1]["events"]])
    return [seed, out]


def outcome(events):
    first = events[0] if events and events[0][0] == "aid" else None
    c = Counter(
        restored=first[3] if first else 0,
        woke=int(bool(first)),
        fell=int(any(x[0] == "hit" and not x[3] for x in events)),
    )
    end = events[-1] if events else None
    tag = "closed"
    if end and end[0] == "turn":
        tag = "active" if end[1] else "unavailable"
    if end and end[0] == "depart":
        tag = "left"
    for t in ("active", "unavailable", "left", "closed"):
        c[t] = int(tag == t)
    return c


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
    allcases = sorted(trial.cases("old") + trial.cases("new"))
    rows = []
    for case, (s, screen) in zip(allcases[i::n], data[i::n], strict=True):
        require(s == case[0], "wrong opening")
        rows.append(replay(case, *inputs, {(k, m): x for k, m, x in screen}))
    (out / f"{i}.json").write_text(json.dumps(rows, separators=(",", ":")), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("timely_follow", sys.argv[1:-1], int(sys.argv[-1]))
