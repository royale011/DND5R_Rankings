"""Trace one post-acquisition difference. Vary one thing only after taking the third piece."""

import json
import sys
from collections import Counter
from contextlib import nullcontext
from copy import deepcopy
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

if __package__:
    from . import volunteer_confirm as draw
else:
    import volunteer_confirm as draw
ledger = draw.files
base = ledger.base
INDICES = (0, 16, 24)
CASES = (
    "same",
    "moreHP",
    "standing",
    "ten",
    "key",
    "fast",
    "relay",
    "together",
    "climb",
    "walk",
    "normal",
)
OUTPUT = (
    "engine",
    "acquired",
    "pieceOut",
    "atDoor",
    "delivered",
    "crossed",
    "dead",
    "paid",
    "arrived",
    "insideCast",
    "missingSecond",
    "missingStores",
    "aidPending",
    "lastExit",
    "attemptClimb",
    "blast",
    "totalSlots",
    "takenBy",
    "secondHeld",
    "short",
    "wait",
    "hoursWaited",
    "heroOut",
    "heroDead",
    "heroCarry",
    "increases",
    "droppedOnTouch",
    "touched",
    "running",
    "personalWall",
    "gotTurn",
    "stopAbove",
    "noMove",
    "exchange",
    "keyHelp",
    "spentAction",
    "assigned",
    "holdFast",
    "who",
)


class FinalRoom(base.end.Remainder):
    condition = "same"

    def arrange(self):
        if self.condition not in ("fast", "key", "together"):
            return super().arrange()
        # All four can meet here. Keep existing climb preparation and encouragement.
        # The favoured recipient can differ from the original volunteer.
        order = super(base.end.full.Journey, self).arrange()

        def preference(p):
            return (
                p.speed * (1 + int(p.h.entry.seat.swift)),
                p.h.running,
                p.h.climbing,
                p.hp,
                p.saves[4] - p.aura + self.aura(p),
            )

        fastest = max(order, key=preference)
        self.steps["assigned"] = int(fastest is not order[0])
        self.steps["who"] = 1 + fastest.i
        if self.condition != "key":
            order = [fastest, *[p for p in order if p is not fastest]]
        if self.second != fastest.i:
            self.gather()
            require(
                self.sight(fastest, self.party[self.second], 5), "out of reach handover"
            )
            self.steps["exchange"] = 1
            self.second = fastest.i
            self.tick += 1
            for t, path in zip(self.party, self.shaft, strict=True):
                t.pos = path["start"]
        return order

    def begin(self, p):
        dropped = self.loose
        if not super().begin(p):
            return False
        if self.condition in ("relay", "together"):
            carrier = self.party[self.second]
            if (
                p is not carrier
                and not carrier.hp
                and carrier.active
                and (carrier.life.dead or carrier.life.stable)
                and p.pos[2] == carrier.pos[2] == 85
                and self.dist(p, carrier) <= 5
                and p.pos != carrier.pos
            ):
                # The original piece is accessible by prior arrangement. Never
                # spend two free interactions, touch an absent member or remove
                # a second piece from a dying character instead of first aid.
                require(self.holding != carrier.i or self.loose, "incapacitated holder")
                if dropped and not self.loose:
                    require(p.main and p.i == self.holding, "extra pickup")
                    self.steps["spentAction"] += 1
                    p.main = False
                self.second = p.i
                self.steps["keyHelp"] += 1
        return True

    def release_piece(self):
        state = super().release_piece()
        if not state:
            return state
        h = self.party[self.hero]
        self.steps["holdFast"] = int(self.holding + 1 == self.steps["who"])
        self.steps["heroCarry"] = int(self.holding == h.i)
        self.steps["droppedOnTouch"] = int(self.loose)
        if self.condition in ("moreHP", "standing"):
            if self.loose:
                # The failed carrier let go at the engine. More HP cannot
                # return a dropped item without someone's next interaction.
                self.dropped = tuple(self.party[self.holding].pos)
            # Only test the fixed Hit Point increment. Do not replenish a
            # spent resource or grant new features. Never revive the dead.
            for p in self.party:
                if p.life.dead or (not p.hp and self.condition == "standing"):
                    continue
                require(
                    len(p.profile.dice) == 13 and len(set(p.profile.dice)) == 1,
                    "verify growth",
                )
                add = max(1, 1 + p.profile.dice[0] // 2 + p.card.stats[2])
                p.life.maximum += add
                p.life.heal(add)
                self.steps["increases"] += add
        if self.condition in ("climb", "walk", "normal"):
            require(
                h.level("Monk") == 13 and h.h.running and h.h.entry.seat.swift,
                "monk only",
            )
            entry = h.h.entry
            if self.condition in ("walk", "normal"):
                entry = entry._replace(seat=entry.seat._replace(swift=False))
            h.h = h.h._replace(entry=entry, running=False)
            if self.condition == "normal":
                # Remove the Monk's speed bonus. Injuries still slow them.
                h.speed = max(0, h.speed - 20)
        if self.condition == "ten":
            self.plan_name = "tenth"
        return state

    def turn_order(self):
        if self.condition in ("moreHP", "standing") and self.loose:
            require(
                self.dropped == tuple(self.party[self.holding].pos), "missing location"
            )
            self.party[self.holding].carry = False
        return super().turn_order()

    def move(self, p):
        prior = self.steps["attemptClimb"]
        before = p.path
        ok = super().move(p)
        if p.i == self.hero:
            self.steps["gotTurn"] += 1
            self.steps["noMove"] += int(p.path == before)
            self.steps["personalWall"] += self.steps["attemptClimb"] - prior
            self.steps["running"] += int(bool(p.ran and p.path > before))
        return ok


def scenario(c, idx, k, crew, slot, cost, maps, mode, shipment, *, survey=False):
    seed = c[0]
    forms = [""] * 4
    forms[slot] = ledger.roles_loadout.choose(k[0], crew[slot])
    with (
        ledger.crew.configure(k, crew[slot], forms, slot, "live", Counter()),
        base.kits.travel(shipment),
        base.tr.policy("area", seed, Counter()),
    ):
        start = FinalRoom(crew, cost, mode, seed, maps[mode], slot, "ordinary")
        info = Counter()
        if not start.enter() and start.steps["mouth"]:
            start.restart(info)
        outcomes = []
        arms = ("same", "fast") if survey else CASES if idx == 24 else CASES[:8]
        for tag in arms:
            g = deepcopy(start)
            g.condition = tag
            z = Counter(
                dict(zip(base.end.full.METRICS, base.end.full.finish(g), strict=True))
            )
            h = g.party[slot]
            extra = (
                "assigned",
                "exchange",
                "keyHelp",
                "spentAction",
                "who",
                "holdFast",
                "droppedOnTouch",
                "heroCarry",
                "increases",
                "running",
                "personalWall",
                "gotTurn",
                "noMove",
            )
            z.update({t: g.steps[t] for t in extra})
            z.update(
                heroDead=int(h.life.dead),
                heroOut=int(slot in g.out),
                stopAbove=int(slot not in g.out and bool(g.steps["acquired"])),
                touched=g.record["touched"],
                short=info["short"],
                wait=info["wait"],
                hoursWaited=info["hoursWaited"],
            )
            require(
                all(isinstance(z[q], int) and z[q] >= 0 for q in OUTPUT),
                "invalid movement record",
            )
            outcomes.append([int(z[q]) for q in OUTPUT])
        return outcomes


def run(src, out, n, kind):
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "outside"
    )
    require(kind in ("focus", "panel"), "unknown work")
    out.mkdir()
    jobs = [
        Job(
            str(i),
            (sys.executable, "-B", __file__, str(src), str(out), str(i), str(n), kind),
            timeout=1800,
        )
        for i in range(n)
    ]
    failures = []
    for j in run_jobs(jobs, n):
        if j.exitcode:
            print(j.stderr.decode()[-1200:])
            failures.append(j.key)
    require(not failures, "unexpected state")


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    if len(sys.argv) == 5:
        run(src, out, int(sys.argv[3]), sys.argv[4])
    else:
        data, _, (heroes, opt, boards, cost) = ledger.prepare(src)
        slots = ledger.bundles(data)
        maps = draw.paths()[0]
        full = sys.argv[5] == "panel"
        for c in (draw.fresh() if full else base.groups.cases("fresh") + draw.fresh())[
            int(sys.argv[3]) :: int(sys.argv[4])
        ]:
            team, i = base.groups.crew(c, opt)
            days = []
            entries = list(ledger.assigned(c, slots))
            for ix in range(len(entries)) if full else INDICES:
                k, num, plan = entries[ix]
                team[i] = heroes[k][num][0]
                h = team[i]
                short = h.far and h.far.name in draw.firing.FOCUS
                with (
                    draw.firing.stop_short(i, h, Counter()) if short else nullcontext()
                ):
                    for mode in base.tr.MODES:
                        days.append(
                            [
                                ix,
                                mode,
                                scenario(
                                    c,
                                    ix,
                                    k,
                                    tuple(team),
                                    i,
                                    cost,
                                    maps,
                                    mode,
                                    plan,
                                    survey=full,
                                ),
                            ]
                        )
            (out / (str(c[0]) + ".json")).write_text(
                json.dumps([c[0], days], separators=(",", ":"))
            )
