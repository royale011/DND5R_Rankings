"""One shared, paid approach, two previously published assignments and two crossed controls."""

from __future__ import annotations

import gzip
import hashlib
import json
import multiprocessing
import os
import sys
from collections import Counter
from contextlib import nullcontext
from copy import deepcopy
from dataclasses import astuple
from pathlib import Path
from time import perf_counter_ns as clock
from unittest.mock import patch

from strength.adventure import (
    assignment_entry,
    choice_giant,
    exit_masks,
    fort_units,
    roles_flight,
)
from strength.adventure import volunteer_exit as old
from strength.adventure.chain_catalog import require
from strength.adventure.ironrot_grid import gap
from strength.adventure.validation import digest, encode
from strength.physical_workers import physical_cpus
from strength.storage import ROOT

from custody import Ready, decide

SET = None
FOCUS = (0, 14, 16, 24, 25)
FILES = ("plan.md", "custody.py", "decisions.py")


def proof():
    here = Path(__file__).parent
    return {k: hashlib.sha256((here / k).read_bytes()).hexdigest() for k in FILES}


def frozen(g):
    return digest(
        [
            assignment_entry.entrance(g),
            g.knot,
            g.source,
            g.mode,
            [
                [
                    p.react,
                    p.spent,
                    p.inspired,
                    p.aura,
                    p.can_move,
                    tuple(p.saves),
                    sorted(p.available),
                    p.flying,
                    p.h.running,
                    p.h.climbing,
                    p.h.entry.seat.swift,
                ]
                for p in g.party
            ],
        ]
    )


def meeting(g, plan):
    # In this room the two rear members take the two unoccupied squares
    # between them. No member passes another, touches a guard or changes level.
    points = [p.pos for p in g.party]
    require(
        sorted(points) == sorted([[0, 5, 85], [5, 5, 85], [-5, 10, 85], [10, 10, 85]]),
        "changed meeting",
    )
    middle = [[max(0, min(5, x)), y, z] for x, y, z in points]
    require(len(set(map(tuple, middle))) == 4, "blocked")
    remaining = list(plan.headroom)
    for owner, load in zip(g.bags, old.base.end.LUGGAGE, strict=True):
        remaining[owner] -= load
    for i, p in enumerate(g.party):
        require(
            p.awake and p.active and p.can_move and not p.life.prone and p.i == i,
            "unavailable mate",
        )
        require(
            2 * gap(g.mode, p.pos, middle[i]) <= p.speed
            and max(gap(g.mode, middle[i], q) for q in middle) <= 5,
            "unpaid meeting",
        )
        # Each potential recipient starts with room for the complete rod.
        require(remaining[i] >= 0, "unpriced carrier")
    return [points, middle, remaining]


def visible(g, order, plan):
    way = meeting(g, plan)
    cards = [
        Ready(
            p.hp,
            p.life.maximum,
            p.speed,
            bool(p.h.entry.seat.swift),
            bool(p.h.running),
            bool(p.h.climbing),
            p.saves[4] - p.aura + g.aura(p),
            bool(p.inspired and g.moment() < p.inspired[1]),
        )
        for p in g.party
    ]
    require(
        all(0 < s.hp <= s.maximum and s.speed > 0 for s in cards), "ineligible actor"
    )
    priority = [p.i for p in order]
    require(
        priority == sorted(range(4), key=lambda i: (-cards[i].wisdom, -cards[i].hp)),
        "different initial ranking",
    )
    ordinary = priority[0]
    quick = max(
        priority, key=lambda i: (cards[i].mobility(), cards[i].hp, cards[i].wisdom)
    )
    # Price the committed pre-touch Dispel without drawing its roll.
    options = [
        (p.slot(3), -p.h.entry.casting, p.i)
        for p in g.party
        if p.h.entry.casting is not None and "Dispel Magic" in p.available and p.slot(3)
    ]
    rank, _, actor = min(options) if options else (0, 0, -1)
    plans = []
    for p in g.party:
        bubble = all(g.sight(p, h, 10) for h in g.party)
        left = sum(p.slots[6:]) - int(p.i == actor and rank >= 7)
        if (
            "Teleport" in p.available
            and bubble
            and left > 0
            and p.awake
            and not p.silenced
            and not p.rage
        ):
            plans.append(p.i)
    begin = clock()
    choice = (
        decide(cards[ordinary], cards[quick], bool(plans))
        if ordinary != quick
        else "same-person"
    )
    ns = clock() - begin
    return dict(
        view=[astuple(s) for s in cards],
        base=priority,
        quick=quick,
        key=g.second,
        at=g.tick,
        payer=[actor, rank],
        teleport=plans,
        reason=choice,
        route=way,
        resources=[
            [
                p.name,
                p.stock["inspire"],
                list(p.slots),
                sorted(set(p.available) & {"Teleport", "Dispel Magic"}),
                p.h.entry.casting,
                all(g.sight(p, h, 10) for h in g.party),
                bool(p.silenced or p.rage),
                p.spent,
            ]
            for p in g.party
        ],
    ), ns


class Field(old.FinalRoom):
    def arrange(self):
        start = self.tick
        begin = self.second
        order = super().arrange()
        if self.condition == "touch":
            first = self.chosen
            order = [self.party[first], *[h for h in order if h.i != first]]
        self.observed = [start, self.tick, begin, self.second, [p.i for p in order]]
        return order

    def spell(self, p, name, rank):
        before = list(p.slots)
        paid = super().spell(p, name, rank)
        if paid:
            before[paid - 1] -= 1
            require(before == p.slots, "wrong slot")
            self.ledger.append([self.tick, p.i, name, paid])
        return paid


def walk(entry, tag, seen, anchor, info):
    g = deepcopy(entry)
    g.condition = tag
    require(frozen(g) == anchor, "changed departure")
    g.chosen = seen["quick"] if seen else None
    g.ledger = []
    g.observed = None

    def prepared(h):
        require(seen and h is g and h.tick == seen["at"], "paid twice")
        return [h.party[i] for i in seen["base"]]

    # Preparation and inspiration have already taken place in this exact world.
    original = fort_units.Body.pay
    native = []
    start = [[p.slots[:], len(p.used)] for p in g.party]

    def posted(p, name, minimum, *, up=False):
        slots = p.slots[:]
        rank = original(p, name, minimum, up=up)
        if rank:
            require(
                p is g.party[p.i] and name in p.available and slots[rank - 1] > 0,
                "unavailable spell",
            )
            slots[rank - 1] -= 1
            require(slots == p.slots and p.used[-1] == (name, rank), "unbalanced debit")
            native.append([g.tick, p.i, name, rank])
        return rank

    with (
        patch.object(roles_flight.Departure, "arrange", prepared),
        patch.object(fort_units.Body, "pay", posted),
    ):
        z = Counter(
            dict(zip(choice_giant.METRICS, choice_giant.finish(g), strict=True))
        )
    if seen:
        a, b, from_id, to_id, primary = g.observed
        quick = seen["quick"]
        saved = seen["base"]
        first = quick if tag in ("fast", "touch") else saved[0]
        keeper = quick if tag in ("fast", "key") else saved[0]
        require(
            a == seen["at"]
            and from_id == seen["key"]
            and to_id == keeper
            and b - a == int(from_id != to_id)
            and primary == [first, *[x for x in saved if x != first]],
            "unearned handoff",
        )
        paid = [v for v in g.ledger if v[2] == "Dispel Magic"]
        who, rank = seen["payer"]
        require(
            paid == ([[b, who, "Dispel Magic", rank]] if rank else []),
            "changed dispel commitment",
        )
    else:
        require(g.observed is None, "missing decision")
    for k in (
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
    ):
        z[k] = g.steps[k]
    z.update(
        heroDead=int(g.party[g.hero].life.dead),
        heroOut=int(g.hero in g.out),
        stopAbove=int(g.hero not in g.out and bool(g.steps["acquired"])),
        touched=g.record["touched"],
        short=info["short"],
        wait=info["wait"],
        hoursWaited=info["hoursWaited"],
    )
    masks = exit_masks.census(g, z)
    exit_masks.verify(masks, g.hero, z)
    final = []
    for p in g.party:
        k = p.i
        added = [(a[2], a[3]) for a in native if a[1] == k]
        require(
            p.used[start[k][1] :] == added
            and p.used[: start[k][1]] == entry.party[k].used,
            "missing ledger item",
        )
        final.append([p.slots[:], len(p.used)])
    require(
        sum(t[1] for t in final) == z["totalSlots"]
        and g.ledger
        == [a for a in native if a[2] in ("Teleport", "Dispel Magic", "Shield")],
        "wrong payment channel",
    )
    return [
        [int(z[n]) for n in old.OUTPUT],
        masks,
        g.observed,
        g.ledger,
        g.tick,
        [start, native, final],
    ]


def episode(c, role, team, slot, cost, maps, mode, shipment, stats):
    start = clock()
    key = role
    forms = [""] * 4
    forms[slot] = old.ledger.roles_loadout.choose(key[0], team[slot])
    who = team[slot]
    prefer = who.far and who.far.name in old.draw.firing.FOCUS
    with (
        old.draw.firing.stop_short(slot, who, Counter()) if prefer else nullcontext(),
        old.ledger.crew.configure(key, team[slot], forms, slot, "live", Counter()),
        old.base.kits.travel(shipment),
        old.base.tr.policy("area", c[0], Counter()),
    ):
        entry = Field(team, cost, mode, c[0], maps[mode], slot, "ordinary")
        info = Counter()
        entry.ledger = []
        if not entry.enter() and entry.steps["mouth"]:
            entry.restart(info)
        ready = entry.steps["engine"] and not entry.absent
        at = entry.tick
        stamp = assignment_entry.entrance(entry)
        if ready:
            order = roles_flight.Departure.arrange(entry)
        planned = clock()
        stats["prior"] += planned - start
        if ready:
            seen, duration = visible(entry, order, shipment)
            stats["rule"] += duration
        else:
            seen = None
        locked = frozen(entry)
        stats["mark"] += clock() - planned
        variants = ["same"]
        if ready:
            variants.append("fast")
            if seen["base"][0] != seen["quick"]:
                variants += ["key", "touch"]
        results = {}
        for name in variants:
            t = clock()
            results[name] = walk(entry, name, seen, locked, info)
            stats["spent-" + name] += clock() - t
            stats["count-" + name] += 1
        require(frozen(entry) == locked, "mutated common world")
        return [stamp, at, locked, seen, results]


def work(branch, cpu, subset, output):
    os.sched_setaffinity(0, {cpu})
    deck, heroes, opt, cost, maps, cases = SET
    timer = Counter()
    index = []
    for j in subset:
        case = cases[j]
        team, slot = old.base.groups.crew(case, opt)
        entries = list(old.ledger.assigned(case, deck))
        trials = []
        for i in FOCUS if branch == "old" else range(41):
            key, num, plan = entries[i]
            team[slot] = heroes[key][num][0]
            for mode in old.base.tr.MODES:
                try:
                    v = episode(
                        case, key, tuple(team), slot, cost, maps, mode, plan, timer
                    )
                except Exception:
                    print(j, i, mode, flush=True)
                    raise
                trials.append([i, mode, num, *v])
        pay = [j, case, trials]
        content = encode(pay)
        path = output / f"{j}.gz"
        with path.open("xb") as f:
            f.write(gzip.compress(content, compresslevel=1, mtime=0))
            f.flush()
            os.fsync(f.fileno())
        require(gzip.decompress(path.read_bytes()) == content, "invalid receipt")
        index.append([j, digest(pay)])
    return [index, dict(timer)]


def run(roles, out, branch, wave, smoke):
    global SET
    require(
        branch in ("old", "current")
        and wave in (0, 1)
        and __debug__
        and not out.exists()
        and out.resolve().is_relative_to("/tmp"),
        "unsafe target",
    )
    started = clock()
    deck, inventory, (heroes, opt, _, cost) = old.ledger.prepare(roles)
    evidence = json.loads(
        (ROOT / "docs/work-notes/volunteers-20261225/receipts.json").read_bytes()
    )
    require(
        digest(deck) == digest(evidence["deck"])
        and digest(inventory) == digest(evidence["inventory"]),
        "changed roster",
    )
    maps, geo = choice_giant.verify_geometry()
    require(
        not geo["quarantined"] and len(maps) == 2, "check both maps before comparing"
    )
    cases = old.draw.fresh() if branch == "current" else old.base.groups.cases("fresh")
    SET = old.ledger.bundles(deck), heroes, opt, cost, maps, cases
    indices = list(range(wave * 286, (wave + 1) * 286))
    if smoke:
        indices = indices[:4]
    cpus = physical_cpus()
    require(1 <= len(cpus) <= 6, "cores")
    seal = proof()
    out.mkdir()
    stage = clock()
    with multiprocessing.get_context("fork").Pool(len(cpus)) as pool:
        groups = pool.starmap(
            work,
            [(branch, c, indices[i :: len(cpus)], out) for i, c in enumerate(cpus)],
        )
    tickets = sorted(item for rows, counts in groups for item in rows)
    require(
        [r[0] for r in tickets] == indices and proof() == seal,
        "missing case or version change",
    )
    result = dict(
        eligible=False,
        kind=branch,
        wave=wave,
        sample=smoke,
        protocol=seal,
        sources=digest([deck, inventory]),
        workers=len(cpus),
        counts=[row[1] for row in groups],
        preparation=stage - started,
        wall=clock() - started,
        receipts=tickets,
    )
    (out / "done.json").write_bytes(encode(result))
    print(len(tickets), seal, flush=True)


if __name__ == "__main__":
    run(
        Path(sys.argv[1]),
        Path(sys.argv[2]),
        sys.argv[3],
        int(sys.argv[4]),
        "--sample" in sys.argv[5:],
    )
