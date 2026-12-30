"""Only proposals and source cards are available. No scored arm or preferred pair is used here."""

import gzip
import hashlib
import json
import os
import sys
from collections import Counter
from contextlib import nullcontext
from copy import deepcopy
from pathlib import Path
from time import perf_counter_ns as tick
from unittest.mock import patch

from decisions import frozen, meeting
from source import GRIDS

from strength.adventure import (
    assignment_entry,
    choice_continue,
    choice_giant,
    choice_passage,
    exit_masks,
    fort_units,
    roles_flight,
)
from strength.adventure import volunteer_exit as old
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode


class Explicit(choice_continue.Remainder):
    def arrange(self):
        # The common predecessor already paid for knots, spells and encouragement.
        # Never run Journey.arrange, FinalRoom.arrange or a second preparation.
        recipient, first, rounds = self.request
        owner = self.second
        before = self.tick
        require(
            rounds == int(owner != recipient) and self.assignment is None,
            "handoff cost",
        )
        if rounds:
            start, positions, spare = self.rendezvous
            require(spare[recipient] >= 400 and self.bags[0] == owner, "no capacity")
            # The expedition already budgets this one regrouping round.
            self.gather()
            for i, p in enumerate(self.party):
                p.pos = positions[i].copy()
            require(
                self.sight(self.party[recipient], self.party[owner], 5), "separated"
            )
            self.second = recipient
            self.tick += rounds
            for i, p in enumerate(self.party):
                p.pos = start[i].copy()
        order = [first] + [k for k in self.backups if k != first]
        require(
            len(order) == 4
            and len(set(order)) == 4
            and all(self.party[k].awake for k in order),
            "attempt",
        )
        self.assignment = [before, self.tick, owner, self.second, order]
        return [self.party[k] for k in order]

    def release_piece(self):
        state = super().release_piece()
        if state:
            self.steps["heroCarry"] = int(self.holding == self.hero)
            self.steps["droppedOnTouch"] = int(self.loose)
        return state

    def move(self, p):
        prior = self.steps["attemptClimb"]
        at = p.path
        moved = super().move(p)
        if p.i == self.hero:
            self.steps["gotTurn"] += 1
            self.steps["noMove"] += int(p.path == at)
            self.steps["personalWall"] += self.steps["attemptClimb"] - prior
            self.steps["running"] += int(bool(p.ran and p.path > at))
        return moved

    def spell(self, p, name, rank):
        committed = super().spell(p, name, rank)
        if committed:
            self.ledger.append([self.tick, p.i, name, committed])
        return committed


def resolve(origin, plan, prior, history):
    g = deepcopy(origin)
    require(frozen(g) == prior, "changed state")
    g.request = plan
    g.ledger = []
    g.assignment = None
    payments = []
    original = fort_units.Body.pay
    start = [[p.slots[:], len(p.used)] for p in g.party]

    def debit(p, name, minimum, *, up=False):
        before = list(p.slots)
        rank = original(p, name, minimum, up=up)
        if rank:
            require(
                p is g.party[p.i] and name in p.available and before[rank - 1] > 0,
                "foreign payment",
            )
            before[rank - 1] -= 1
            require(p.slots == before and p.used[-1] == (name, rank), "bad slot")
            payments.append([g.tick, p.i, name, rank])
        return rank

    with patch.object(fort_units.Body, "pay", debit):
        x = Counter(
            dict(zip(choice_giant.METRICS, choice_giant.finish(g), strict=True))
        )
    require(
        g.assignment
        and g.assignment[3:4] == plan[0:1]
        and g.assignment[4][0] == plan[1],
        "wrong recipient",
    )
    for k in (
        "personalWall",
        "gotTurn",
        "running",
        "noMove",
        "heroCarry",
        "droppedOnTouch",
    ):
        x[k] = g.steps[k]
    x.update(
        heroDead=int(g.party[g.hero].life.dead),
        heroOut=int(g.hero in g.out),
        stopAbove=int(g.hero not in g.out and bool(g.steps["acquired"])),
        touched=g.record["touched"],
        short=history["short"],
        wait=history["wait"],
        hoursWaited=history["hoursWaited"],
    )
    masks = exit_masks.census(g, x)
    exit_masks.verify(masks, g.hero, x)
    final = []
    for i, p in enumerate(g.party):
        require(
            p.used
            == origin.party[i].used
            + [(name, rank) for _, actor, name, rank in payments if actor == i],
            "missed payment",
        )
        final.append([list(p.slots), len(p.used)])
    require(
        [q for q in payments if q[2] in ("Dispel Magic", "Teleport", "Shield")]
        == g.ledger,
        "spell mismatch",
    )
    return [
        [int(x[k]) for k in old.OUTPUT],
        masks,
        g.assignment,
        g.ledger,
        g.tick,
        [start, payments, final],
    ]


def attempt(case, key, team, slot, cost, paths, mode, shipment, choices, stats):
    hero = team[slot]
    forms = [""] * 4
    forms[slot] = old.ledger.roles_loadout.choose(key[0], hero)
    short = hero.far and hero.far.name in old.draw.firing.FOCUS
    t = tick()
    with (
        old.draw.firing.stop_short(slot, hero, Counter()) if short else nullcontext(),
        old.ledger.crew.configure(key, hero, forms, slot, "live", Counter()),
        old.base.kits.travel(shipment),
        old.base.tr.policy("area", case[0], Counter()),
    ):
        common = Explicit(team, cost, mode, case[0], paths[mode], slot, "ordinary")
        common.ledger = []
        info = Counter()
        if not common.enter() and common.steps["mouth"]:
            common.restart(info)
        require(common.steps["engine"] and not common.absent, "no decision")
        stamp = assignment_entry.entrance(common)
        common.backups = [p.i for p in roles_flight.Departure.arrange(common)]
        prior = frozen(common)
        common.rendezvous = meeting(common, shipment)
        a, b, c = common.rendezvous
        scene = [
            common.second,
            mode == "alternating",
            [
                [
                    i,
                    a[i],
                    b[i],
                    p.speed,
                    c[i],
                    bool(p.awake and p.can_move),
                    bool(p.awake and p.i in common.backups),
                ]
                for i, p in enumerate(common.party)
            ],
        ]
        plans, token = choices
        require(
            hashlib.sha256(encode(scene) + b"\n").hexdigest() == token,
            "different offer facts",
        )
        stats["beforeNS"] += tick() - t
        rows = []
        for plan in plans:
            u = tick()
            receipt = resolve(common, plan, prior, info)
            elapsed = tick() - u
            require(frozen(common) == prior, "mutated starting state")
            rows.append([plan, receipt, elapsed])
        return [stamp, prior, rows]


def forbid(*args, **kwargs):
    raise AssertionError("predefined assignment leaked into the trial")


def replay(roles, picks, result):
    start = tick()
    wanted = json.loads(picks.read_bytes())
    deck, inventory, (heroes, opt, _, cost) = old.ledger.prepare(roles)
    roster = old.ledger.bundles(deck)
    missions = old.draw.fresh()
    boards, geometry = choice_giant.verify_geometry()
    require(not geometry["quarantined"], "isolate bad geometry")
    result.mkdir()
    stats = Counter(setupNS=tick() - start)
    prior = []
    with (
        patch.object(choice_passage.Journey, "arrange", forbid),
        patch.object(old.FinalRoom, "arrange", forbid),
    ):
        for j, i, requests in wanted:
            case = missions[j]
            team, slot = old.base.groups.crew(case, opt)
            role, num, bag = list(old.ledger.assigned(case, roster))[i]
            team[slot] = heroes[role][num][0]
            record = [j, i, num, case]
            for grid in GRIDS:
                record.append(
                    attempt(
                        case,
                        role,
                        tuple(team),
                        slot,
                        cost,
                        boards,
                        grid,
                        bag,
                        requests[grid],
                        stats,
                    )
                )
            filename = result / f"{j}.gz"
            raw = encode(record)
            with filename.open("xb") as f:
                f.write(gzip.compress(raw, compresslevel=1, mtime=0))
                f.flush()
                os.fsync(f.fileno())
            require(gzip.decompress(filename.read_bytes()) == raw, "read-back")
            prior.append([j, digest(record)])
    stats["wallNS"] = tick() - start
    (result / "paid.json").write_bytes(
        encode(
            dict(eligible=False, selection=digest(wanted), receipts=prior, stats=stats)
        )
    )
    print(stats, len(prior))


if __name__ == "__main__":
    replay(*(Path(s) for s in sys.argv[1:]))
