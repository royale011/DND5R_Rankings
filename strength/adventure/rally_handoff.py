"""A physical reserve at the L27 lip. A rumble is a prearranged
cue to look, not a report on hidden enemies or the collector's HP.
"""

import itertools
from collections import Counter
from math import ceil

from .chain_catalog import require
from .grid_policy import choose, consistent
from .ironrot_grid import gap
from .reclaim_move import boards
from .reclaim_retry import Retry
from .reclaim_scene import dead, passed
from .timely_aid import methods


def rise(x):
    require(x in (0, 5), "missing lane")
    return [(x, 5, 70), *((x, 0, z) for z in (70, 75, 80, 85)), (x, 5, 85)]


def verify(mode, key, record):
    cells, steps, links, cross = record
    x, y, z = key
    require(cells == rise(x) and (y, z) in ((0, 5), (5, 5), (-5, 10), (10, 10)), "invalid upper landing")
    consistent(steps == [5, 5, 5, 5, 5], "unpriced rung")
    consistent(cross == 5, "the first diagonal after a vertical climb")
    # Two separate lips. No diagonal shortcut through the floor.
    dx, dy = abs(x - y) // 5, (z - 5) // 5
    consistent(links == 5 * (max(dx, dy) + (min(dx, dy) // 2 if mode == "alternating" else 0)), "upper reach")


def checked():
    maps, prior = boards()
    runs = {}
    for m in ("square", "alternating"):
        runs[m] = {}
        for x in (0, 5):
            q = rise(x)
            prices = [gap(m, a, b) for a, b in itertools.pairwise(q)]
            for y, z in ((0, 5), (5, 5), (-5, 10), (10, 10)):
                runs[m][x, y, z] = (q, prices, gap(m, q[-1], (y, z, 85)), gap(m, q[-2], (5 - x, 5, 85)))
    more = choose(runs, verify)
    failures = {**prior["quarantined"], **more["quarantined"]}
    return {k: v for k, v in maps.items() if k not in failures}, {
        "primary": "alternating" if failures else "square",
        "quarantined": failures,
    }


def slot_for(pos):
    """Neighboring landing for a visible touch. No knowledge of guards."""
    x, y, z = pos
    require(z == 85 and y in (5, 10), "unwitnessed approach")
    return 0 if x in (-5, 5) else 5


def layout(shaft, lead, buddy):
    x = slot_for(shaft[lead]["start"])
    at = next(i for i, p in enumerate(shaft) if tuple(p["start"]) == (x, 5, 85))
    require(at != lead and lead != buddy, "occupied landing")
    copy = list(shaft)
    copy[at], copy[buddy] = copy[buddy], copy[at]
    return copy


def stamp(g):
    safe = sum(1 << i for i in g.out if g.party[i].hp or g.party[i].life.stable)
    for i, (hp, used, stock) in getattr(g, "rear_vitals", {}).items():
        h = g.party[i]
        require(
            hp == h.hp and tuple(h.used) == used and stock == h.stock and safe & (1 << i), "remote assistance"
        )
    return [
        g.steps["delivered"],
        g.steps["returned"],
        g.steps["acquired"],
        safe,
        dead(g),
        passed(g),
        g.stats["arrived"],
        sum(len(p.used) for p in g.party),
        getattr(g, "assigned", 0),
        g.cost,
        getattr(g, "exposed", 0),
    ]


def pay_ascent(p):
    """One uninterrupted approach. No half-move saved for the next turn."""
    stand = p.speed // 2 if p.life.prone else 0
    need = stand + 10 + (15 if p.h.climbing else 30)
    budget = p.speed * (2 + int(p.h.entry.seat.swift))
    p.life.prone = False
    if need > budget:
        return False
    if need > p.speed:
        # Use the extra Dash to keep the action for touch, where available.
        if p.h.entry.seat.swift:
            p.bonus = False
        else:
            p.main = False
    if need > p.speed * 2:
        p.main = False
    return True


class Rescue(Retry):
    rule = "slot"
    strategy = "pause"
    observer = None
    ready_below = False
    holding_line = False
    saw_pass = False
    lead = None
    alarm = 1
    shock = False

    def start_escape(self):
        if self.strategy == "pause":
            self.waiting = True
            return False
        self.track = Counter()
        self.events = []
        self.treatment = "same" if self.strategy == "together" else "wait"
        result = super().start_escape()
        self.exposed = sum(1 << p.i for p in self.party if p.active)
        if result and self.ready_below:
            # When sharing one tied rope, give it to the standby first.
            # The collector can use the notches, jump if actually covered,
            # or wait for it. No second concurrent rope.
            self.line = self.observer if self.knot else self.lead
            self.holding_line = bool(self.knot)
            self.track["tied"] = int(self.knot)
            self.track["slipped"] = int(self.party[self.observer].life.prone)
        return result

    def turn_order(self):
        # Surprise is an optional ruling. It must not silently switch the
        # existing rules for passengers or repeat teleport attempts.
        prior = self.policy
        try:
            if self.shock:
                self.policy = "unwarned"
            return super().turn_order()
        finally:
            self.policy = prior

    def station(self, unused):
        if not self.requested:
            return False
        if not super().station(self.requested):
            self.track["noSplit"] = 1
            return False
        if self.strategy != "signal":
            return True
        i = self.observer
        require(i in self.rear and self.lead not in self.rear, "bad reserve")
        # As in a solo sortie, the collector takes both ropes and the key.
        # The helper has not made the 70-foot descent to L16.
        old = self.cost
        self.rear = self.rear - {i}
        self.out.remove(i)
        self.cost = 3 + ceil(70 / self.party[self.lead].speed)
        for lane, j in enumerate(sorted(self.rear)):
            p = self.party[j]
            self.cost += (
                ceil(10 / p.speed)
                + ceil(70 * (1 if p.h.climbing else 2) / p.speed)
                + ceil((60 + 10 * lane) / p.speed)
            )
            p.pos = [-35 - 5 * lane, 0, 0]
        self.tick += self.cost - old
        self.plan_name = "walk"
        self.shaft = layout(self.shaft, self.lead, i)
        self.ready_below = True
        x = self.shaft[i]["start"][0]
        self.party[i].pos = list(rise(x)[0])
        return True

    def release_piece(self):
        result = super().release_piece()
        if self.ready_below:
            # In the pickup phase the observer was out of sight, paid no
            # action and provided no aura. Rejoin at the actual alarm.
            h = self.party[self.observer]
            self.absent = self.absent - {h.i}
            h.active = True
            self.track["posted"] = 1
            require(not h.carry and self.second != h.i and not h.life.dead, "missing carrier")
        return result

    def sight(self, p, q, limit=500):
        if self.ready_below and self.observer in (p.i, q.i):
            h = self.party[self.observer]
            other = q if p is h else p
            if h.pos[2] == 70 and h.pos[1] == 5 and other.pos[2] > 70:
                return False
        return super().sight(p, q, limit)

    def fall(self, q):
        if self.ready_below and q.i == self.lead:
            self.track["down"] += 1
            self.events.append((self.turn, "down", q.i))
        super().fall(q)

    def heal(self, p, q, amount, name):
        before = q.hp
        super().heal(p, q, amount, name)
        if self.ready_below and p.i == self.observer and q.i == self.lead and not before and q.hp:
            self.track["rescued"] += 1
            self.events.append((self.turn, name, q.hp))

    def landing(self, p):
        # XPHB 25. Passing through an ally is allowed. The last step must
        # still end on free floor. The observer sees the floor on reaching
        # the open lip. Both candidate steps have the same movement price.
        path = self.shaft[p.i]
        x = path["start"][0]
        route = rise(x)
        if any(self.occupied(p, cell) for cell in route[1:-1]):
            self.track["passedAlly"] += 1
        if not self.occupied(p, path["start"]):
            return path["start"]
        alt = [5 - x, 5, 85]
        if self.occupied(p, alt):
            return None
        j = next(j for j, other in enumerate(self.shaft) if list(other["start"]) == alt)
        require(j != self.lead and not self.party[j].active, "cannot change an active return path")
        self.shaft[p.i], self.shaft[j] = self.shaft[j], self.shaft[p.i]
        self.track["steppedAside"] += 1
        return self.shaft[p.i]["start"]

    def attend(self, p):
        if not self.begin(p):
            return
        q = self.party[self.lead]
        if self.turn < self.alarm:
            p.life.prone = False
            p.main = False
            p.dodge = True
            return
        # The alarm says nothing about which creature went down. Climb
        # unless the observer actually saw the collector pass.
        if not pay_ascent(p):
            self.track["slow"] += 1
            return
        if not self.holding_line:
            check = p.h.entry.seat.actor["Athletics"]
            if max(check.floor, self.roll(f"support/climb/{p.i}")) + check.modifier < 12:
                self.track["missedClimb"] += 1
                return
            p.climbing = True
        dest = self.landing(p)
        if dest is None:
            self.track["blocked"] += 1
            return
        p.pos = dest
        self.track["arrived"] = self.turn
        self.track["sawStanding"] = int(q.hp > 0)
        self.track["foundDead"] = int(q.life.dead)
        self.track["downBefore"] = int(self.track["down"] > 0)
        self.events.append((self.turn, "saw", int(q.hp > 0)))
        self.holding_line = False
        if self.line == p.i:
            self.line = None
        self.take(p)
        if q.life.dying or q.life.stable:
            seen = self.sight(p, q, 60)
            self.track["sawDown"] = int(seen)
            if seen:
                self.track["couldAct"] = int(
                    any(self.sight(p, q, r) for _, r in methods(p, current=True, main=p.main, bonus=p.bonus))
                )
                self.raise_one(p)
                self.track["firstLift"] = int(q.hp > 0)
        if p.main:
            p.main = False
            p.dodge = True

    def move(self, p):
        if (
            self.ready_below
            and p.i == self.observer
            and not self.track["arrived"]
            and not self.track["turned"]
        ):
            if not self.saw_pass:
                return self.attend(p)
            # Join the descent at the *actual* rung, using an action
            # to step onto the line. Do not restart at the engine room.
            if not self.begin(p):
                return
            path = self.shaft[p.i]
            loc = [path["start"][0], 0, 70]
            if self.occupied(p, loc):
                return
            if not self.holding_line:
                c = p.h.entry.seat.actor["Athletics"]
                if max(c.floor, self.roll(f"support/return/{p.i}")) + c.modifier < 12:
                    return
            p.life.prone = False
            p.path = path["cells"].index(loc)
            p.pos = loc
            p.climbing = True
            self.track["turned"] = self.turn
            return
        if self.ready_below and p.i == self.lead and self.track["rescued"] and p.awake:
            self.track["actedAfter"] = 1
        super().move(p)
        if self.ready_below and p.i == self.lead and (p.pos[2] <= 70 or p.i in self.out):
            self.saw_pass = True
