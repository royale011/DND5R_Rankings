"""Confirm the exact first treatment; distinguish an observed order from a postmortem label."""

import json
import sys
from copy import deepcopy
from pathlib import Path

from .chain_catalog import require
from .egress_report import PINS
from .egress_tactics import ARMS, EXTRA, Tactics
from .egress_trials import (
    CUES,
    KEYS,
    Brief,
    basecases,
    boards,
    people,
    readout,
    replay,
    trace,
)
from .station_trials import dispatch
from .validation import digest

TESTS = ("spare", "treated", "public", "wall", "route", "publicWall")
MEASURES = (
    "buddySafe",
    "leadSafe",
    "bothOut",
    "buddyLost",
    "leadLost",
    "delivered",
    "returned",
    "opportunity",
    "oaHit",
    "oaDown",
    "sameTurn",
    "totalSlots",
    "rescued",
)
ORDER_RULE = "/bookData/0/data/1/entries/9/entries/2"


def select(folder, out):
    require(not out.exists(), "new cache path required")
    raw = json.loads((folder / "sums.json").read_bytes())
    require(digest(raw) == json.loads(PINS.read_bytes())["runs"]["judgment"], "wrong posts")
    choices = []
    for seed, k, m, rows in raw:
        picked = []
        for pre, i, j, arms in rows:
            for cue, series in zip(CUES, arms, strict=True):
                controls = [series[list(ARMS).index(k)][:2] for k in TESTS[:2]]
                if controls[0][0][KEYS.index("firstLift")]:
                    picked.append([pre, i, j, cue, controls])
        if picked:
            choices.append([seed, k, m, picked])
    out.write_text(json.dumps(choices, separators=(",", ":")))
    print(len(choices), sum(len(r[-1]) for r in choices), digest(choices))


def next_actor(order, helper, lead):
    require({helper, lead, "defenders"} <= set(order) and len(set(order)) == len(order), "incomplete order")
    start = order.index(helper)
    after = order[start + 1 :] + order[:start]
    return after.index(lead) < after.index("defenders")


def tactical(style, *, public=None, route=False):
    require(style in TESTS, "unknown plan")
    if style in ("treated", "wall"):
        return "treated"
    if style == "spare" or public is not True:
        return "spare"
    return "treated" if style in ("public", "publicWall") or route else "spare"


class Replay(Tactics):
    def leave_floor(self, p, ascent):
        other = self.party[self.lead]
        require(
            self.exit["first"] and p.i == self.observer and other.awake and self.sight(p, other, 60),
            "not a first lift",
        )
        # The observer has only just seen the room. Hidden initiative
        # cannot be inferred from a noise or a previous fight.
        next_up = next_actor(self.queue, p.i, other.i)
        disclosed = next_up if self.style in ("public", "route", "publicWall") else None
        # Post-heal allied information only. Rising and leaving a
        # threatened square consume actual movement and an action.
        path = self.shaft[other.i]
        n = path["steps"].index("shaft")
        floor = sum(path["costs"][other.path : n])
        feet = other.speed - int(other.life.prone) * (other.speed // 2)
        quick = bool(other.h.entry.seat.swift)
        independently = bool(other.h.climbing or ("Feather Fall" in other.available and any(other.slots)))
        route = bool(
            other.can_move
            and feet + other.speed * int(quick) >= floor + (5 if other.h.climbing else 10)
            and (self.knot or independently)
        )
        self.decision = [
            int(next_up),
            self.turn,
            p.hp,
            other.hp,
            int(other.life.prone),
            feet,
            floor,
            int(independently),
            int(route),
        ]
        self.tag = tactical(self.style, public=disclosed, route=route)
        super().leave_floor(p, ascent)
        if (
            self.style in ("wall", "publicWall")
            and self.line == p.i
            and p.awake
            and 0 < p.pos[2] < 85
            and p.pos[1] == 0
        ):
            # A notched grip is a different support. Retain the rope
            # when the attempt fails. Never grant it to both climbers.
            self.extra["attemptHold"] = 1
            c = p.h.entry.seat.actor["Athletics"]
            if max(c.floor, self.roll(f"handback/{p.i}")) + c.modifier >= 12:
                self.extra["gave"] = 1
                p.climbing = True
                self.line = None

    def move(self, p):
        first = hasattr(self, "decision") and p.i == self.lead and not self.extra["checked"]
        start = p.hp
        before = self.steps["attemptClimb"]
        super().move(p)
        if first:
            self.extra["checked"] = 1
            self.extra["acting"] = int(start > 0)
            self.extra["advanced"] = int(p.pos[2] < 85)
            self.extra["checkedWall"] = int(self.steps["attemptClimb"] > before)


SUMMARY = ("attemptHold", "gave", "checked", "acting", "advanced", "checkedWall", "leadAfter", "foeAfter")


def study(g, pre, i, j, cue, controls):
    base = deepcopy(g)
    base.waiting = False
    base.again = []
    replay(base, pre)
    require(base.waiting, "no pickup")
    results = []
    evidence = None
    for tag in TESTS:
        q = deepcopy(base)
        q.used_before = len(q.party[j].used)
        q.response = cue
        q.style = tag
        q.rule_set = ARMS["spare"]
        values, _ = trace(q, "ordinary", Brief(), q.hero, i, j, 1, "signal")
        keys = readout(q, values, q.used_before)
        require(keys[KEYS.index("firstLift")], "lost the same treatment")
        if tag in TESTS[:2]:
            require(
                [keys, [q.extra[f] for f in EXTRA]] == controls[TESTS.index(tag)], "changed cost or result"
            )
        if evidence is None:
            evidence = q.decision
        require(q.decision == evidence, "different earlier history")
        row = [keys[KEYS.index(k)] for k in MEASURES] + [q.extra[k] for k in SUMMARY]
        results.append(row)
    return [pre, i, j, cue, evidence, results]


def work(args):
    *folders, health, books, selection, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    jobs, opts, _, cost = people.load(folders, health, books)
    maps, _ = boards()
    cases = {c[0]: c for group in ("six", "four") for c in basecases(group)}
    records = []
    for seed, k, m, samples in json.loads(selection.read_bytes())[i::n]:
        team, hero = people.crew(cases[seed], opts)
        team[hero] = jobs[k]
        game = Replay(tuple(team), cost, m, seed, maps[m], hero, "ordinary")
        game.cautious = True
        game.enter()
        records.append([seed, k, m, [study(game, *a) for a in samples]])
    (out / f"{i}.json").write_text(json.dumps(records, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    elif sys.argv[1] == "select":
        select(*map(Path, sys.argv[2:]))
    else:
        dispatch("landro_order", sys.argv[1:-1], int(sys.argv[-1]))
