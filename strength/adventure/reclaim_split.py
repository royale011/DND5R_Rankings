"""Would leaving the newly revived outside improve the SAME team's outcome?

Only on a witnessed line, with enough living volunteers to take the
fragment, and only on the committed physical exit. Both arms pay for
exactly the same earlier rescue, supplies and optional Short Rest.
"""

import json
import sys
from copy import deepcopy
from math import ceil
from pathlib import Path

from .chain_catalog import require
from .choice_climb import LUGGAGE
from .reclaim_move import DEPTH, boards, loads
from .reclaim_scene import Expedition, dead
from .reclaim_trials import FIELDS, PLANS, choice_probe, people, replay
from .station_trials import dispatch
from .validation import digest

CASES = ("divine", "stone", "restDivine", "restStone")
CONTROL = ("same", "walk", "wait", "wounded", "magic", "pair", "both")
KEEP = (
    "delivered",
    "returned",
    "acquired",
    "atDoor",
    "dead",
    "outside",
    "passed",
    "restored",
    "home",
    "totalSlots",
    "arrived",
    "pending",
)


def select(party, raised, mode):
    # A declared preference for keeping a dispeller on a magical
    # retrieval, without the DC, next damage roll or hidden sentinels.
    live = {p.i for p in party if p.awake}
    dispel = {
        p.i
        for p in party
        if p.awake and "Dispel Magic" in p.available and p.h.entry.casting is not None and any(p.slots[2:])
    }
    back = set(raised)
    unmanned = bool(dispel and dispel <= back)
    if mode == "wounded":
        back = {i for i in back if party[i].hp * 2 <= party[i].life.maximum}
    if mode in ("magic", "both") and unmanned:
        back.remove(max(dispel, key=lambda i: (party[i].hp, party[i].h.entry.casting, -i)))
    if mode in ("pair", "both"):
        while back and len(live - back) < 2:
            back.remove(max(back, key=lambda i: (party[i].hp, party[i].ac, -i)))
    return frozenset(back), int(unmanned), int(len(live - raised) == 1)


class Split(Expedition):
    rear = frozenset()
    cost = 0
    treatment = "same"

    def save(self, p, stat, dc, key, **kw):
        if self.rear and p.i in self.rear:
            require(key == f"shake/{p.i}" and not p.active, "ally outside faced a hazard")
            return True
        return super().save(p, stat, dc, key, **kw)

    def station(self, back):
        # A sufficient option, never gamble on an unproved climbing route.
        if not back or not self.steps["line"]:
            return False
        remain = [p for p in self.party if p.awake and p.i not in back]
        if not remain:
            return False
        bags = list(self.bags)
        room = {}
        for p in remain:
            cap, kit, _ = loads(p.name)
            # Reserve the newly obtained fragment on every eligible
            # carrier. Do not transfer provisions away from the waiting party.
            room[p.i] = (
                cap
                - kit
                - 400
                - sum(w for owner, w in zip(bags[3:], LUGGAGE[3:], strict=True) if owner == p.i)
            )
        for j in range(3):
            i = max(room, key=room.get)
            if room[i] < LUGGAGE[j]:
                return False
            bags[j] = i
            room[i] -= LUGGAGE[j]
        self.bags = tuple(bags)
        self.second = bags[0]
        # One at a time down the already paid ascent rope. Retrieve it
        # at the top, not from a second unpriced pair of ropes.
        self.cost = 3 + ceil(DEPTH / max(p.speed for p in remain))
        for lane, i in enumerate(sorted(back)):
            p = self.party[i]
            require(p.awake and p.can_move and p.speed >= 10, "not independently mobile")
            self.cost += (
                ceil(10 / p.speed)
                + ceil(DEPTH * (1 if p.h.climbing else 2) / p.speed)
                + ceil((60 + 10 * lane) / p.speed)
            )
            p.pos = [-35 - 5 * lane, 0, 0]
            p.active = False
        self.tick += self.cost
        self.rear = back
        self.out.update(back)
        self.absent |= back
        self.plan_name = "walk"
        return True

    def start_escape(self):
        raised = frozenset(i for i in getattr(self, "deaths", {}) if self.party[i].awake)
        if self.treatment == "walk":
            self.plan_name = "walk"
        back, self.no_magic, self.one = select(self.party, raised, self.treatment)
        if self.treatment not in ("same", "walk"):
            self.station(back)
        self.assigned = sum(1 << i for i in self.rear)
        self.rear_vitals = {
            i: (self.party[i].hp, tuple(self.party[i].used), self.party[i].stock.copy()) for i in self.rear
        }
        result = super().start_escape()
        if self.rear and result:
            require(
                not set(self.queue) & self.rear
                and self.second not in self.rear
                and self.holding not in self.rear,
                "remote helper",
            )
        return result

    def finish_walk(self):
        if self.rear:
            require(not self.teleported and self.rear <= self.out, "lost rendezvous")
            self.absent -= self.rear
        super().finish_walk()


def test(g, policy, prior):
    out = []
    for treatment in CONTROL:
        branch = deepcopy(g)
        branch.treatment = treatment
        _, v, _ = replay(branch, policy)
        if treatment == "same":
            require(prior == v, "unmatched same-day evidence")
        x = dict(zip(FIELDS, v, strict=True))
        for i, (hp, paid, stock) in getattr(branch, "rear_vitals", {}).items():
            p = branch.party[i]
            require(
                hp == p.hp
                and tuple(p.used) == paid
                and p.stock == stock
                and not p.life.dead
                and x["outside"] & (1 << i),
                "phantom trip",
            )
        require(x["restored"] == prior[FIELDS.index("restored")] and branch.cost >= 0, "different rescue")
        out.append(
            [
                getattr(branch, "assigned", 0),
                branch.cost,
                getattr(branch, "no_magic", 0),
                getattr(branch, "one", 0),
                *[x[k] for k in KEEP],
            ]
        )
    return out


def work(args):
    *folders, health, books, source, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    jobs, opts, _, price = people.load(folders, health, books)
    maps, _ = boards()
    cases = {x[0]: x for x in people.cases("all") + people.cases("fresh") + choice_probe.cases()}
    updates = []
    for seed, k, m, rows in json.loads(source.read_bytes())[i::n]:
        team, hero = people.crew(cases[seed], opts)
        team[hero] = jobs[k]
        g = Split(tuple(team), price, m, seed, maps[m], hero, "ordinary")
        g.cautious = True
        require(not g.enter() and g.steps["mouth"] and dead(g), "not a rescue branch")
        updates.append([seed, k, m, [[plan, test(g, plan, row)] for plan, row in rows]])
    (out / f"{i}.json").write_text(json.dumps(updates, separators=(",", ":")))


def extract(folder, target):
    require(not target.exists(), "existing selection")
    selected = []
    pins = json.loads(Path(__file__).with_name("reclaim_sources.json").read_bytes())
    for panel in ("rounds", "mirror"):
        batch = json.loads((folder / panel / "sums.json").read_bytes())
        require(digest(batch) == pins["runs"][panel], "wrong openings")
        for seed, rows in batch:
            for k, m, arms, _ in rows:
                plans = [
                    [policy, v]
                    for policy, v in zip(PLANS, arms, strict=True)
                    if policy in CASES and v[FIELDS.index("restored")]
                ]
                if plans:
                    selected.append([seed, k, m, plans])
        del batch
    target.write_text(json.dumps(selected, separators=(",", ":")))
    print(len(selected), digest(selected))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    elif sys.argv[1] == "extract":
        extract(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        dispatch("reclaim_split", sys.argv[1:-1], int(sys.argv[-1]))
