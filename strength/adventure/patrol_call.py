"""A local feasibility test. Do not score a response inferred only from later rolls."""

import json
import sys
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from strength.storage import ROOT

from . import patrol_review as review
from . import patrol_sight as sight
from . import secure_portal as portal
from .chain_catalog import require
from .chapter_trials import save
from .fort_map import neighbours, travel
from .live_pilot import sha
from .timely_station import Timing
from .validation import digest

TILE = (2, 8)
METHODS = ("hold", "near", "shout", "directions", "early", "inspect")
GUARDS = Timing.guards
FIRST_AID = Timing.aid_allies
HEAL = Timing.heal


def glimpse(at):
    # A coarse look through the doorway; no current occupants of the room.
    return sum(
        all(sight.crosses(sight.point(at), sight.point((x, y)), a, b) for a, b in sight.OPENINGS)
        for x in range(4, 7)
        for y in range(9, 13)
    )


def action(g, p, location):
    if not p.can_move or p.move < 5 or not g.sight_at(p.pos, 1, TILE, 1, 60):
        return None
    occupied = set(g.civilians) | {x for t in g.present() if p is not t for x in t.tiles}
    options = []
    for at, _, _, swept in neighbours(p.pos, 1, g.floor):
        if at[1] <= 0 or occupied.intersection(swept):
            continue
        if location is None:
            if glimpse(at) <= glimpse(p.pos):
                continue
        elif not sight.link(g.mode, at, 1, location, 60, "opening"):
            continue
        route = (p.pos, at)
        cost, phase = travel(g.mode, route, 1, p.parity, floor=g.floor)
        if cost > p.move or not g.sight_at(at, 1, TILE, 1, 60):
            continue
        if any(
            t.awake and g.sight(p, t, t.reach) and not g.sight_at(t.pos, t.size, at, 1, t.reach)
            for t in g.live()
        ):
            continue
        options.append((-glimpse(at), cost, route, phase))
    if not options:
        return None
    _, cost, path, phase = min(options)
    return path, cost, phase


def trial(args, extra, method):
    heard = {}
    seen = Counter()
    moves = []
    acted = set()

    def roll_call(g, commander):
        result = GUARDS(g, commander)
        if commander or g.room.gate.blocked:
            return result
        seen["afterBreach"] += 1
        leader = g.room.guards[0]
        if not leader.hp and not leader.dead:
            seen["need"] += 1
        if not any(q.hp for q in g.room.guards[1:]):
            return result
        seen["alive"] += 1
        if method == "inspect" or leader.dead or (leader.hp and method != "early"):
            return result
        seen["call"] = 1
        for p in g.party[:4]:
            # Conditional reception outside the breached opening. Only the
            # final arm supplies an explicit description of the location.
            if p.awake and p.pos[1] > 0 and g.sight_at(p.pos, 1, TILE, 1, 30 if method == "near" else 60):
                heard[p.i] = (g.tick, g.room.position & 1 if method == "directions" else None)
                seen["heard"] = 1
        return result

    def heal(g, p, q, amount, name):
        if q is g.room.guards[0] and amount > 0:
            seen["treated"] += 1
        return HEAL(g, p, q, amount, name)

    def respond(g, p):
        if (
            method == "inspect"
            and not g.finished
            and not g.committed_trip
            and p.i < 4
            and p.main
            and p.awake
            and p.pos[1] > 0
            and not g.room.gate.blocked
            and g.sight_at(p.pos, 1, TILE, 1, 60)
        ):
            # The breach is an independent cue. Do not read the commander's state.
            heard[p.i] = (g.tick, None)
            seen["noticed"] = 1
        if (
            p.i < 4
            and not g.finished
            and not g.committed_trip
            and not g.room.gate.blocked
            and p.awake
            and p.main
            and not p.rage
            and not p.silenced
            and p.i in heard
            and g.tick - heard[p.i][0] <= 1
            and p.i not in acted
            and (
                p.aid.heal is not None
                and p.bonus
                and (p.slot(1) or p.stock["slotless"])
                or "Heal" in p.available
                and p.slot(6)
                or p.bonus
                and p.aid.mass is not None
                and p.slot(3)
            )
        ):
            seen["chance"] = 1
            if (
                method != "hold"
                and not g.command_reach(p, 60)
                and not any(not h.hp and not h.life.dead and g.sight(p, h, 60) for h in g.party if h is not p)
                # The more precise arm can use only the last announced position.
                and (heard[p.i][1] is None or not sight.link(g.mode, p.pos, 1, heard[p.i][1], 60, "opening"))
            ):
                acted.add(p.i)
                route = action(g, p, heard[p.i][1])
                if route:
                    before = p.move
                    start = p.pos
                    g.walk(p, route)
                    moves.append((g.tick, p.i, start, p.pos, before - p.move))
                    require(p.pos != start and before - p.move == route[1], "unpaid reposition")
        return FIRST_AID(g, p)

    trace = []
    frame = portal.frame

    def capture(f, g, arrived=False):
        require(f is not None, "station not reached")
        leader = f.soldiers[0]  # Landing replaces the room but retains its actual garrison.
        trace.append(
            {
                "stop": "home" if arrived else f.finished,
                "norUp": int(bool(leader.hp)),
                "norStable": int(leader.stable),
                "norDead": int(leader.dead),
                "norDying": int(leader.dying),
            }
        )
        return frame(f, g, arrived)

    with (
        patch.object(portal, "frame", capture),
        patch.object(Timing, "guards", roll_call),
        patch.object(Timing, "heal", heal),
        patch.object(Timing, "aid_allies", respond),
    ):
        row = sight.replay(args, "opening", extra=extra)[0]
    require(len(trace) == 1, "unmatched ending")
    z = dict(zip(sight.bank.fight.FIELDS, row[0], strict=True))
    return row[0], {
        k: seen[k] for k in ("afterBreach", "need", "alive", "call", "heard", "noticed", "chance", "treated")
    } | {
        **trace[0],
        "moves": len(moves),
        "steps": str(moves) if moves else "",
        "team": z["safe"].bit_count(),
        "dead": z["dead"].bit_count(),
        "joined": z["joined"],
        "slots": z["slots"],
    }


def run(folders, health, source, dest):
    require(not dest.exists() and not dest.resolve().is_relative_to(ROOT), "scratch only")
    full = json.loads((source / "sums.json").read_bytes())
    require(digest(full) == review.public()["roster"], "changed locations")
    jobs, options, panels, cost = sight.bank.trial.load(folders, health, "whole")
    results = []
    for (s, seats, trio), (seed, entries) in zip(sorted(sight.bank.trial.cases("whole")), full, strict=True):
        require(s == seed, "opening")
        hero = seats.index(0)
        rng = sight.bank.trial.base.Stream(s)
        crew = [rng.hand(options[trio[k - 1]], i) if k else None for i, k in enumerate(seats)]
        forms = [""] * 4
        for j, m, _, _, outcomes in entries:
            index = sight.bank.fight.FIELDS.index("joined")
            if j == 0 or m != "square" or outcomes[0][index] <= outcomes[2][index]:
                continue
            key, deck = jobs[j]
            name = key[0]
            h = crew[hero] = rng.hand(deck, hero)
            extra = name in sight.bank.trial.more.PACKAGES
            forms[hero] = (
                sight.bank.trial.more.prepared(name, h) if extra else sight.bank.trial.choose(name, h)
            )
            args = (crew, forms, hero, s, m, panels[m], cost)
            for method in METHODS:
                observed, data = trial(args, extra, method)
                if method == "hold" or not data["moves"]:
                    require(observed == outcomes[2], "unearned success")
                results.append({"seed": s, "identity": name, "variant": key[2], "method": method, **data})
    dest.mkdir()
    meta = {
        "source": sha((review.PUBLIC / "audit.json").read_bytes()),
        "code": sha(Path(__file__).read_bytes()),
        "sample": "lost alliance in square opening vs old, no replacement estimate",
        "rankEligible": False,
        "file": save(dest, "call", results),
    }
    (dest / "audit.json").write_text(json.dumps(meta, sort_keys=True, indent=2) + "\n")
    print(len(results))


if __name__ == "__main__":
    *paths, health, source, dest = map(Path, sys.argv[1:])
    run(paths, health, source, dest)
