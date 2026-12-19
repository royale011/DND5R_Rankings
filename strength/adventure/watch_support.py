"""Optional deployments bounded by arrival, lives, one concentration and the original clock."""

import json
import sys
from collections import Counter
from functools import lru_cache
from heapq import heappop, heappush
from pathlib import Path

from . import watch_carry as crossing
from . import watch_day as day
from . import watch_teams as teams
from .chain_catalog import require
from .fort_access import examine
from .fort_map import cells, neighbours, shortest, travel
from .fort_trials import SIGNATURE, load
from .pyarados import TRAIL
from .station_trials import dispatch
from .watch_recovery import March
from .watch_trail import ZERO, Ambush

ARMS = ("closed", "mage", "knight", "escort", "escortKnight", "escortMage")
FIELDS = (
    "joined",
    "delay",
    "court",
    "roof",
    "clear",
    "opened",
    "late",
    "fly",
    "sent",
    "patrolLoss",
    "dead",
    "up",
    "window",
    "slots",
    "shot",
    "force",
    "walk",
    "prayer",
)


class Defence(March):
    flier = None

    def readout(self, stats):
        return list(stats)

    def escort(self, game):
        self.escorts = []
        self.patrol = {}
        delta = self.committed.range_ft // 5 - 3
        for j, q in enumerate(game.men):
            if not q.awake:
                continue
            h = crossing.carry(q)
            h.pos = ((-3, -6 - delta), (0, -6 - delta), (1, -7 - delta))[j]
            h.i = len(self.party)
            self.party.append(h)
            self.patrol[h.i] = TRAIL[j]
            self.escorts.append(h)
        self.audit()

    def rolls(self):
        super().rolls()
        # Two identical veterans share an initiative roll. Extra allies
        # never affect the address of a PC or monster roll.
        if self.escorts:
            self.order = [t for t in self.order if t[2] not in self.patrol]
            for t in self.escorts:
                tag = "veterans" if t.size == 1 else "centaur"
                self.order.append((-(t.init + self.dice.d("fort/support/" + tag)), 1, t.i))
            self.order.sort()

    def rejoin(self, p):
        pass

    def player_turn(self, p):
        if p.i < 4:
            return super().player_turn(p)
        if p.life.dying:
            p.life.death_save(self.roll("death"), self.aura(p))
        if not p.awake or Ambush.help_fallen(self, p):
            return
        self.rejoin(p)
        if not p.awake:
            return
        # Guard the approach while shooting at visible attackers. Close
        # to the open doors if none is visible, never read a hidden target.
        if not self.order_targets(p) and not p.busy:
            reserved = tuple(sorted(t for u in self.present() if u is not p for t in u.tiles))
            block = tuple(sorted(t for u in self.live() if u.awake for t in u.tiles))
            self.walk(
                p,
                shortest(
                    self.mode,
                    p.pos,
                    p.size,
                    (0, 2),
                    1,
                    5,
                    block,
                    reserved,
                    p.parity,
                    self.path_limit,
                    floor=self.floor,
                ),
            )
        if p.awake:
            for j in range(2):
                options = self.order_targets(p)
                if not options:
                    return
                q = options[0]
                self.record["shot"] += 1
                Ambush.martial(self, p, q, f"rear/{j}")

    def opportunity(self, p, q):
        if p.card and p.i >= 4:
            p.react = False
            Ambush.martial(self, p, q, "rear/oa")
        else:
            super().opportunity(p, q)

    def arrivals(self, p):
        # Upper bound on the same ten-minute Fly. Use a clear 20-ft
        # approach to the collapse and a 40-ft descent in one turn.
        # If unavailable, the ordinary route is taken instead.
        elapsed = self.committed.elapsed + self.tick - self.start - 1
        if p.i == self.flier and elapsed < 100 and p.entry_delay == 90:
            occupied = {t for q in self.present() for t in q.tiles}
            space = next(
                (c for c in ((-5, 8), (-5, 7), (-6, 8)) if set(cells(c, p.size)) <= self.floor - occupied),
                None,
            )
            if space:
                p.pos = space
                p.in_transit = False
                p.active = True
                p.rushed = False
                self.pending.remove(p.i)
                p.arrival = (False, False, 0)
                self.record["fly"] += 1
                self.note("land", p.i, space, "fly", 60)
                return True
        return super().arrivals(p)

    def account(self):
        self.station.trail_alive = (self.station.trail_alive - frozenset(self.patrol.values())) | {
            self.patrol[q.i] for q in self.escorts if q.hp or q.life.stable
        }
        self.station.trail_dead = self.station.trail_dead | frozenset(
            self.patrol[q.i] for q in self.escorts if q.life.dead
        )
        self.station.trail_alive = frozenset(self.station.trail_alive)

    def open_office(self):
        self.account()
        return any(q.awake for q in self.party[:4]) and super().open_office()


@lru_cache(2048)
def exact_walk(mode, floor, origin, size, dest):
    """Meet at a specified anchor of the entire footprint, even for a Large ally."""
    require(set(cells(dest, size)) <= floor, "bad assembly cell")
    cost = {(origin, 0): 0}
    queue = [(0, origin, 0)]
    while queue:
        price, p, parity = heappop(queue)
        if price != cost[p, parity]:
            continue
        if p == dest:
            return price
        for q, *_ in neighbours(p, size, floor):
            step, next_phase = travel(mode, (p, q), size, parity, floor=floor)
            if price + step >= cost.get((q, next_phase), 10000):
                continue
            cost[q, next_phase] = price + step
            heappush(queue, (price + step, q, next_phase))
    return None


def muster(g):
    ticks = 0
    for j, q in enumerate(g.men):
        if not q.awake:
            continue
        dest = ((-2, ZERO + 13), (1, ZERO + 13), (2, ZERO + 12))[j]
        price = exact_walk(g.mode, g.floor, q.pos, q.size, dest)
        if price is None:
            return None
        ticks = max(ticks, (price + q.speed // 2 * int(q.life.prone) + q.speed - 1) // q.speed)
    return ticks


def trial(g, crew, idx, mode, panel, seed, walk, arm, *, trace=False, controller=Defence):
    with_team = arm.startswith("escort")
    delay = muster(g) if with_team else 0
    require(delay is not None, "unverified assembly")
    extra = max(0, delay - walk)
    f, care = day.arrival(g, crew, mode, panel, seed, walk + extra, "prayer", trace=trace, station=controller)
    if with_team:
        f.escort(g)
    else:
        f.escorts = []
        f.patrol = {}
    f.flier = "Garos" if arm.lower().endswith("knight") else "Omina" if arm.lower().endswith("mage") else None
    r = f.play()
    f.account()
    present = any(q.awake for q in f.party[:4])
    alt = examine(f, r) if present and r["clear"] and not r["met"] else Counter()
    earned = int(bool(present and (r["allied"] or alt["force"])))
    stats = (
        1,
        extra,
        r["court"],
        r["roof"],
        r["clear"],
        earned,
        int(f.roofAt is not None and f.committed.elapsed + f.roofAt - f.start < 100),
        f.record["fly"],
        len(f.escorts),
        sum(h.life.dead for h in f.escorts),
        sum(h.life.dead for h in f.party[:4]),
        sum(h.hp > 0 for h in f.party[:4]),
        int(r["stop"] == "window"),
        sum(len(h.used) for h in f.party[:4]),
        f.record["shot"],
        alt["force"],
        walk,
        care.count["prayer"],
    )
    return f.readout(stats), f


def one(prior, options, maps, controller=Defence):
    seed, order, groups, data = prior
    result = {}
    for label, records in data.items():
        group, mode = label.split("/")
        trio = tuple(groups[group])
        out = []
        for who, (road, station) in zip(teams.OPTIONS, records, strict=True):
            if not station:
                out.append([])
                continue
            crew, idx = teams.arrange(trio, who, options, seed, tuple(order))
            g = Ambush(crew, seed, mode, maps[mode])
            g.play()
            state, walk = day.junction(g, idx)
            require(road == [state[k] for k in day.EVENTS] and walk is not None, "different history")
            base = dict(zip(day.AT_STATION, station[day.PROBES.index("prayer")], strict=True))
            cases = []
            for arm in ARMS:
                if arm in ("mage", "knight") and not base["earlyFly"]:
                    cases.append(cases[0])
                    continue
                if arm in ("escortMage", "escortKnight") and not cases[3][FIELDS.index("late")]:
                    cases.append(cases[3])
                    continue
                try:
                    row, _ = trial(g, crew, idx, mode, maps[mode], seed, walk, arm, controller=controller)
                except Exception as exc:
                    raise ValueError((label, seed, who, arm)) from exc
                cases.append(row)
                if arm == "closed" and controller is Defence:
                    now = dict(zip(FIELDS, row, strict=True))
                    require(
                        all(
                            now[k] == base[k] for k in ("court", "roof", "clear", "opened", "window", "dead")
                        ),
                        "different station",
                    )
            out.append(cases)
        result[label] = out
    return seed, result


def work(args, controller=Defence):
    *paths, old, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    options = teams.choices(load(paths, SIGNATURE))
    maps, _ = day.fields()
    original = json.loads((old / "sums.json").read_bytes())
    rows = [one(r, options, maps, controller) for r in original[i::n]]
    (out / f"{i}.json").write_text(json.dumps(rows), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("watch_support", sys.argv[1:-1], int(sys.argv[-1]))
