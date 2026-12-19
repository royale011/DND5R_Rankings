"""Who can actually leave by the mouth? Contrast only paid, prepared routes at the same checkpoint."""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from . import roles_exit as route
from . import roles_trials as day
from .chain_catalog import require
from .roles_engine import Plan, Room
from .roles_loadout import choose
from .social_actions import assign
from .station_trials import dispatch

METHODS = (
    "shaft",
    "joint",
    "portal",
    "outside",
    "portal10",
    "shaft10",
    "formed",
    "formedPortal",
    "formedOutside",
)
OUT = (
    "trigger",
    "collected",
    "rodOut",
    "allOut",
    "rescuePending",
    "backOnFeet",
    "mouth",
    "lostFly",
    "fly",
    "partial",
    "relay",
    "transport",
    "portal",
    "teleportFailed",
    "dropped",
    "blastDownAny",
    "fizzledAll",
    "prepared",
    "canLift",
    "canTeleport",
    "passenger",
    "sawPortal",
    "returnEligible",
    "walkHome",
    "readyWithin8",
    "overEight",
    "allAtExit",
    "castingHero",
    "shifted",
)
AMOUNTS = (
    "slots",
    "jumps",
    "outside",
    "guardDown",
    "blast",
    "blastDown",
    "turns",
    "flightTargets",
    "hourCost",
    "skippedHours",
    "sevenPaid",
)


class Departure(Room):
    def __init__(self, *args, method, hero):
        require(method in METHODS, "unknown route")
        super().__init__(*args, Plan(upgrade=True))
        self.hero = hero
        self.budget = 10 if method in ("portal10", "shaft10") else 9
        self.method = method
        self.covered = set()
        self.record["prepared"] = int(any("Fly" in p.available for p in self.party))
        self.record["canLift"] = int(any("Fly" in p.available and p.slot(6) for p in self.party))
        self.record["canTeleport"] = int(any("Teleport" in p.available and p.slot(7) for p in self.party))

        if method.startswith("formed"):
            self.formation()

    def formation(self):
        # Use only the known route, formation and initial capabilities,
        # before the approach dice. The guards stay at their original cells.
        options = [p for p in self.party if "Teleport" in p.available and p.slot(7)]
        if not options:
            return
        p = max(options, key=lambda h: (h.saves[2] - h.aura, -h.i))
        if all(self.sight(p, q, 10) for q in self.party):
            return
        inner = next(q for q in self.party if all(self.sight(q, t, 10) for t in self.party))
        self.shaft = list(self.shaft)
        self.shaft[p.i], self.shaft[inner.i] = self.shaft[inner.i], self.shaft[p.i]
        p.pos, inner.pos = inner.pos, p.pos
        self.record["shifted"] = 1
        require(all(self.sight(p, q, 10) for q in self.party), "incomplete formation")

    def arrange(self):
        order = super().arrange()
        if self.method != "joint":
            return order
        # A prearranged approach, not a look ahead at the egress rolls.
        eligible = [p for p in self.party if "Fly" in p.available and p.slot(3)]
        passengers = sorted(
            (p for p in self.party if not p.h.wings),
            key=lambda p: (p.h.running, p.h.climbing, p.h.entry.seat.actor["Athletics"].modifier, p.i),
        )
        if eligible and passengers:
            p = max(eligible, key=lambda q: (min(q.slot(3, up=True), 6), q.saves[2], -q.i))
            rank = min(len(passengers) + 2, p.slot(3, up=True))
            # If only a partial lift is possible, confirm an independent
            # feather plan before spending a high-level slot.
            count = min(len(passengers), rank - 2)
            needed = len(passengers) - count
            if (
                not needed
                or self.knot
                and any(
                    "Feather Fall" in q.available and sum(q.slots) - int(q is p) >= needed for q in self.party
                )
            ):
                paid = self.spell(p, "Fly", rank)
                require(paid >= rank, "invalid flight slot")
                self.source = p.i
                self.covered = {t.i for t in passengers[: paid - 2]}
                self.record.update(
                    fly=1, flightTargets=len(self.covered), partial=int(len(self.covered) < len(passengers))
                )
                self.advance()
        return order

    def move_party(self, *, outside=False):
        # Explicit table control: destination is the known oval and the
        # local rule at p.75 is applied to arrival even from inside the region.
        if self.method not in (
            "portal",
            "portal10",
            "formedPortal",
            "outside",
            "formedOutside",
        ) or outside != (self.method in ("outside", "formedOutside")):
            return False
        ready = [
            p
            for p in self.party
            if "Teleport" in p.available
            and p.hp
            and p.slot(7)
            and all(self.sight(p, q, 10) for q in self.party)
        ]
        if not ready:
            return False
        p = max(ready, key=lambda p: (p.saves[2] - p.aura + self.aura(p), -p.i))
        self.record["sawPortal"] = 1
        self.record["castingHero"] = int(p.i == self.hero)
        self.record["sevenPaid"] += 1
        require(self.spell(p, "Teleport", 7) == 7, "unpaid transport")
        self.record["transport"] = 1
        # The caster commits their action in lieu of the first Disengage.
        # On failure the group loses that round and starts its exit later.
        if self.save(p, 2, 15, f"portal/{p.i}", important=True):
            self.record["portal"] = 1
            if not outside:
                self.record.update(outside=4, rodOut=1, allOut=1, turns=1)
            return True
        self.record["teleportFailed"] = 1
        if self.method in ("portal", "portal10", "formedPortal"):
            self.budget -= 1
        self.advance()
        return False

    def escape(self):
        require(self.picked and sum(p.carry for p in self.party) == 1, "no object in hand")
        if self.move_party():
            return set(range(4))
        for p in self.party:
            p.flying = bool(p.h.wings or (self.source is not None and p.i in self.covered))
            p.boot = p.h.wings
        need = sum(not p.flying for p in self.party)
        if self.method == "joint" and (not need or self.knot and route.feather(self.party, need)):
            self.record["mouth"] = 1
            out, n, jumps, idx = route.ledge(
                self.party,
                self.mouth,
                self.mode,
                air=not need,
                rope=self.knot,
                who=self.holding,
                loose=False,
                turns=self.budget,
                mixed=True,
            )
            for p in self.party:
                p.pos = self.mouth[p.i]["cells"][idx[p.i]]
                p.active = p.i not in out
            self.record.update(
                jumps=jumps,
                relay=int(0 < need < 4 and jumps > 0),
                turns=n,
                outside=len(out),
                passenger=int(need > 0),
                rodOut=int(self.holding in out),
                allOut=int(len(out) == 4),
            )
        else:
            out = super().escape()
        self.record["dropped"] = int(self.picked and self.holding not in out)
        self.record["fizzledAll"] = int(self.record["teleportFailed"] and len(out) == 4)
        return out

    def play(self):
        r = super().play()
        # Conditional on reaching the common exit safely and being able
        # to regroup there. No character in mid-air is counted as landed.
        if r["allOut"] and not r["mouth"]:
            r["returnEligible"] = 1
            if self.method in ("outside", "formedOutside"):
                for i, p in enumerate(self.party):
                    require(p.hp and not p.active, "unconfirmed arrival")
                    p.active = True
                    p.pos = [5 * (i % 2), 5 * (i // 2), 0]
                self.advance()
                self.tick += r["turns"]
                self.move_party(outside=True)
                r["slots"] += r["sevenPaid"]
                for p in self.party:
                    p.check()
            if not r["portal"]:
                r["allAtExit"] = 1
            party = tuple(p.h.entry.seat.actor for p in self.party)
            i, _ = assign(party, ("Survival",))
            check = party[i]["Survival"]
            face = min(self.roll("return/survival"), self.roll("return/survival2"))
            ok = max(face, check.floor) + check.modifier >= 15
            hours = self.rng.dice("return/time", 2, 4) * (1 if ok else 2)
            if r["portal"]:
                r["skippedHours"] = hours
            else:
                r["hourCost"] = hours
                r["walkHome"] = 1
            r["readyWithin8"] = int(r["hourCost"] <= 8)
            r["overEight"] = int(r["hourCost"] > 8)
        if self.method in ("portal", "portal10", "formedPortal") and r["teleportFailed"]:
            r["turns"] += 1
        if r["backOnFeet"]:
            r["turns"] += 1
        r["blastDownAny"] = int(bool(r["blastDown"]))
        require(
            r["transport"] == r["portal"] + r["teleportFailed"] and r["portal"] <= r["allOut"],
            "arrival without payment",
        )
        require(r["lostFly"] <= r["fly"] <= r["prepared"] and r["jumps"] <= 4, "free flight")
        return r


def collect(args):
    *paths, health, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    cards = day.trials.load(paths, day.trials.SIGNATURE)
    jobs = day.pick(cards, "whole")
    cost = day.profile.catalogue(health, cards)
    options = day.trials.teams.choices(cards)
    panels, _ = route.maps()
    totals = defaultdict(Counter)
    for seed, seats, trio in list(day.independent())[i::n]:
        stream = day.Stream(seed)
        pos = seats.index(0)
        members = [stream.hand(options[trio[z - 1]], j) if z else None for j, z in enumerate(seats)]
        forms = [""] * 4
        known = {}
        for key, choices in jobs:
            h = stream.hand(choices, pos)
            members[pos] = h
            forms[pos] = choose(key[0], h)
            code = day.hand_group(h, cost, forms[pos])
            if code not in known:
                rows = {}
                for mode, panel in panels.items():
                    for method in METHODS:
                        # Identical no-Fly and no-Teleport branches may
                        # still choose Feather Fall, so run the joint plan.
                        try:
                            game = Departure(members, forms, cost, mode, seed, panel, method=method, hero=pos)
                            row = game.play()
                        except Exception as ex:
                            raise ValueError((seed, key, method, mode)) from ex
                        rows[mode, method] = row
                known[code] = rows
            for (mode, method), r in known[code].items():
                acc = totals[key, mode, method, seed // 10000]
                acc["n"] += 1
                acc["bits"] |= 1 << (seed % 10000)
                for name in OUT:
                    acc[name] |= int(bool(r[name])) << (seed % 10000)
                for name in AMOUNTS:
                    acc[name] += r[name]
    (out / f"{i}.json").write_text(
        json.dumps([[i, [[k, v] for k, v in sorted(totals.items())]]], separators=(",", ":")), encoding="utf8"
    )


def merge(data):
    totals = defaultdict(Counter)
    for _, rows in data:
        for (k, m, t, b), r in rows:
            counter = totals[tuple(k), m, t, b]
            require(not counter["bits"] & r["bits"], "double opening")
            for name, v in r.items():
                if name in AMOUNTS or name == "n":
                    counter[name] += v
                else:
                    counter[name] |= v
    for r in totals.values():
        require(r["n"] == 286 and r["bits"] == 2**286 - 1, "incomplete")
    return [[*k, dict(sorted(r.items()))] for k, r in sorted(totals.items())]


if __name__ == "__main__":
    if sys.argv[1] == "part":
        collect(sys.argv[2:])
    else:
        dispatch("roles_flight", sys.argv[1:-1], int(sys.argv[-1]))
        folder = Path(sys.argv[-2])
        rows = merge(json.loads((folder / "sums.json").read_bytes()))
        (folder / "passage.json").write_text(json.dumps(rows, separators=(",", ":")), encoding="utf8")
