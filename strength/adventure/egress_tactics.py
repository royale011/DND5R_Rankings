"""Freeze paired positions before allowing a decision after actual contact."""

import json
import sys
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

from .chain_catalog import require
from .egress_choice import Steps
from .egress_line import Handoff
from .egress_trials import (
    CUES,
    Brief,
    basecases,
    boards,
    people,
    readout,
    replay,
    trace,
)
from .station_trials import dispatch

# Hold and run share the complete history *up to* the first real decision.
ARMS = {
    "spare": Steps(leave="safe", inspect=False),
    "press": Steps(leave="risk", inspect=False),
    "treated": Steps(leave="safe", inspect=False),
    "fit": Steps(leave="safe", inspect=False),
    "screen": Steps(leave="safe", inspect=False),
    "balance": Steps(leave="safe", ranged=True),
    "alert": Steps(leave="safe", ranged=True, exposed=True),
    "openPress": Steps(leave="risk", inspect=False, exposed=True),
    "back": Steps(80, "safe", "regular", ranged=True),
    "backOpen": Steps(80, "safe", "regular", ranged=True, exposed=True),
}
EXTRA = (
    "knows",
    "justHealed",
    "readyHP",
    "spareMovement",
    "ropeNow",
    "reaction",
    "canShield",
    "canFall",
    "spent",
    "impossibleFall",
    "usedPulse",
    "mightExit",
    "visible",
    "healingAtRisk",
    "selected",
    "foeAfter",
    "leadAfter",
    "attacks",
    "leadAttacks",
    "postActionHP",
    "seenDown",
    "stepPlan",
    "paidShield",
    "charge",
    "direct",
    "afterSpent",
    "noSecondSlot",
    "postGuard",
    "interruptedAbove",
)


def choose(style, *, healed, healthy, room, rope, fall, threat, screen, slots):
    # No private initiative values, number of future attacks, monster
    # damage dice or result-dependent choice of the better trajectory.
    require(style in ARMS, "missing policy")
    if style in ("press", "openPress"):
        return True
    if style == "spare":
        return False
    if not (room and threat and (rope or fall)):
        return False
    if style == "treated":
        return healed
    if style == "screen":
        return healthy and screen and slots
    if style == "fit":
        return healthy
    return healthy and healed


class Tactics(Handoff):
    def leave_floor(self, p, ascent):
        other = self.party[self.lead]
        x = self.extra
        hp = p.hp
        charged = len(p.used)
        room = p.speed * (1 + (ascent > p.speed) + (ascent > 2 * p.speed)) - ascent
        rope = bool(self.knot and self.line in (None, p.i))
        helps = bool(self.exit["first"])
        alive = bool(p.awake)
        charged_before = bool(p.spent)
        fall = bool(p.awake and p.react and not p.silenced and "Feather Fall" in p.available and p.slot(1))
        shield = bool(p.awake and p.react and not p.silenced and "Shield" in p.available and p.slot(1))
        free = bool(p.dodge or p.bonus and p.h.entry.seat.swift)
        need = 5 + (5 if p.h.climbing else 10)
        enough = room >= need or (room >= 5 and fall)
        threat = any(self.sight(p, g) for g in self.guards)
        healthy = hp * 2 > p.life.maximum
        views = self.sight(p, other, 60)
        selected = choose(
            self.tag,
            healed=helps,
            healthy=healthy,
            room=enough,
            rope=rope,
            fall=fall,
            threat=threat,
            screen=shield,
            slots=not p.spent,
        )
        clear = not any(self.occupied(p, a) for a in self.shaft[p.i]["cells"][1:3])
        x.update(
            knows=int(alive),
            justHealed=int(helps),
            readyHP=int(healthy),
            spareMovement=room,
            ropeNow=int(rope),
            reaction=int(p.react),
            canShield=int(shield),
            canFall=int(fall),
            spent=int(p.spent),
            impossibleFall=int(charged_before and "Feather Fall" in p.available and sum(p.slots) > 0),
            usedPulse=int(free),
            mightExit=int(enough and clear),
            visible=int(views),
            healingAtRisk=int(helps and not free),
            selected=int(selected and not free),
            postActionHP=hp,
            seenDown=int(views and not other.hp),
            stepPlan=int(helps and enough and clear and not free),
        )
        self.rule_set = replace(self.rule_set, leave="risk" if selected else "safe")
        super().leave_floor(p, ascent)
        cost = p.used[charged:]
        require(len(cost) <= 1 and not (charged_before and cost), "spent two slots in one turn")
        x.update(
            paidShield=sum(k == "Shield" for k, r in cost),
            charge=len(cost),
            direct=int(self.exit["sameTurn"] and helps),
            afterSpent=int(helps and charged_before),
            noSecondSlot=int(self.exit["opportunity"] and charged_before),
        )

    def defenders(self):
        before = self.extra["buddyAttacks"]
        lead = self.extra["leadAttacks"]
        super().defenders()
        if self.extra["knows"]:
            self.extra["foeAfter"] += self.extra["buddyAttacks"] - before
            self.extra["leadAfter"] += self.extra["leadAttacks"] - lead
            self.extra["postGuard"] += int(self.extra["buddyAttacks"] > before)
        self.extra["attacks"] = self.extra["buddyAttacks"]


def trial(game, pre, prior):
    base = deepcopy(game)
    base.again = []
    base.waiting = False
    replay(base, pre)
    require(base.waiting, "lost decision")
    i, j = prior[0][-3] - 1, prior[0][-2] - 1
    fixed = [base.shaft, base.mouth, *[x for p in base.party for x in (p.card, p.profile, p.h, p.aid)]]
    result = []
    for cue in CUES:
        variants = []
        for tag, config in ARMS.items():
            q = deepcopy(base, {id(a): a for a in fixed})
            q.response = cue
            q.tag = tag
            q.style = "handover" if config.inspect else tag
            q.rule_set = config
            q.used_before = len(q.party[j].used)
            vals, events = trace(q, "ordinary", Brief(), q.hero, i, j, 1, "signal")
            v = readout(q, vals, q.used_before)
            q.extra["interruptedAbove"] = int(any(e[1] == "interrupted" and e[2][1] == 0 for e in q.diary))
            require(not q.extra["interruptedAbove"] or q.exit["fell"], "fall not applied")
            log = (
                [q.diary, events]
                if q.extra["interruptedAbove"]
                or q.extra["justHealed"]
                and tag in ("spare", "treated", "balance")
                else []
            )
            variants.append([v, [q.extra[f] for f in EXTRA], log])
        result.append(variants)
    return pre, i, j, result


def work(args):
    *folders, health, books, source, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    jobs, opts, _, price = people.load(folders, health, books)
    maps, _ = boards()
    cases = {r[0]: r for r in basecases("six") + basecases("four")}
    result = []
    for seed, k, m, records in json.loads(source.read_bytes())[i::n]:
        if m not in maps:
            continue
        team, hero = people.crew(cases[seed], opts)
        team[hero] = jobs[k]
        game = Tactics(tuple(team), price, m, seed, maps[m], hero, "ordinary")
        game.cautious = True
        game.enter()
        result.append([seed, k, m, [trial(game, pre, prior) for pre, *prior in records]])
    (out / f"{i}.json").write_text(json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("egress_tactics", sys.argv[1:-1], int(sys.argv[-1]))
